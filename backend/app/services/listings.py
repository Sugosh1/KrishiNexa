"""Listing helpers shared by routers and the background job."""
from collections import Counter
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session as DBSession, object_session

from .. import config
from ..models import Listing, Notification, Selection, User, utcnow
from ..realtime import rooms
from ..utils import iso, money
from .spam import farmer_rates


def notify(db: DBSession, user_id: int, message: str, type_: str, listing_id: int | None = None):
    db.add(Notification(user_id=user_id, message=message[:300], type=type_, listing_id=listing_id))


def kg(value: float) -> str:
    return f"{value:g}"


def offers(listing: Listing) -> dict[int, object]:
    """Each bidder's current offer: their latest bid that is not withdrawn (it is also their highest total)."""
    latest: dict[int, object] = {}
    for b in sorted(listing.bids, key=lambda x: (x.created_at, x.id)):
        if not b.withdrawn:
            latest[b.bidder_id] = b
    return latest


def ranked(listing: Listing) -> list:
    """Current offers, best first: highest total (₹ per kg × kg); a tie goes to whoever offered it first."""
    return sorted(offers(listing).values(), key=lambda b: (-b.total, b.created_at, b.id))


def leader_id(listing: Listing) -> int | None:
    r = ranked(listing)
    return r[0].bidder_id if r else None


def bidder_bars(listing: Listing) -> list[dict]:
    """One bar per bidder with a live offer, ordered by each bidder's FIRST bid time. Bar height = total offer."""
    current = offers(listing)
    first: dict[int, object] = {}
    for b in sorted(listing.bids, key=lambda x: (x.created_at, x.id)):
        if b.bidder_id in current:
            first.setdefault(b.bidder_id, b)
    leader = leader_id(listing)
    rank_of = {b.bidder_id: i for i, b in enumerate(ranked(listing), start=1)}
    bars = []
    for uid, f in sorted(first.items(), key=lambda kv: (kv[1].created_at, kv[1].id)):
        b = current[uid]
        bars.append({
            "bidder_id": uid,
            "name": b.bidder.name or "Bidder",
            "amount": money(b.amount),
            "quantity_kg": b.quantity_kg,
            "total": money(b.total),
            "rank": rank_of[uid],
            "is_top": uid == leader,
            "first_bid_at": iso(f.created_at),
            "last_bid_at": iso(b.created_at),
        })

    # Same name twice? Add a short suffix so bars stay distinguishable.
    counts = Counter(bar["name"] for bar in bars)
    seen: Counter = Counter()
    for bar in bars:
        name = bar["name"]
        if counts[name] > 1:
            seen[name] += 1
            bar["label"] = f"{name} ({seen[name]})"
        else:
            bar["label"] = name
    return bars


def top_offer(listing: Listing) -> dict | None:
    r = ranked(listing)
    if not r:
        return None
    b = r[0]
    return {"amount": money(b.amount), "quantity_kg": b.quantity_kg, "total": money(b.total)}


def bid_history(listing: Listing, bars: list[dict], limit: int = 50) -> list[dict]:
    labels = {bar["bidder_id"]: bar["label"] for bar in bars}
    rows = sorted(listing.bids, key=lambda x: (x.created_at, x.id), reverse=True)[:limit]
    return [
        {"id": b.id, "bidder_id": b.bidder_id, "name": labels.get(b.bidder_id, b.bidder.name),
         "amount": money(b.amount), "quantity_kg": b.quantity_kg, "total": money(b.total),
         "withdrawn": b.withdrawn, "created_at": iso(b.created_at)}
        for b in rows
    ]


def deal(listing: Listing) -> Selection | None:
    """The completed sale of this listing, if any."""
    return next((s for s in listing.selections if s.status == "completed"), None)


def card(listing: Listing, farmer_spam: dict | None = None) -> dict:
    """Public card data. No contact details of anyone."""
    if farmer_spam is None:
        db = object_session(listing)
        farmer_spam = farmer_rates(db, [listing.farmer_id])[listing.farmer_id] if db else None
    top = top_offer(listing)
    sold = deal(listing) if listing.status == "sold" else None
    return {
        "id": listing.id,
        "crop_name": listing.crop_name,
        "is_custom_crop": listing.is_custom_crop,
        "farmer_id": listing.farmer_id,
        "farmer_name": listing.farmer.name,
        "farmer_spam": farmer_spam,
        "quantity_kg": listing.quantity_kg,
        "base_price": money(listing.base_price),
        "top_bid": top["amount"] if top else None,
        "top_offer": top,
        "bidder_count": len(offers(listing)),
        "location": listing.location,
        "quality_grade": listing.quality_grade,
        "photo_url": listing.photo_url,
        "closes_at": iso(listing.closes_at),
        "created_at": iso(listing.created_at),
        "status": listing.status,
        "parent_id": listing.parent_id,
        "sold_kg": sold.quantity_kg if sold else None,
    }


def cards(db: DBSession, listings) -> list[dict]:
    """card() for many listings with one spam-rate query."""
    rates = farmer_rates(db, [l.farmer_id for l in listings])
    return [card(l, rates[l.farmer_id]) for l in listings]


def live_payload(listing: Listing) -> dict:
    """What every viewer (seller or bidder) gets for the live graph."""
    bars = bidder_bars(listing)
    top = top_offer(listing)
    return {
        "type": "update",
        "listing_id": listing.id,
        "status": listing.status,
        "closes_at": iso(listing.closes_at),
        "base_price": money(listing.base_price),
        "quantity_kg": listing.quantity_kg,
        "top_bid": top["amount"] if top else None,
        "top_offer": top,
        "bidder_count": len(bars),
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
        n = len(offers(listing))
        if n:
            msg = (f"Bidding closed for your {listing.crop_name} ({kg(listing.quantity_kg)} kg). "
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
    """Active selection rows keyed by rank (declined and refunded rows are history and excluded)."""
    return {s.rank: s for s in listing.selections if s.status not in ("declined", "refunded")}


def open_remainder(db: DBSession, listing: Listing, sold_kg: float) -> Listing | None:
    """After a partial sale, the rest goes back up for bidding as a fresh auction (same crop, price and photo)."""
    left = money(listing.quantity_kg - sold_kg)
    if left < config.MIN_BID_QUANTITY_KG:
        return None
    duration = listing.closes_at - listing.created_at
    duration = max(timedelta(minutes=config.MIN_AUCTION_MINUTES), min(duration, timedelta(days=config.MAX_AUCTION_DAYS)))
    rest = Listing(
        farmer_id=listing.farmer_id, crop_name=listing.crop_name, is_custom_crop=listing.is_custom_crop,
        quantity_kg=left, base_price=listing.base_price, photo_url=listing.photo_url, location=listing.location,
        quality_grade=listing.quality_grade, closes_at=utcnow() + duration, parent_id=listing.id,
    )
    db.add(rest)
    db.flush()
    notify(db, listing.farmer_id,
           f"The other {kg(left)} kg of your {listing.crop_name} is open for bidding again.", "remainder", rest.id)
    buyer = deal(listing)
    for uid in offers(listing):
        if not buyer or uid != buyer.bidder_id:
            notify(db, uid, f"{kg(left)} kg of {listing.crop_name} by {listing.farmer.name} is open for bidding again.",
                   "remainder", rest.id)
    return rest


def contact(user: User) -> dict:
    return {"name": user.name, "phone": user.phone, "email": user.email, "location": user.location}
