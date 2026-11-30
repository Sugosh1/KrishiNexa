"""Activity labels, computed from listings and bids (never stored)."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session as DBSession

from ..models import Bid, Listing, User

LABELS = ["Farmer", "Bidder", "Both", "Registered only"]


def label_for(listing_count: int, bid_count: int) -> str:
    if listing_count and bid_count:
        return "Both"
    if listing_count:
        return "Farmer"
    if bid_count:
        return "Bidder"
    return "Registered only"


def users_with_counts(db: DBSession):
    """Rows of (User, listing_count, bid_count)."""
    lc = select(Listing.farmer_id.label("uid"), func.count(Listing.id).label("n")).group_by(Listing.farmer_id).subquery()
    bc = select(Bid.bidder_id.label("uid"), func.count(Bid.id).label("n")).group_by(Bid.bidder_id).subquery()
    stmt = (
        select(User, func.coalesce(lc.c.n, 0), func.coalesce(bc.c.n, 0))
        .outerjoin(lc, lc.c.uid == User.id)
        .outerjoin(bc, bc.c.uid == User.id)
        .order_by(User.created_at.desc())
    )
    return db.execute(stmt).all()


def label_for_user(db: DBSession, user_id: int) -> str:
    n_list = db.scalar(select(func.count(Listing.id)).where(Listing.farmer_id == user_id)) or 0
    n_bid = db.scalar(select(func.count(Bid.id)).where(Bid.bidder_id == user_id)) or 0
    return label_for(n_list, n_bid)
