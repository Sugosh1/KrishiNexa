"""Reward coupons: a farmer earns one 10% AgriMart coupon for every crop sale completed with a bidder."""
import secrets
import string

from sqlalchemy import select
from sqlalchemy.orm import Session as DBSession

from .. import config
from ..models import Coupon, Listing
from ..utils import iso
from .listings import deal, notify

_ALPHABET = string.ascii_uppercase.replace("O", "").replace("I", "") + "23456789"  # no 0/O, 1/I mix-ups


def _new_code(db: DBSession) -> str:
    while True:
        code = f"KN{config.REWARD_PERCENT}-" + "".join(secrets.choice(_ALPHABET) for _ in range(6))
        if not db.scalar(select(Coupon.id).where(Coupon.code == code)):
            return code


def issue_for_sale(db: DBSession, listing: Listing) -> Coupon | None:
    """Called when the farmer marks the deal completed. At most one coupon per listing."""
    if db.scalar(select(Coupon.id).where(Coupon.listing_id == listing.id)):
        return None
    coupon = Coupon(user_id=listing.farmer_id, code=_new_code(db), percent=config.REWARD_PERCENT, listing_id=listing.id)
    db.add(coupon)
    notify(db, listing.farmer_id,
           f"You earned a {config.REWARD_PERCENT}% AgriMart coupon ({coupon.code}) for selling your {listing.crop_name}. "
           "Open Rewards to see it.", "reward", listing.id)
    return coupon


def coupon_view(c: Coupon, order_id: int | None = None) -> dict:
    return {
        "id": c.id, "code": c.code, "percent": c.percent, "status": c.status,
        "created_at": iso(c.created_at), "used_at": iso(c.used_at), "order_id": order_id,
        "sale": {"listing_id": c.listing.id, "crop_name": c.listing.crop_name,
                 "quantity_kg": sold.quantity_kg if (sold := deal(c.listing)) else c.listing.quantity_kg}
        if c.listing else None,
    }
