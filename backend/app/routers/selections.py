"""Winner selection after bidding closes. Only the listing owner can use these endpoints."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from .. import config
from ..auth import get_current_user
from ..database import get_db
from ..models import Listing, Selection, User
from ..realtime import rooms
from ..models import utcnow
from ..services.listings import (
    bidder_bars, card, close_expired, contact, current_selection, kg, live_payload, notify, open_remainder,
)
from ..services.rewards import issue_for_sale
from ..services.spam import bidder_rates
from .listings import get_listing_or_404, needs_reminder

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
    declined = {s.bidder_id for s in listing.selections if s.status == "declined"}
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
    }


@router.get("")
def get_selection(listing_id: int, user: User = Depends(get_current_user), db: DBSession = Depends(get_db)):
    return selection_view(_owner_listing(db, listing_id, user))


class SelectIn(BaseModel):
    primary_bidder_id: int
    backup_bidder_ids: list[int] = Field(default_factory=list)


@router.post("")
def choose(listing_id: int, body: SelectIn, user: User = Depends(get_current_user), db: DBSession = Depends(get_db)):
    listing = _owner_listing(db, listing_id, user)
    if listing.status == "active":
        raise HTTPException(status_code=400, detail="Bidding is still open. You can choose a buyer after it closes.")
    if listing.status != "closed" or current_selection(listing):
        raise HTTPException(status_code=400, detail="A buyer has already been chosen for this listing.")
    offer_of = {b["bidder_id"]: b for b in bidder_bars(listing)}
    bidders = set(offer_of)
    declined = {s.bidder_id for s in listing.selections if s.status == "declined"}
    chosen = [body.primary_bidder_id, *body.backup_bidder_ids]
    if len(body.backup_bidder_ids) > config.MAX_BACKUPS:
        raise HTTPException(status_code=400, detail=f"You can choose at most {config.MAX_BACKUPS} backup bidders.")
    if len(set(chosen)) != len(chosen):
        raise HTTPException(status_code=400, detail="Each bidder can be chosen only once.")
    if any(b not in bidders for b in chosen):
        raise HTTPException(status_code=400, detail="You can only choose people who bid on this listing.")
    if any(b in declined for b in chosen):
        raise HTTPException(status_code=400, detail="That bidder's deal was already declined.")

    farmer = listing.farmer.name
    def pick(bidder_id: int, rank: str, status: str):
        o = offer_of[bidder_id]
        db.add(Selection(listing_id=listing.id, bidder_id=bidder_id, rank=rank, status=status,
                         price_per_kg=o["amount"], quantity_kg=o["quantity_kg"]))

    pick(body.primary_bidder_id, "primary", "selected")
    notify(db, body.primary_bidder_id,
           f"You have been selected for {listing.crop_name} by {farmer}. The farmer will contact you.",
           "selected", listing.id)
    for i, bid_id in enumerate(body.backup_bidder_ids, start=1):
        pick(bid_id, f"backup{i}", "waiting")
        notify(db, bid_id,
               f"You are next in line for {listing.crop_name} by {farmer} if the original deal is declined.",
               "backup", listing.id)
    listing.status = "deal_pending"
    db.commit()
    db.refresh(listing)
    rooms.broadcast_threadsafe(listing.id, live_payload(listing))
    return selection_view(listing)


@router.post("/decline")
def deal_declined(listing_id: int, user: User = Depends(get_current_user), db: DBSession = Depends(get_db)):
    """Primary deal fell through: Backup #1 becomes primary, Backup #2 becomes Backup #1."""
    listing = _owner_listing(db, listing_id, user)
    current = current_selection(listing)
    primary = current.get("primary")
    if listing.status != "deal_pending" or not primary or primary.status != "selected":
        raise HTTPException(status_code=400, detail="There is no open deal to decline.")
    primary.status = "declined"
    notify(db, primary.bidder_id, f"The deal for {listing.crop_name} by {listing.farmer.name} was declined.",
           "declined", listing.id)

    b1, b2 = current.get("backup1"), current.get("backup2")
    if b1:
        b1.rank, b1.status = "primary", "selected"
        notify(db, b1.bidder_id,
               f"You have been selected for {listing.crop_name} by {listing.farmer.name}. The farmer will contact you.",
               "selected", listing.id)
        if b2:
            b2.rank = "backup1"
            notify(db, b2.bidder_id,
                   f"You are now Backup #1 for {listing.crop_name} by {listing.farmer.name}.", "backup", listing.id)
    else:
        listing.status = "closed"  # no backups left: the farmer can pick again from the remaining bidders
    db.commit()
    db.refresh(listing)
    rooms.broadcast_threadsafe(listing.id, live_payload(listing))
    return selection_view(listing)


@router.post("/complete")
def deal_completed(listing_id: int, user: User = Depends(get_current_user), db: DBSession = Depends(get_db)):
    listing = _owner_listing(db, listing_id, user)
    current = current_selection(listing)
    primary = current.get("primary")
    if listing.status != "deal_pending" or not primary or primary.status != "selected":
        raise HTTPException(status_code=400, detail="There is no open deal to complete.")
    primary.status, primary.completed_at = "completed", utcnow()
    listing.status = "sold"
    issue_for_sale(db, listing)  # the farmer's 10% AgriMart reward coupon
    notify(db, primary.bidder_id,
           f"Deal completed: {kg(primary.quantity_kg)} kg of {listing.crop_name} from {listing.farmer.name}. "
           "You can download the invoice from My Bids.", "completed", listing.id)
    for rank in ("backup1", "backup2"):
        if rank in current:
            notify(db, current[rank].bidder_id,
                   f"{listing.crop_name} by {listing.farmer.name} was sold to another buyer.", "lost", listing.id)
    rest = open_remainder(db, listing, primary.quantity_kg)  # unsold kg go back up for bidding
    db.commit()
    db.refresh(listing)
    rooms.broadcast_threadsafe(listing.id, live_payload(listing))
    return {**selection_view(listing), "remainder_id": rest.id if rest else None}
