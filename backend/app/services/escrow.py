"""Escrow for crop deals (simulated with the mock wallet). Buyer -> escrow -> farmer.

AWAITING_PAYMENT  the farmer chose this buyer; the buyer has not paid yet
PAYMENT_HELD      the buyer paid from their wallet; the money is held, the farmer delivers
DELIVERED         (timeline only) the buyer confirmed delivery; the money is released at once
COMPLETED         released to the farmer: by the buyer's confirmation, automatically at release_at, or by an admin
DISPUTED          the buyer raised a complaint; the money is frozen until an admin decides
REFUNDED          an admin gave everything back to the buyer (the next backup buyer gets the deal)
PARTIALLY_SETTLED an admin split the money between buyer and farmer
CANCELLED         the farmer said the deal fell through before the buyer paid

Every status change is a conditional UPDATE, so a confirm, an automatic release and a dispute arriving at the
same moment cannot both succeed.
"""
from datetime import timedelta

from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.orm import Session as DBSession

from .. import config
from ..models import Dispute, Listing, Payment, PaymentEvent, Selection, User, utcnow
from ..utils import iso
from . import wallet
from .listings import current_selection, kg, notify, open_remainder
from .rewards import issue_for_sale

OPEN = ("AWAITING_PAYMENT", "PAYMENT_HELD", "DISPUTED")
SETTLED = ("COMPLETED", "PARTIALLY_SETTLED", "REFUNDED")


def _inr(paise: int) -> str:
    r = wallet.to_rupees(paise)
    return f"₹{r:,.2f}".replace(".00", "")


def event(p: Payment, status: str, note: str = ""):
    p.events.append(PaymentEvent(status=status, note=note[:300]))


def _move(db: DBSession, p: Payment, allowed: tuple[str, ...], to: str, **values) -> None:
    """Change status only if it is still one of `allowed`; otherwise someone else got there first."""
    db.flush()  # write pending timeline events first: refresh() below reloads the object
    done = db.execute(update(Payment).where(Payment.id == p.id, Payment.status.in_(allowed))
                      .values(status=to, **values)).rowcount
    if not done:
        db.rollback()
        raise HTTPException(status_code=409, detail="This payment has already changed. Please reload the page.")
    db.refresh(p)


def open_payment(db: DBSession, listing: Listing, sel: Selection) -> Payment:
    """A deal gets its payment as soon as the farmer chooses (or promotes) the buyer."""
    p = Payment(listing=listing, selection=sel, buyer_id=sel.bidder_id, farmer_id=listing.farmer_id,
                amount_paise=wallet.to_paise(sel.price_per_kg * sel.quantity_kg))
    db.add(p)
    event(p, "AWAITING_PAYMENT", f"Deal agreed: {kg(sel.quantity_kg)} kg at ₹{sel.price_per_kg:g} per kg.")
    return p


def payment_for(db: DBSession, listing: Listing) -> Payment | None:
    """The payment of the current deal: the chosen buyer's, or the finished one once sold."""
    sel = current_selection(listing).get("primary")
    if sel is None:
        sel = next((s for s in listing.selections if s.status == "completed"), None)
    if sel is None:
        return None
    return db.scalar(select(Payment).where(Payment.selection_id == sel.id))


def promote_next(db: DBSession, listing: Listing, current: dict[str, Selection], why: str) -> None:
    """The current buyer is out (deal fell through or refunded): Backup #1 becomes the buyer."""
    b1, b2 = current.get("backup1"), current.get("backup2")
    farmer = listing.farmer.name
    if b1:
        b1.rank, b1.status = "primary", "selected"
        db.flush()
        open_payment(db, listing, b1)
        notify(db, b1.bidder_id, f"You have been selected for {listing.crop_name} by {farmer} ({why}). "
               "Pay from your wallet on the listing page to confirm the deal.", "selected", listing.id)
        if b2:
            b2.rank = "backup1"
            notify(db, b2.bidder_id, f"You are now Backup #1 for {listing.crop_name} by {farmer}.", "backup", listing.id)
    else:
        listing.status = "closed"  # no backups left: the farmer can choose again from the remaining bidders


def pay(db: DBSession, p: Payment, buyer: User) -> None:
    if p.status != "AWAITING_PAYMENT":
        raise HTTPException(status_code=400, detail="This deal is not waiting for payment.")
    try:
        wallet.debit(db, buyer.id, p.amount_paise, "escrow_pay",
                     f"Paid into escrow: {p.listing.crop_name} from {p.listing.farmer.name}", p.id)
    except wallet.NotEnoughMoney as e:
        db.rollback()
        raise HTTPException(status_code=400, detail={
            "message": f"Not enough money in your wallet. You need {_inr(p.amount_paise)} and have {_inr(e.balance_paise)}.",
            "code": "not_enough_money", "needed": wallet.to_rupees(p.amount_paise - e.balance_paise)})
    now = utcnow()
    release_at = now + timedelta(hours=config.ESCROW_RELEASE_HOURS)
    _move(db, p, ("AWAITING_PAYMENT",), "PAYMENT_HELD", paid_at=now, release_at=release_at)
    event(p, "PAYMENT_HELD", f"{_inr(p.amount_paise)} paid by {buyer.name} and held in escrow.")
    notify(db, p.farmer_id, f"{buyer.name} paid {_inr(p.amount_paise)} for your {p.listing.crop_name}. The money is held "
           "in escrow: please deliver the produce. You receive it when the buyer confirms delivery, or automatically "
           "if they raise no problem.", "payment_held", p.listing_id)


def complete_sale(db: DBSession, listing: Listing, sel: Selection) -> Listing | None:
    """The sale happened (money released fully or partly): mark sold, reward coupon, relist leftover kg."""
    current = current_selection(listing)
    sel.status, sel.completed_at = "completed", utcnow()
    listing.status = "sold"
    issue_for_sale(db, listing)  # the farmer's 10% AgriMart reward coupon
    for rank in ("backup1", "backup2"):
        if rank in current:
            notify(db, current[rank].bidder_id,
                   f"{listing.crop_name} by {listing.farmer.name} was sold to another buyer.", "lost", listing.id)
    return open_remainder(db, listing, sel.quantity_kg)  # unsold kg go back up for bidding


def settle(db: DBSession, p: Payment, release_paise: int, refund_paise: int, status: str, note: str,
           allowed: tuple[str, ...]) -> None:
    """Pay out the held money: release_paise to the farmer, refund_paise back to the buyer."""
    _move(db, p, allowed, status, released_paise=release_paise, refunded_paise=refund_paise, settled_at=utcnow())
    crop, farmer, buyer = p.listing.crop_name, p.listing.farmer.name, p.buyer.name
    if release_paise:
        wallet.credit(db, p.farmer_id, release_paise, "escrow_release", f"Released from escrow: {crop} sold to {buyer}", p.id)
    if refund_paise:
        wallet.credit(db, p.buyer_id, refund_paise, "escrow_refund", f"Refund from escrow: {crop} from {farmer}", p.id)
    event(p, status, note)
    listing = p.listing
    if release_paise:
        complete_sale(db, listing, p.selection)
    else:  # full refund: the sale did not happen, the next backup buyer gets the chance
        current = current_selection(listing)
        p.selection.status = "refunded"
        promote_next(db, listing, {k: v for k, v in current.items() if k != "primary"}, "the earlier deal was refunded")


def confirm_delivery(db: DBSession, p: Payment) -> None:
    if p.status != "PAYMENT_HELD":
        raise HTTPException(status_code=400, detail="You can confirm delivery only while the payment is held.")
    event(p, "DELIVERED", f"{p.buyer.name} confirmed the produce was delivered as agreed.")
    settle(db, p, p.amount_paise, 0, "COMPLETED", f"{_inr(p.amount_paise)} released to {p.listing.farmer.name}.",
           ("PAYMENT_HELD",))
    notify(db, p.farmer_id, f"Payment received: {_inr(p.amount_paise)} for your {p.listing.crop_name} is now in your wallet.",
           "payment_released", p.listing_id)


def auto_release_due(db: DBSession) -> list[int]:
    """Background job: held payments with no complaint by release_at go to the farmer."""
    due = db.scalars(select(Payment).where(Payment.status == "PAYMENT_HELD", Payment.release_at <= utcnow())).all()
    done = []
    for p in due:
        try:
            settle(db, p, p.amount_paise, 0, "COMPLETED",
                   f"No problem reported in time: {_inr(p.amount_paise)} released to {p.listing.farmer.name}.", ("PAYMENT_HELD",))
        except HTTPException:  # the buyer confirmed or complained at the same moment
            continue
        notify(db, p.farmer_id, f"Payment received: {_inr(p.amount_paise)} for your {p.listing.crop_name} is now in your wallet.",
               "payment_released", p.listing_id)
        notify(db, p.buyer_id, f"Your payment for {p.listing.crop_name} from {p.listing.farmer.name} was released to the "
               "farmer (no problem was reported).", "payment_released", p.listing_id)
        db.commit()
        done.append(p.listing_id)
    return done


def raise_dispute(db: DBSession, p: Payment, reason: str, description: str, photos: list[str]) -> Dispute:
    if p.status != "PAYMENT_HELD":
        raise HTTPException(status_code=400, detail="You can raise a problem only while your payment is held.")
    _move(db, p, ("PAYMENT_HELD",), "DISPUTED")
    d = Dispute(payment_id=p.id, reason=reason, description=description, buyer_photos="\n".join(photos))
    db.add(d)
    event(p, "DISPUTED", f"{p.buyer.name} raised a problem: {reason.replace('_', ' ')}. The money is frozen.")
    msg = (f"{p.buyer.name} raised a problem about your {p.listing.crop_name} ({reason.replace('_', ' ')}). "
           "The payment is on hold until an admin decides. Add your side on the listing page.")
    notify(db, p.farmer_id, msg, "disputed", p.listing_id)
    for admin_id in db.scalars(select(User.id).where(User.is_admin.is_(True))):
        notify(db, admin_id, f"New dispute: {p.listing.crop_name}, {p.buyer.name} vs {p.listing.farmer.name} "
               f"({_inr(p.amount_paise)}).", "dispute_admin", p.listing_id)
    return d


def respond(db: DBSession, p: Payment, text: str, photos: list[str]) -> None:
    d = p.dispute
    if p.status != "DISPUTED" or d is None or d.status != "open":
        raise HTTPException(status_code=400, detail="There is no open problem to answer.")
    if d.farmer_response:
        raise HTTPException(status_code=400, detail="You have already sent your side.")
    d.farmer_response, d.farmer_photos, d.farmer_responded_at = text, "\n".join(photos), utcnow()
    event(p, "DISPUTED", f"{p.listing.farmer.name} sent their side of the story.")
    notify(db, p.buyer_id, f"{p.listing.farmer.name} replied to your problem about {p.listing.crop_name}.", "disputed", p.listing_id)


def resolve(db: DBSession, p: Payment, outcome: str, refund_paise: int, note: str) -> None:
    """Admin decision: release (all to farmer), refund (all to buyer) or partial (refund_paise to buyer)."""
    d = p.dispute
    if p.status != "DISPUTED" or d is None or d.status != "open":
        raise HTTPException(status_code=400, detail="This dispute is already closed.")
    total = p.amount_paise
    if outcome == "release":
        release, refund, status = total, 0, "COMPLETED"
    elif outcome == "refund":
        release, refund, status = 0, total, "REFUNDED"
    else:
        if not 0 < refund_paise < total:
            raise HTTPException(status_code=400, detail={
                "message": f"For a partial settlement the refund must be more than ₹0 and less than {_inr(total)}.",
                "field": "refund_amount"})
        release, refund, status = total - refund_paise, refund_paise, "PARTIALLY_SETTLED"
    summary = {"release": f"Admin released the full {_inr(total)} to the farmer.",
               "refund": f"Admin refunded the full {_inr(total)} to the buyer.",
               "partial": f"Admin refunded {_inr(refund)} to the buyer and released {_inr(release)} to the farmer."}[outcome]
    d.status, d.outcome, d.admin_note, d.resolved_at = "resolved", outcome, note or None, utcnow()
    settle(db, p, release, refund, status, summary + (f" Note: {note}" if note else ""), ("DISPUTED",))
    for uid in (p.buyer_id, p.farmer_id):
        notify(db, uid, f"Dispute decided for {p.listing.crop_name}: {summary}", "dispute_resolved", p.listing_id)


def payment_view(p: Payment, viewer: User | None) -> dict:
    d = p.dispute
    is_buyer = viewer is not None and viewer.id == p.buyer_id
    is_farmer = viewer is not None and viewer.id == p.farmer_id
    is_admin = viewer is not None and viewer.is_admin
    photos = lambda s: [u for u in (s or "").split("\n") if u]  # noqa: E731
    sel = p.selection
    return {
        "id": p.id,
        "listing_id": p.listing_id,
        "crop_name": p.listing.crop_name,
        "quantity_kg": sel.quantity_kg,
        "price_per_kg": sel.price_per_kg,
        "amount": wallet.to_rupees(p.amount_paise),
        "status": p.status,
        "paid_at": iso(p.paid_at),
        "release_at": iso(p.release_at),
        "released": wallet.to_rupees(p.released_paise),
        "refunded": wallet.to_rupees(p.refunded_paise),
        "settled_at": iso(p.settled_at),
        "buyer": {"id": p.buyer_id, "name": p.buyer.name},
        "farmer": {"id": p.farmer_id, "name": p.listing.farmer.name},
        "role": "buyer" if is_buyer else "farmer" if is_farmer else "admin" if is_admin else None,
        "events": [{"status": e.status, "note": e.note, "at": iso(e.created_at)} for e in p.events],
        "dispute": None if d is None else {
            "id": d.id, "reason": d.reason, "description": d.description, "buyer_photos": photos(d.buyer_photos),
            "farmer_response": d.farmer_response, "farmer_photos": photos(d.farmer_photos),
            "status": d.status, "outcome": d.outcome, "admin_note": d.admin_note,
            "created_at": iso(d.created_at), "resolved_at": iso(d.resolved_at),
        },
        "can": {
            "pay": is_buyer and p.status == "AWAITING_PAYMENT",
            "confirm": is_buyer and p.status == "PAYMENT_HELD",
            "dispute": is_buyer and p.status == "PAYMENT_HELD",
            "respond": is_farmer and p.status == "DISPUTED" and d is not None and not d.farmer_response,
        },
    }
