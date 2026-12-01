"""Deal chat between a farmer and the buyer they chose for a listing.

One conversation per (listing, buyer). It exists once the farmer picks that bidder as the buyer.
Messages can be sent while the deal is open or after it is completed; if the deal was declined the
conversation stays readable but closed.
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session as DBSession, selectinload

from .. import config
from ..auth import get_current_user
from ..database import get_db
from ..models import Listing, Message, Selection, User
from ..ratelimit import RateLimiter
from ..utils import clean_text, iso

router = APIRouter(prefix="/api/chats", tags=["chat"])
chat_limiter = RateLimiter(10, 10)


def _threads(db: DBSession, user: User) -> list[Selection]:
    """Selections that open a chat for this user: they are the farmer, or the chosen (primary) buyer."""
    return db.scalars(
        select(Selection).join(Listing, Listing.id == Selection.listing_id)
        .where(Selection.rank == "primary", or_(Listing.farmer_id == user.id, Selection.bidder_id == user.id))
        .options(selectinload(Selection.listing).selectinload(Listing.farmer), selectinload(Selection.bidder))
    ).all()


def _thread_or_404(db: DBSession, user: User, listing_id: int, buyer_id: int) -> Selection:
    sel = db.scalar(
        select(Selection).where(Selection.listing_id == listing_id, Selection.bidder_id == buyer_id, Selection.rank == "primary")
        .options(selectinload(Selection.listing).selectinload(Listing.farmer), selectinload(Selection.bidder))
    )
    if not sel or user.id not in (sel.listing.farmer_id, sel.bidder_id):
        raise HTTPException(status_code=404, detail="Chat not found.")
    return sel


def _meta(sel: Selection, user: User) -> dict:
    l = sel.listing
    i_am_farmer = user.id == l.farmer_id
    other = sel.bidder if i_am_farmer else l.farmer
    return {
        "listing_id": l.id, "buyer_id": sel.bidder_id, "crop_name": l.crop_name, "quantity_kg": sel.quantity_kg,
        "photo_url": l.photo_url, "listing_status": l.status,
        "my_role": "farmer" if i_am_farmer else "buyer",
        "other": {"name": other.name, "role": "buyer" if i_am_farmer else "farmer"},
        "can_send": sel.status in ("selected", "completed"),
    }


def _unread_filter(user: User):
    return (Message.sender_id != user.id, Message.is_read.is_(False))


@router.get("")
def my_chats(user: User = Depends(get_current_user), db: DBSession = Depends(get_db)):
    out = []
    for sel in _threads(db, user):
        thread = (Message.listing_id == sel.listing_id, Message.buyer_id == sel.bidder_id)
        last = db.scalar(select(Message).where(*thread).order_by(Message.id.desc()).limit(1))
        unread = db.scalar(select(func.count(Message.id)).where(*thread, *_unread_filter(user))) or 0
        out.append({**_meta(sel, user), "unread": unread,
                    "last": {"body": last.body, "mine": last.sender_id == user.id, "created_at": iso(last.created_at)} if last else None,
                    "_sort": iso(last.created_at) if last else iso(sel.created_at)})
    out.sort(key=lambda c: c.pop("_sort") or "", reverse=True)
    return {"unread": sum(c["unread"] for c in out), "chats": out}


@router.get("/unread")
def unread_count(user: User = Depends(get_current_user), db: DBSession = Depends(get_db)):
    """Small call for the chat icon badge."""
    n = 0
    for sel in _threads(db, user):
        n += db.scalar(select(func.count(Message.id)).where(
            Message.listing_id == sel.listing_id, Message.buyer_id == sel.bidder_id, *_unread_filter(user))) or 0
    return {"unread": n}


def _message(m: Message, user: User, names: dict[int, str]) -> dict:
    return {"id": m.id, "body": m.body, "mine": m.sender_id == user.id, "sender": names.get(m.sender_id, ""),
            "created_at": iso(m.created_at)}


@router.get("/{listing_id}/{buyer_id}")
def messages(listing_id: int, buyer_id: int, after: int = Query(0, ge=0),
             user: User = Depends(get_current_user), db: DBSession = Depends(get_db)):
    sel = _thread_or_404(db, user, listing_id, buyer_id)
    thread = (Message.listing_id == listing_id, Message.buyer_id == buyer_id)
    rows = db.scalars(select(Message).where(*thread, Message.id > after).order_by(Message.id).limit(200)).all()
    if any(m.sender_id != user.id and not m.is_read for m in rows):
        db.execute(update(Message).where(*thread, *_unread_filter(user)).values(is_read=True))
        db.commit()
    names = {sel.listing.farmer_id: sel.listing.farmer.name, sel.bidder_id: sel.bidder.name}
    return {**_meta(sel, user), "messages": [_message(m, user, names) for m in rows]}


class MessageIn(BaseModel):
    body: str = Field(min_length=1, max_length=2000)


@router.post("/{listing_id}/{buyer_id}", status_code=201)
def send(listing_id: int, buyer_id: int, body: MessageIn, user: User = Depends(get_current_user), db: DBSession = Depends(get_db)):
    sel = _thread_or_404(db, user, listing_id, buyer_id)
    if sel.status not in ("selected", "completed"):
        raise HTTPException(status_code=400, detail="This deal was declined, so the chat is closed.")
    if not chat_limiter.allow(f"user:{user.id}"):
        raise HTTPException(status_code=429, detail="You are sending messages too fast. Please wait a few seconds.")
    text = clean_text(body.body, config.CHAT_MESSAGE_MAX)
    if not text:
        raise HTTPException(status_code=422, detail="Type a message.")
    m = Message(listing_id=listing_id, buyer_id=buyer_id, sender_id=user.id, body=text)
    db.add(m)
    db.commit()
    db.refresh(m)
    names = {sel.listing.farmer_id: sel.listing.farmer.name, sel.bidder_id: sel.bidder.name}
    return _message(m, user, names)
