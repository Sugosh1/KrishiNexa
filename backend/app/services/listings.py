"""Listing helpers shared by routers and the background job."""
from collections import Counter

from sqlalchemy import select
from sqlalchemy.orm import Session as DBSession

from .. import config
from ..models import Listing, Notification, Selection, User, utcnow
from ..realtime import rooms
from ..utils import iso, money


def notify(db: DBSession, user_id: int, message: str, type_: str, listing_id: int | None = None):
    db.add(Notification(user_id=user_id, message=message[:300], type=type_, listing_id=listing_id))


def bidder_bars(listing: Listing) -> list[dict]:
    """One bar per unique bidder (by ID), ordered by each bidder's FIRST bid time."""
    per: dict[int, dict] = {}
    for b in sorted(listing.bids, key=lambda x: (x.created_at, x.id)):
        row = per.get(b.bidder_id)
        if row is None:
            per[b.bidder_id] = {
                "bidder_id": b.bidder_id,
                "name": b.bidder.name or "Bidder",
                "amount": b.amount,
                "first_bid_at": b.created_at,
                "last_bid_at": b.created_at,
            }
        else:
            row["amount"] = max(row["amount"], b.amount)
            row["last_bid_at"] = b.created_at
    bars = list(per.values())

    # Same name twice? Add a short suffix so bars stay distinguishable.
    counts = Counter(bar["name"] for bar in bars)
    seen: Counter = Counter()
    top = max((bar["amount"] for bar in bars), default=None)
    for bar in bars:
        name = bar["name"]
        if counts[name] > 1:
            seen[name] += 1
            bar["label"] = f"{name} ({seen[name]})"
        else:
            bar["label"] = name
        bar["is_top"] = bar["amount"] == top
        bar["amount"] = money(bar["amount"])
        bar["first_bid_at"] = iso(bar["first_bid_at"])
        bar["last_bid_at"] = iso(bar["last_bid_at"])
    return bars


def top_bid(listing: Listing) -> float | None:
    return money(max(b.amount for b in listing.bids)) if listing.bids else None


def bid_history(listing: Listing, bars: list[dict], limit: int = 50) -> list[dict]:
    labels = {bar["bidder_id"]: bar["label"] for bar in bars}
    rows = sorted(listing.bids, key=lambda x: (x.created_at, x.id), reverse=True)[:limit]
    return [
        {"id": b.id, "bidder_id": b.bidder_id, "name": labels.get(b.bidder_id, b.bidder.name),
         "amount": money(b.amount), "created_at": iso(b.created_at)}
        for b in rows
    ]


def card(listing: Listing) -> dict:
    """Public card data. No contact details of anyone."""
    return {
        "id": listing.id,
        "crop_name": listing.crop_name,
        "is_custom_crop": listing.is_custom_crop,
        "farmer_id": listing.farmer_id,
        "farmer_name": listing.farmer.name,
        "quantity_kg": listing.quantity_kg,
        "base_price": money(listing.base_price),
        "top_bid": top_bid(listing),
        "bidder_count": len({b.bidder_id for b in listing.bids}),
        "location": listing.location,
        "quality_grade": listing.quality_grade,
        "photo_url": listing.photo_url,
        "closes_at": iso(listing.closes_at),
        "created_at": iso(listing.created_at),
        "status": listing.status,
    }


def live_payload(listing: Listing) -> dict:
    """What every viewer (seller or bidder) gets for the live graph."""
    bars = bidder_bars(listing)
    return {
        "type": "update",
        "listing_id": listing.id,
        "status": listing.status,
        "closes_at": iso(listing.closes_at),
        "base_price": money(listing.base_price),
        "top_bid": top_bid(listing),
        "bidder_count": len(bars),
        "min_increment": config.MIN_BID_INCREMENT,
        "bars": bars,
        "history": bid_history(listing, bars),
    }


def close_expired(db: DBSession) -> list[int]:
    """Close every active listing whose closing time has passed and tell the farmer.

    Called by the background job and also at the start of listing/bid requests,
    so a listing is never biddable after closes_at even if the job is late.
    """
    now = utcnow()
    expired = db.scalars(
        select(Listing).where(Listing.status == "active", Listing.closes_at <= now).with_for_update()
    ).all()
    closed = []
    for listing in expired:
        listing.status = "closed"
        n = len({b.bidder_id for b in listing.bids})
        if n:
            msg = (f"Bidding closed for your {listing.crop_name} ({listing.quantity_kg:g} kg). "
                   f"{n} bidder{'s' if n != 1 else ''} took part. Choose your buyer.")
        else:
            msg = f"Bidding closed for your {listing.crop_name} with no bids. You can relist it."
        notify(db, listing.farmer_id, msg, "listing_closed", listing.id)
        closed.append(listing)
    if closed:
        db.commit()
        for listing in closed:
            rooms.broadcast_threadsafe(listing.id, live_payload(listing))
    return [l.id for l in closed]


def current_selection(listing: Listing) -> dict[str, Selection]:
    """Active selection rows keyed by rank (declined rows are history and excluded)."""
    return {s.rank: s for s in listing.selections if s.status != "declined"}


def contact(user: User) -> dict:
    # Users have no email field (phone login only), so email is reported as None.
    return {"name": user.name, "phone": user.phone, "email": None, "location": user.location}
