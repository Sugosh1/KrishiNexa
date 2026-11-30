"""Rewards: the signed-in user's AgriMart coupons."""
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session as DBSession, selectinload

from .. import config
from ..auth import get_current_user
from ..database import get_db
from ..models import Coupon, Order, User
from ..services.rewards import coupon_view

router = APIRouter(prefix="/api/rewards", tags=["rewards"])


@router.get("")
def my_rewards(user: User = Depends(get_current_user), db: DBSession = Depends(get_db)):
    coupons = db.scalars(
        select(Coupon).where(Coupon.user_id == user.id).options(selectinload(Coupon.listing))
        .order_by(Coupon.status, Coupon.id.desc())  # "available" sorts before "used"
    ).all()
    order_of = dict(db.execute(select(Order.coupon_id, Order.id).where(Order.coupon_id.in_([c.id for c in coupons]), Order.status != "cancelled")).all())
    return {
        "percent": config.REWARD_PERCENT,
        "available": sum(c.status == "available" for c in coupons),
        "coupons": [coupon_view(c, order_of.get(c.id)) for c in coupons],
    }
