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
from ..models import Bid, Listing, Selection, User, utcnow
from ..ratelimit import RateLimiter
from ..realtime import rooms
from ..services.listings import card, close_expired, current_selection, live_payload, notify
from ..storage import get_storage, read_validated_image
from ..utils import clean_text, iso, money, to_naive_utc

router = APIRouter(prefix="/api", tags=["listings & bids"])

bid_limiter = RateLimiter(config.BID_RATE_LIMIT_COUNT, config.BID_RATE_LIMIT_SECONDS)
_listing_locks: dict[int, threading.Lock] = defaultdict(threading.Lock)
_locks_guard = threading.Lock()


def _lock_for(listing_id: int) -> threading.Lock:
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
        and bool(listing.bids)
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
        "min_bid_increment": config.MIN_BID_INCREMENT,
        "max_upload_mb": config.MAX_UPLOAD_MB,
        "reward_percent": config.REWARD_PERCENT,
        "product_categories": config.PRODUCT_CATEGORIES,
        "max_order_quantity": config.MAX_ORDER_QUANTITY,
        "chat_message_max": config.CHAT_MESSAGE_MAX,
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
    stmt = select(Listing).options(selectinload(Listing.farmer), selectinload(Listing.bids))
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
    return [card(l) for l in rows]


@router.get("/listings/mine")
def my_listings(user: User = Depends(get_current_user), db: DBSession = Depends(get_db)):
    close_expired(db)
    rows = db.scalars(
        select(Listing).where(Listing.farmer_id == user.id).options(*_load_opts()).order_by(Listing.created_at.desc())
    ).all()
    return [{**card(l), "needs_reminder": needs_reminder(l)} for l in rows]


@router.get("/listings/{listing_id}")
def get_listing(listing_id: int, user: User | None = Depends(get_optional_user), db: DBSession = Depends(get_db)):
    close_expired(db)
    listing = get_listing_or_404(db, listing_id)
    is_owner = bool(user and user.id == listing.farmer_id)
    # The chosen buyer can chat with the farmer about the deal.
    mine = next((s for s in listing.selections if user and s.rank == "primary" and s.bidder_id == user.id), None)
    return {
        **card(listing),
        "live": live_payload(listing),
        "is_owner": is_owner,
        "needs_reminder": needs_reminder(listing) if is_owner else False,
        "my_chat": {"buyer_id": user.id, "open": mine.status in ("selected", "completed")} if mine else None,
    }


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
    if source and source.status == "closed" and not source.bids:
        source.status = "cancelled"
    db.commit()
    return {"id": listing.id}


@router.post("/listings/{listing_id}/cancel")
def cancel_listing(listing_id: int, user: User = Depends(get_current_user), db: DBSession = Depends(get_db)):
    """'Close' option for a listing that ended with no bids."""
    close_expired(db)
    listing = get_listing_or_404(db, listing_id)
    if listing.farmer_id != user.id:
        raise HTTPException(status_code=403, detail="Only the seller can do this.")
    if listing.status != "closed" or listing.bids:
        raise HTTPException(status_code=400, detail="Only a closed listing with no bids can be closed this way.")
    listing.status = "cancelled"
    db.commit()
    rooms.broadcast_threadsafe(listing.id, live_payload(listing))
    return card(listing)


# ---------- Bids ----------

class BidIn(BaseModel):
    amount: float = Field(gt=0, lt=10_000_000, allow_inf_nan=False)
    seen_top: float | None = Field(default=None, allow_inf_nan=False)  # top bid the client was looking at


@router.post("/listings/{listing_id}/bids")
def place_bid(listing_id: int, body: BidIn, user: User = Depends(get_current_user), db: DBSession = Depends(get_db)):
    if not bid_limiter.allow(f"user:{user.id}"):
        raise HTTPException(status_code=429, detail="Too many bids. Please wait a few seconds and try again.")
    close_expired(db)
    amount = money(body.amount)

    # Serialise bids per listing so two bids at the same moment are handled strictly in order.
    # (with_for_update also locks the row on PostgreSQL if several server processes are used.)
    with _lock_for(listing_id):
        db.expire_all()
        listing = db.scalar(
            select(Listing).where(Listing.id == listing_id).options(*_load_opts()).with_for_update()
        )
        if not listing:
            raise HTTPException(status_code=404, detail="Listing not found.")
        if listing.farmer_id == user.id:
            raise HTTPException(status_code=403, detail="You cannot bid on your own listing.")
        if not user.name or not user.location:
            raise HTTPException(status_code=400, detail={"message": "Please add your name and location before bidding.", "code": "profile_incomplete"})
        if listing.status != "active" or listing.closes_at <= utcnow():
            raise HTTPException(status_code=400, detail="Bidding has closed for this listing.")

        top = max((b.amount for b in listing.bids), default=None)
        inc = config.MIN_BID_INCREMENT
        if top is None:
            if amount < listing.base_price:
                raise HTTPException(status_code=400, detail={
                    "message": f"Your bid must be at least the base price of ₹{listing.base_price:g} per kg.",
                    "top_bid": None})
        else:
            if amount <= top:
                raced = body.seen_top is not None and body.seen_top < top
                msg = (f"Someone just bid higher. Current top: ₹{top:g} per kg." if raced
                       else f"Your bid must be higher than the current top bid of ₹{top:g} per kg.")
                raise HTTPException(status_code=409 if raced else 400, detail={"message": msg, "top_bid": money(top)})
            if amount < top + inc:
                raise HTTPException(status_code=400, detail={
                    "message": f"Bid at least ₹{money(top + inc):g} per kg (minimum increase is ₹{inc:g}).",
                    "top_bid": money(top)})

        db.add(Bid(listing_id=listing.id, bidder_id=user.id, amount=amount))
        # Tell the person who was on top (unless they just raised their own bid) that they were outbid.
        leader = min((b for b in listing.bids if b.amount == top), key=lambda b: (b.created_at, b.id), default=None)
        if leader and leader.bidder_id != user.id:
            notify(db, leader.bidder_id,
                   f"You are no longer the top bidder on {listing.crop_name} by {listing.farmer.name}. "
                   f"New top bid: ₹{amount:g} per kg. Bid again before it closes.", "outbid", listing.id)
        db.commit()
        db.refresh(listing)
        payload = live_payload(listing)

    rooms.broadcast_threadsafe(listing_id, payload)
    return {**payload, "message": "Your bid was placed."}


def _my_bid_status(listing: Listing, user_id: int, my_top: float, top: float) -> tuple[str, str | None]:
    mine = [s for s in listing.selections if s.bidder_id == user_id]
    active_mine = next((s for s in mine if s.status != "declined"), None)
    if listing.status == "active":
        return ("leading" if my_top >= top else "outbid"), None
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
    out = []
    for l in listings:
        mine = [b for b in l.bids if b.bidder_id == user.id]
        my_top = max(b.amount for b in mine)
        status, rank = _my_bid_status(l, user.id, my_top, max(b.amount for b in l.bids))
        out.append({
            **card(l),
            "my_top_bid": money(my_top),
            "my_last_bid_at": iso(max(b.created_at for b in mine)),
            "my_status": status,
            "backup_rank": rank,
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
