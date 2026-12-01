"""Escrow actions on a deal: the buyer pays, confirms delivery or raises a problem; the farmer answers a problem.
Also "my payments" for both sides. An admin decides disputes in routers/admin.py."""
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import or_, select
from sqlalchemy.orm import Session as DBSession

from .. import config
from ..auth import get_current_user
from ..database import get_db
from ..models import Payment, User
from ..realtime import rooms
from ..ratelimit import RateLimiter
from ..services import escrow
from ..services.listings import close_expired, live_payload
from ..storage import get_storage, read_validated_image
from .listings import get_listing_or_404

router = APIRouter(tags=["escrow payments"])
dispute_limiter = RateLimiter(5, 3600)


def _deal_payment(db: DBSession, listing_id: int, user: User) -> Payment:
    """The current deal's payment, for its buyer or farmer only."""
    close_expired(db)
    listing = get_listing_or_404(db, listing_id)
    p = escrow.payment_for(db, listing)
    if p is None or user.id not in (p.buyer_id, p.farmer_id):
        raise HTTPException(status_code=404, detail="No payment for you on this listing.")
    return p


def _done(db: DBSession, p: Payment, user: User) -> dict:
    db.commit()
    db.refresh(p)
    rooms.broadcast_threadsafe(p.listing_id, live_payload(p.listing))
    return escrow.payment_view(p, user)


@router.get("/api/listings/{listing_id}/payment")
def get_payment(listing_id: int, user: User = Depends(get_current_user), db: DBSession = Depends(get_db)):
    return escrow.payment_view(_deal_payment(db, listing_id, user), user)


def _buyer_payment(db: DBSession, listing_id: int, user: User) -> Payment:
    p = _deal_payment(db, listing_id, user)
    if p.buyer_id != user.id:
        raise HTTPException(status_code=403, detail="Only the buyer can do this.")
    return p


@router.post("/api/listings/{listing_id}/payment/pay")
def pay(listing_id: int, user: User = Depends(get_current_user), db: DBSession = Depends(get_db)):
    p = _buyer_payment(db, listing_id, user)
    escrow.pay(db, p, user)
    return _done(db, p, user)


@router.post("/api/listings/{listing_id}/payment/confirm")
def confirm_delivery(listing_id: int, user: User = Depends(get_current_user), db: DBSession = Depends(get_db)):
    p = _buyer_payment(db, listing_id, user)
    escrow.confirm_delivery(db, p)
    return _done(db, p, user)


async def _save_photos(photos: list[UploadFile] | None) -> list[str]:
    photos = [ph for ph in (photos or []) if ph and ph.filename]
    if len(photos) > config.DISPUTE_MAX_PHOTOS:
        raise HTTPException(status_code=400, detail={"message": f"Add at most {config.DISPUTE_MAX_PHOTOS} photos.", "field": "photos"})
    urls = []
    for ph in photos:
        data, ext = await read_validated_image(ph)
        urls.append(get_storage().save(data, ext, folder="disputes"))
    return urls


def _text(raw: str, field: str, label: str) -> str:
    text = (raw or "").strip()
    if len(text) < 10:
        raise HTTPException(status_code=400, detail={"message": f"Please describe {label} (at least 10 characters).", "field": field})
    if len(text) > config.DISPUTE_TEXT_MAX:
        raise HTTPException(status_code=400, detail={"message": f"Keep it under {config.DISPUTE_TEXT_MAX} characters.", "field": field})
    return text


@router.post("/api/listings/{listing_id}/payment/dispute", status_code=201)
async def raise_dispute(listing_id: int, reason: str = Form(""), description: str = Form(""),
                        photos: list[UploadFile] | None = File(None),
                        user: User = Depends(get_current_user), db: DBSession = Depends(get_db)):
    p = _buyer_payment(db, listing_id, user)
    if reason not in config.DISPUTE_REASONS:
        raise HTTPException(status_code=400, detail={"message": "Choose what went wrong.", "field": "reason"})
    text = _text(description, "description", "the problem")
    if p.status != "PAYMENT_HELD":
        raise HTTPException(status_code=400, detail="You can raise a problem only while your payment is held.")
    if not dispute_limiter.allow(f"user:{user.id}"):
        raise HTTPException(status_code=429, detail="Too many complaints. Please try again later.")
    urls = await _save_photos(photos)
    escrow.raise_dispute(db, p, reason, text, urls)
    return _done(db, p, user)


@router.post("/api/listings/{listing_id}/payment/dispute/response")
async def respond_to_dispute(listing_id: int, response: str = Form(""), photos: list[UploadFile] | None = File(None),
                             user: User = Depends(get_current_user), db: DBSession = Depends(get_db)):
    p = _deal_payment(db, listing_id, user)
    if p.farmer_id != user.id:
        raise HTTPException(status_code=403, detail="Only the farmer can answer this problem.")
    text = _text(response, "response", "your side")
    urls = await _save_photos(photos)
    escrow.respond(db, p, text, urls)
    return _done(db, p, user)


@router.get("/api/payments/mine")
def my_payments(user: User = Depends(get_current_user), db: DBSession = Depends(get_db)):
    """Every escrow payment where I am the buyer or the farmer, newest first (cancelled ones left out)."""
    rows = db.scalars(select(Payment).where(or_(Payment.buyer_id == user.id, Payment.farmer_id == user.id),
                                            Payment.status != "CANCELLED").order_by(Payment.id.desc())).all()
    views = [escrow.payment_view(p, user) for p in rows]
    return {"as_buyer": [v for v in views if v["role"] == "buyer"], "as_farmer": [v for v in views if v["role"] == "farmer"]}
