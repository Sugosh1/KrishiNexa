import threading
from collections import defaultdict
from datetime import datetime, timedelta
import math

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session as DBSession, selectinload

from .. import config
from ..auth import get_current_user, get_optional_user
from ..database import SessionLocal, get_db
from ..models import Bid, Listing, Payment, Selection, User, utcnow
from ..ratelimit import RateLimiter
from ..realtime import rooms
from ..services.listings import (
    card, cards, close_expired, current_selection, deal, kg, leader_id, live_payload, notify, offers,
)
from ..services.spam import bidder_rates
from ..storage import get_storage, read_validated_image
from ..utils import clean_text, iso, money, to_naive_utc

router = APIRouter(prefix="/api", tags=["listings & bids"])

bid_limiter = RateLimiter(config.BID_RATE_LIMIT_COUNT, config.BID_RATE_LIMIT_SECONDS)
_listing_locks: dict[int, threading.Lock] = defaultdict(threading.Lock)
_locks_guard = threading.Lock()


def listing_lock(listing_id: int) -> threading.Lock:
    with _locks_guard:
        return _listing_locks[listing_id]


def _load_opts():
    return (
        selectinload(Listing.farmer),
        selectinload(Listing.bids).selectinload(Bid.bidder),
        selectinload(Listing.selections).selectinload(Selection.bidder),
    )


def get_listing_or_404(db: DBSession, listing_id: int) -> Listing:
    listing = db.scalar(select(Listing).where(Listing.id == listing_id).options(*_load_opts()))
    if not listing:
        raise HTTPException(status_code=404, detail="Listing not found.")
    return listing


def needs_reminder(listing: Listing) -> bool:
    return (
        listing.status == "closed"
        and bool(offers(listing))
        and not current_selection(listing)
        and utcnow() - listing.closes_at >= timedelta(hours=config.SELECTION_REMINDER_HOURS)
    )


@router.get("/config", tags=["meta"])
def public_config():
    return {
        "app_name": config.APP_NAME,
        "crops": config.COMMON_CROPS,
        "quality_grades": config.QUALITY_GRADES,
        "min_auction_minutes": config.MIN_AUCTION_MINUTES,
        "max_auction_days": config.MAX_AUCTION_DAYS,
        "min_bid_quantity_kg": config.MIN_BID_QUANTITY_KG,
        "max_upload_mb": config.MAX_UPLOAD_MB,
        "reward_percent": config.REWARD_PERCENT,
        "product_categories": config.PRODUCT_CATEGORIES,
        "max_order_quantity": config.MAX_ORDER_QUANTITY,
        "chat_message_max": config.CHAT_MESSAGE_MAX,
        "escrow_release_hours": config.ESCROW_RELEASE_HOURS,
        "dispute_reasons": config.DISPUTE_REASONS,
        "dispute_max_photos": config.DISPUTE_MAX_PHOTOS,
        "wallet_max_txn": config.WALLET_MAX_TXN,
        "password_min_length": config.PASSWORD_MIN_LENGTH,
        "session_in_url": config.SESSION_IN_URL,
    }


# ---------- Listings ----------

@router.get("/listings")
def list_listings(
    status: str = Query("active", pattern="^(active|closed|deal_pending|sold|cancelled|all)$"),
    q: str | None = None,
    crop: str | None = None,
    location: str | None = None,
    quality: str | None = None,
    ending_soon: bool = False,
    sort: str = Query("ending", pattern="^(ending|newest|price)$"),
    limit: int = Query(200, ge=1, le=500),
    db: DBSession = Depends(get_db),
):
    close_expired(db)
    stmt = select(Listing).options(selectinload(Listing.farmer), selectinload(Listing.bids).selectinload(Bid.bidder),
                                   selectinload(Listing.selections))
    if status != "all":
        stmt = stmt.where(Listing.status == status)
    if q:
        stmt = stmt.where(Listing.crop_name.ilike(f"%{clean_text(q, 60)}%"))
    if crop:
        stmt = stmt.where(Listing.crop_name == clean_text(crop, 60))
    if location:
        stmt = stmt.where(Listing.location.ilike(f"%{clean_text(location, 80)}%"))
    if quality:
        stmt = stmt.where(Listing.quality_grade == quality)
    if ending_soon:
        stmt = stmt.where(Listing.closes_at <= utcnow() + timedelta(hours=24))
    order = {"ending": Listing.closes_at.asc(), "newest": Listing.created_at.desc(), "price": Listing.base_price.asc()}[sort]
    rows = db.scalars(stmt.order_by(order).limit(limit)).all()
    return cards(db, rows)


@router.get("/listings/mine")
def my_listings(user: User = Depends(get_current_user), db: DBSession = Depends(get_db)):
    close_expired(db)
    rows = db.scalars(
        select(Listing).where(Listing.farmer_id == user.id).options(*_load_opts()).order_by(Listing.created_at.desc())
    ).all()
    return [{**c, "needs_reminder": needs_reminder(l)} for l, c in zip(rows, cards(db, rows))]


def _remainder_id(db: DBSession, listing: Listing) -> int | None:
    return db.scalar(select(Listing.id).where(Listing.parent_id == listing.id).limit(1))


@router.get("/listings/{listing_id}")
def get_listing(listing_id: int, user: User | None = Depends(get_optional_user), db: DBSession = Depends(get_db)):
    close_expired(db)
    listing = get_listing_or_404(db, listing_id)
    is_owner = bool(user and user.id == listing.farmer_id)
    # The chosen buyer can chat with the farmer about the deal.
    mine = next((s for s in listing.selections if user and s.rank == "primary" and s.bidder_id == user.id), None)
    sale = deal(listing)
    my_offer = None
    if user and not is_owner:
        my_bids = [b for b in listing.bids if b.bidder_id == user.id]
        if my_bids:
            last = max(my_bids, key=lambda b: (b.created_at, b.id))
            my_offer = {"amount": money(last.amount), "quantity_kg": last.quantity_kg, "total": money(last.total),
                        "withdrawn": any(b.withdrawn for b in my_bids)}
    return {
        **card(listing),
        "live": live_payload(listing),
        "is_owner": is_owner,
        "needs_reminder": needs_reminder(listing) if is_owner else False,
        "my_chat": {"buyer_id": user.id, "open": mine.status in ("selected", "completed")} if mine else None,
        "my_offer": my_offer,
        "can_invoice": bool(sale and user and user.id in (listing.farmer_id, sale.bidder_id)),
        "remainder_id": _remainder_id(db, listing) if listing.status == "sold" else None,
    }


@router.get("/listings/{listing_id}/bidder-spam")
def bidder_spam(listing_id: int, user: User = Depends(get_current_user), db: DBSession = Depends(get_db)):
    """Spam rate of every bidder on this listing. Only the farmer who listed it can see these."""
    listing = get_listing_or_404(db, listing_id)
    if listing.farmer_id != user.id:
        raise HTTPException(status_code=403, detail="Only the seller can see bidders' spam rates.")
    rates = bidder_rates(db, {b.bidder_id for b in listing.bids})
    return {str(uid): r for uid, r in rates.items()}


def _parse_closes_at(raw: str) -> datetime:
    try:
        dt = datetime.fromisoformat(raw.strip().replace("Z", "+00:00"))
    except (ValueError, AttributeError):
        raise ValueError("Pick a valid closing date and time.")
    return to_naive_utc(dt)


@router.post("/listings", status_code=201)
async def create_listing(
    crop_name: str = Form(...),
    custom_crop_name: str = Form(""),
    quantity_kg: str = Form(...),
    base_price: str = Form(...),
    location: str = Form(...),
    closes_at: str = Form(...),
    quality_grade: str = Form(""),
    relist_from: int | None = Form(None),
    photo: UploadFile | None = File(None),
    user: User = Depends(get_current_user),
    db: DBSession = Depends(get_db),
):
    errors: dict[str, str] = {}

    # Crop
    is_custom = crop_name == "Other"
    name = clean_text(custom_crop_name if is_custom else crop_name, 60)
    if is_custom:
        match = next((c for c in config.COMMON_CROPS if c.lower() == name.lower()), None)
        if match:
            name, is_custom = match, False
        elif len(name) < 2:
            errors["custom_crop_name"] = "Enter the crop name."
        else:
            name = name.title()
    elif name not in config.COMMON_CROPS:
        errors["crop_name"] = "Choose a crop from the list or pick Other."

    def positive(field: str, raw: str, label: str) -> float | None:
        try:
            v = float(raw)
        except (TypeError, ValueError):
            errors[field] = f"Enter a valid {label}."
            return None
        if not math.isfinite(v) or v <= 0:
            errors[field] = f"{label.capitalize()} must be greater than 0."
            return None
        if v > 10_000_000:
            errors[field] = f"{label.capitalize()} is too large."
            return None
        return v

    qty = positive("quantity_kg", quantity_kg, "quantity")
    if qty is not None and qty < config.MIN_BID_QUANTITY_KG:
        errors["quantity_kg"] = f"Quantity must be at least {config.MIN_BID_QUANTITY_KG:g} kg."
    price = positive("base_price", base_price, "base price")

    loc = clean_text(location, 160)
    if len(loc) < 2:
        errors["location"] = "Enter your village/town, district and state."

    closes = None
    try:
        closes = _parse_closes_at(closes_at)
        now = utcnow()
        min_close = now + timedelta(minutes=config.MIN_AUCTION_MINUTES) - timedelta(seconds=config.AUCTION_MIN_GRACE_SECONDS)
        if closes <= now:
            errors["closes_at"] = "Closing time must be in the future."
        elif closes < min_close:
            errors["closes_at"] = f"Closing time must be at least {config.MIN_AUCTION_MINUTES:g} minute from now."
        elif closes > now + timedelta(days=config.MAX_AUCTION_DAYS, minutes=10):
            errors["closes_at"] = f"Closing time can be at most {config.MAX_AUCTION_DAYS:g} days from now."
    except ValueError as e:
        errors["closes_at"] = str(e)

    grade = quality_grade.strip() or None
    if grade and grade not in config.QUALITY_GRADES:
        errors["quality_grade"] = "Choose High Quality or Average Quality."

    # Photo: required, unless relisting one of your own listings (then the old photo is reused).
    source = None
    if relist_from:
        source = db.get(Listing, relist_from)
        if not source or source.farmer_id != user.id:
            source = None
    photo_url = None
    if photo is not None and photo.filename:
        try:
            data, ext = await read_validated_image(photo)
            photo_url = get_storage().save(data, ext, folder="crops")
        except HTTPException as e:
            errors["photo"] = e.detail
    elif source:
        photo_url = source.photo_url
    else:
        errors["photo"] = "Please add a photo of your crop."

    if errors:
        raise HTTPException(status_code=422, detail={"message": "Please fix the highlighted fields.", "fields": errors})

    listing = Listing(
        farmer_id=user.id, crop_name=name, is_custom_crop=is_custom, quantity_kg=money(qty),
        base_price=money(price), photo_url=photo_url, location=loc, quality_grade=grade, closes_at=closes,
    )
    db.add(listing)
    # Relisting replaces a closed listing that got no bids.
    if source and source.status == "closed" and not offers(source):
        source.status, source.cancel_reason = "cancelled", "relisted"
    db.commit()
    return {"id": listing.id}


@router.post("/listings/{listing_id}/cancel")
def cancel_listing(listing_id: int, user: User = Depends(get_current_user), db: DBSession = Depends(get_db)):
    """The farmer cancels a listing before a buyer is chosen. This counts towards the farmer's spam rate,
    except closing a listing that ended with no bids."""
    close_expired(db)
    with listing_lock(listing_id):
        db.expire_all()
        listing = get_listing_or_404(db, listing_id)
        if listing.farmer_id != user.id:
            raise HTTPException(status_code=403, detail="Only the seller can do this.")
        if listing.status not in ("active", "closed") or current_selection(listing):
            raise HTTPException(status_code=400, detail="This listing can no longer be cancelled.")
        bidders = offers(listing)
        listing.cancel_reason = "no_bids" if listing.status == "closed" and not bidders else "farmer"
        listing.status = "cancelled"
        for uid in bidders:
            notify(db, uid, f"{listing.farmer.name} cancelled the listing for {listing.crop_name}.", "cancelled", listing.id)
        db.commit()
        db.refresh(listing)
        payload = live_payload(listing)
    rooms.broadcast_threadsafe(listing.id, payload)
    return card(listing)


# ---------- Bids ----------

class BidIn(BaseModel):
    amount: float = Field(gt=0, lt=10_000_000, allow_inf_nan=False)  # ₹ per kg
    quantity_kg: float = Field(gt=0, lt=10_000_000, allow_inf_nan=False)


def _active_listing_for_bidder(db: DBSession, listing_id: int, user: User) -> Listing:
    listing = db.scalar(select(Listing).where(Listing.id == listing_id).options(*_load_opts()).with_for_update())
    if not listing:
        raise HTTPException(status_code=404, detail="Listing not found.")
    if listing.farmer_id == user.id:
        raise HTTPException(status_code=403, detail="You cannot bid on your own listing.")
    if listing.status != "active" or listing.closes_at <= utcnow():
        raise HTTPException(status_code=400, detail="Bidding has closed for this listing.")
    return listing


@router.post("/listings/{listing_id}/bids")
def place_bid(listing_id: int, body: BidIn, user: User = Depends(get_current_user), db: DBSession = Depends(get_db)):
    if not bid_limiter.allow(f"user:{user.id}"):
        raise HTTPException(status_code=429, detail="Too many bids. Please wait a few seconds and try again.")
    close_expired(db)
    amount, qty = money(body.amount), money(body.quantity_kg)

    # Serialise bids per listing so two bids at the same moment are handled strictly in order.
    # (with_for_update also locks the row on PostgreSQL if several server processes are used.)
    with listing_lock(listing_id):
        db.expire_all()
        listing = _active_listing_for_bidder(db, listing_id, user)
        mine = [b for b in listing.bids if b.bidder_id == user.id]
        if any(b.withdrawn for b in mine):
            raise HTTPException(status_code=400, detail="You withdrew from this auction, so you cannot bid on it again.")
        if amount < listing.base_price:
            raise HTTPException(status_code=400, detail={
                "message": f"Offer at least the base price of ₹{listing.base_price:g} per kg.", "field": "amount"})
        if qty < config.MIN_BID_QUANTITY_KG or qty > listing.quantity_kg:
            raise HTTPException(status_code=400, detail={
                "message": f"Choose between {config.MIN_BID_QUANTITY_KG:g} and {kg(listing.quantity_kg)} kg.",
                "field": "quantity_kg"})
        previous = offers(listing).get(user.id)
        if previous and round(amount * qty, 2) <= previous.total:
            raise HTTPException(status_code=400, detail={
                "message": f"Your new offer must be higher than your current total of ₹{previous.total:,.2f}. "
                           "Raise the price or the quantity.", "field": "amount"})

        leader_before = leader_id(listing)
        bid = Bid(listing=listing, bidder=user, amount=amount, quantity_kg=qty)
        db.add(bid)
        db.flush()  # sets created_at, needed for the ranking
        # Tell the person who was on top (unless they just raised their own bid) that they were outbid.
        if leader_before and leader_before != user.id and leader_id(listing) == user.id:
            notify(db, leader_before,
                   f"You are no longer the top bidder on {listing.crop_name} by {listing.farmer.name}. "
                   f"New top offer: ₹{amount:g} per kg for {kg(qty)} kg (₹{bid.total:,.2f}). Bid again before it closes.",
                   "outbid", listing.id)
        db.commit()
        db.refresh(listing)
        payload = live_payload(listing)

    rooms.broadcast_threadsafe(listing_id, payload)
    return {**payload, "message": "Your bid was placed."}


@router.post("/listings/{listing_id}/bids/withdraw")
def withdraw_bid(listing_id: int, user: User = Depends(get_current_user), db: DBSession = Depends(get_db)):
    """Take back your offer while bidding is open. Counts towards your spam rate; you cannot bid here again."""
    close_expired(db)
    with listing_lock(listing_id):
        db.expire_all()
        listing = _active_listing_for_bidder(db, listing_id, user)
        if user.id not in offers(listing):
            raise HTTPException(status_code=400, detail="You have no bid on this listing.")
        leader_before = leader_id(listing)
        for b in listing.bids:
            if b.bidder_id == user.id:
                b.withdrawn = True
        db.flush()
        new_leader = leader_id(listing)
        if leader_before == user.id and new_leader:
            notify(db, new_leader, f"You are now the top bidder on {listing.crop_name} by {listing.farmer.name}.",
                   "top_again", listing.id)
        db.commit()
        db.refresh(listing)
        payload = live_payload(listing)
    rooms.broadcast_threadsafe(listing_id, payload)
    return {**payload, "message": "Your bid was withdrawn."}


def _my_bid_status(listing: Listing, user_id: int) -> tuple[str, str | None]:
    if user_id not in offers(listing):
        return "withdrawn", None
    mine = [s for s in listing.selections if s.bidder_id == user_id]
    active_mine = next((s for s in mine if s.status not in ("declined", "refunded")), None)
    if listing.status == "active":
        return ("leading" if leader_id(listing) == user_id else "outbid"), None
    if listing.status == "cancelled":
        return "cancelled", None
    if active_mine:
        if active_mine.rank == "primary":
            return "won", None
        if listing.status == "deal_pending":
            return "backup", active_mine.rank
        return "lost", None
    if listing.status == "closed" and not any(s.bidder_id == user_id for s in mine):
        return "awaiting", None  # bidding ended, seller has not chosen yet
    return "lost", None


@router.get("/bids/mine")
def my_bids(user: User = Depends(get_current_user), db: DBSession = Depends(get_db)):
    close_expired(db)
    listing_ids = db.scalars(select(Bid.listing_id).where(Bid.bidder_id == user.id).distinct()).all()
    if not listing_ids:
        return []
    listings = db.scalars(select(Listing).where(Listing.id.in_(listing_ids)).options(*_load_opts())).all()
    pay_status = dict(db.execute(  # my escrow payment per listing (latest one that was not cancelled)
        select(Payment.listing_id, Payment.status).where(Payment.buyer_id == user.id, Payment.status != "CANCELLED")
        .order_by(Payment.id)).all())
    out = []
    for l, c in zip(listings, cards(db, listings)):
        mine = [b for b in l.bids if b.bidder_id == user.id]
        last = max(mine, key=lambda b: (b.created_at, b.id))
        status, rank = _my_bid_status(l, user.id)
        sale = deal(l)
        out.append({
            **c,
            "my_top_bid": money(last.amount),
            "my_quantity_kg": last.quantity_kg,
            "my_total": money(last.total),
            "my_last_bid_at": iso(last.created_at),
            "my_status": status,
            "backup_rank": rank,
            "can_invoice": bool(sale and sale.bidder_id == user.id),
            "payment_status": pay_status.get(l.id) if status in ("won", "lost") else None,
        })
    out.sort(key=lambda r: r["my_last_bid_at"], reverse=True)
    return out


# ---------- WebSocket ----------

@router.websocket("/ws/listings/{listing_id}")
async def listing_socket(ws: WebSocket, listing_id: int):
    await rooms.join(listing_id, ws)
    try:
        db = SessionLocal()
        try:
            listing = db.scalar(select(Listing).where(Listing.id == listing_id).options(*_load_opts()))
            if listing:
                await ws.send_json(live_payload(listing))
        finally:
            db.close()
        while True:
            await ws.receive_text()  # keep-alive pings from the client; nothing else is accepted
    except WebSocketDisconnect:
        pass
    finally:
        rooms.leave(listing_id, ws)
