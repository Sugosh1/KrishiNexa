"""Choosing the buyer (after bidding, or early with "Accept current deal"). Only the listing owner can use these."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from .. import config
from ..auth import get_current_user
from ..database import get_db
from ..models import Listing, Selection, User, utcnow
from ..realtime import rooms
from ..services.escrow import event, open_payment, payment_for, payment_view, promote_next
from ..services.listings import bidder_bars, card, close_expired, contact, current_selection, kg, live_payload, notify
from ..services.spam import bidder_rates
from .listings import get_listing_or_404, listing_lock, needs_reminder

from sqlalchemy.orm import Session as DBSession, object_session

router = APIRouter(prefix="/api/listings/{listing_id}/selection", tags=["winner selection"])

RANK_LABEL = {"primary": "Primary", "backup1": "Backup #1", "backup2": "Backup #2"}


def _owner_listing(db: DBSession, listing_id: int, user: User) -> Listing:
    close_expired(db)
    listing = get_listing_or_404(db, listing_id)
    if listing.farmer_id != user.id:
        raise HTTPException(status_code=403, detail="Only the seller of this listing can do this.")
    return listing


def selection_view(listing: Listing) -> dict:
    """Owner-only view. Contact info is included ONLY for the current primary bidder.
    Candidates are ranked by total offer (₹ per kg × kg) and show each bidder's spam rate."""
    bars = bidder_bars(listing)
    current = current_selection(listing)
    declined = {s.bidder_id for s in listing.selections if s.status in ("declined", "refunded")}
    rank_of = {s.bidder_id: s.rank for s in current.values()}
    spam = bidder_rates(object_session(listing), [b["bidder_id"] for b in bars])
    candidates = sorted(
        ({"bidder_id": b["bidder_id"], "label": b["label"], "amount": b["amount"], "quantity_kg": b["quantity_kg"],
          "total": b["total"], "last_bid_at": b["last_bid_at"], "rank": rank_of.get(b["bidder_id"]),
          "declined": b["bidder_id"] in declined, "spam": spam.get(b["bidder_id"])} for b in bars),
        key=lambda c: (-c["total"], c["last_bid_at"]),
    )
    label_of = {b["bidder_id"]: b["label"] for b in bars}

    sel = {}
    for rank, s in current.items():
        row = {"bidder_id": s.bidder_id, "label": label_of.get(s.bidder_id, s.bidder.name),
               "amount": s.price_per_kg, "quantity_kg": s.quantity_kg, "total": round(s.price_per_kg * s.quantity_kg, 2),
               "status": s.status, "rank_label": RANK_LABEL[rank]}
        if rank == "primary":
            row["contact"] = contact(s.bidder)
        sel[rank] = row
    return {
        "listing": card(listing),
        "status": listing.status,
        "candidates": candidates,
        "selection": sel,
        "no_bids": not bars,
        "needs_reminder": needs_reminder(listing),
        "max_backups": config.MAX_BACKUPS,
        "payment": (lambda p: payment_view(p, listing.farmer) if p else None)(payment_for(object_session(listing), listing)),
    }


@router.get("")
def get_selection(listing_id: int, user: User = Depends(get_current_user), db: DBSession = Depends(get_db)):
    return selection_view(_owner_listing(db, listing_id, user))


class SelectIn(BaseModel):
    primary_bidder_id: int
    backup_bidder_ids: list[int] = Field(default_factory=list)


def select_buyers(db: DBSession, listing: Listing, primary_id: int, backup_ids: list[int]) -> None:
    """Primary buyer + backups. The primary's escrow payment starts as AWAITING_PAYMENT."""
    offer_of = {b["bidder_id"]: b for b in bidder_bars(listing)}
    out = {s.bidder_id for s in listing.selections if s.status in ("declined", "refunded")}
    chosen = [primary_id, *backup_ids]
    if len(backup_ids) > config.MAX_BACKUPS:
        raise HTTPException(status_code=400, detail=f"You can choose at most {config.MAX_BACKUPS} backup bidders.")
    if len(set(chosen)) != len(chosen):
        raise HTTPException(status_code=400, detail="Each bidder can be chosen only once.")
    if any(b not in offer_of for b in chosen):
        raise HTTPException(status_code=400, detail="You can only choose people who bid on this listing.")
    if any(b in out for b in chosen):
        raise HTTPException(status_code=400, detail="That bidder's deal was already declined.")

    farmer = listing.farmer.name
    def pick(bidder_id: int, rank: str, status: str) -> Selection:
        o = offer_of[bidder_id]
        sel = Selection(listing=listing, bidder_id=bidder_id, rank=rank, status=status,
                        price_per_kg=o["amount"], quantity_kg=o["quantity_kg"])
        db.add(sel)
        return sel

    primary = pick(primary_id, "primary", "selected")
    db.flush()
    open_payment(db, listing, primary)
    o = offer_of[primary_id]
    notify(db, primary_id,
           f"You have been selected for {listing.crop_name} by {farmer}: {kg(o['quantity_kg'])} kg for ₹{o['total']:,.2f}. "
           "Pay from your wallet on the listing page; the money is held safely until you confirm delivery.",
           "selected", listing.id)
    for i, bid_id in enumerate(backup_ids, start=1):
        pick(bid_id, f"backup{i}", "waiting")
        notify(db, bid_id,
               f"You are next in line for {listing.crop_name} by {farmer} if the original deal is declined.",
               "backup", listing.id)
    listing.status = "deal_pending"


@router.post("")
def choose(listing_id: int, body: SelectIn, user: User = Depends(get_current_user), db: DBSession = Depends(get_db)):
    listing = _owner_listing(db, listing_id, user)
    if listing.status == "active":
        raise HTTPException(status_code=400, detail="Bidding is still open. Use \"Accept current deal\" to sell now.")
    if listing.status != "closed" or current_selection(listing):
        raise HTTPException(status_code=400, detail="A buyer has already been chosen for this listing.")
    select_buyers(db, listing, body.primary_bidder_id, body.backup_bidder_ids)
    db.commit()
    db.refresh(listing)
    rooms.broadcast_threadsafe(listing.id, live_payload(listing))
    return selection_view(listing)


@router.post("/accept-now")
def accept_now(listing_id: int, user: User = Depends(get_current_user), db: DBSession = Depends(get_db)):
    """Farmer accepts the current top offer during live bidding: bidding ends now, the top bidder is the buyer
    and the next two become backups (the same as choosing them after closing)."""
    listing = _owner_listing(db, listing_id, user)
    with listing_lock(listing.id):  # no bid can land between reading the ranking and closing
        db.refresh(listing)
        if listing.status != "active":
            raise HTTPException(status_code=400, detail="Bidding has already ended for this listing.")
        ranking = [b["bidder_id"] for b in sorted(bidder_bars(listing), key=lambda b: (-b["total"], b["last_bid_at"]))]
        if not ranking:
            raise HTTPException(status_code=400, detail="There are no bids to accept yet.")
        listing.closes_at = utcnow()
        listing.status = "closed"
        select_buyers(db, listing, ranking[0], ranking[1:1 + config.MAX_BACKUPS])
        for uid in ranking[1 + config.MAX_BACKUPS:]:
            notify(db, uid, f"{listing.farmer.name} accepted another offer for {listing.crop_name}. Bidding has ended.",
                   "lost", listing.id)
        db.commit()
    db.refresh(listing)
    rooms.broadcast_threadsafe(listing.id, live_payload(listing))
    return selection_view(listing)


@router.post("/decline")
def deal_declined(listing_id: int, user: User = Depends(get_current_user), db: DBSession = Depends(get_db)):
    """The deal fell through before the buyer paid: Backup #1 becomes the buyer, Backup #2 becomes Backup #1."""
    listing = _owner_listing(db, listing_id, user)
    current = current_selection(listing)
    primary = current.get("primary")
    if listing.status != "deal_pending" or not primary or primary.status != "selected":
        raise HTTPException(status_code=400, detail="There is no open deal to decline.")
    p = payment_for(db, listing)
    if p is not None and p.status != "AWAITING_PAYMENT":
        raise HTTPException(status_code=400, detail="The buyer has already paid. If something is wrong, the buyer can "
                            "raise a problem and an admin will decide.")
    if p is not None:
        p.status = "CANCELLED"
        event(p, "CANCELLED", f"{listing.farmer.name} said the deal fell through before payment.")
    primary.status = "declined"
    notify(db, primary.bidder_id, f"The deal for {listing.crop_name} by {listing.farmer.name} was declined.",
           "declined", listing.id)
    promote_next(db, listing, {k: v for k, v in current.items() if k != "primary"}, "the earlier deal fell through")
    db.commit()
    db.refresh(listing)
    rooms.broadcast_threadsafe(listing.id, live_payload(listing))
    return selection_view(listing)
