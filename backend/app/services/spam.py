"""Spam rate = cancellations ÷ bids × 100, shown so people can spot unreliable buyers and sellers.

* Bidder: auctions they withdrew from ÷ auctions they bid in. Raising your own offer is still the same bid.
* Farmer: listings they cancelled ÷ listings they posted. Closing a listing that got no bids does not count.
"""
from sqlalchemy import distinct, func, select
from sqlalchemy.orm import Session as DBSession

from ..models import Bid, Listing


def _rate(cancelled: int, total: int) -> dict:
    return {"cancelled": cancelled, "total": total,
            "rate": round(min(cancelled, total) / total * 100, 1) if total else None}


def bidder_rates(db: DBSession, user_ids) -> dict[int, dict]:
    ids = list(set(user_ids))
    if not ids:
        return {}
    bids = dict(db.execute(
        select(Bid.bidder_id, func.count(distinct(Bid.listing_id))).where(Bid.bidder_id.in_(ids)).group_by(Bid.bidder_id)
    ).all())
    withdrawn = dict(db.execute(
        select(Bid.bidder_id, func.count(distinct(Bid.listing_id)))
        .where(Bid.bidder_id.in_(ids), Bid.withdrawn.is_(True)).group_by(Bid.bidder_id)
    ).all())
    return {uid: _rate(withdrawn.get(uid, 0), bids.get(uid, 0)) for uid in ids}


def farmer_rates(db: DBSession, user_ids) -> dict[int, dict]:
    ids = list(set(user_ids))
    if not ids:
        return {}
    posted = dict(db.execute(
        select(Listing.farmer_id, func.count(Listing.id)).where(Listing.farmer_id.in_(ids)).group_by(Listing.farmer_id)
    ).all())
    cancelled = dict(db.execute(
        select(Listing.farmer_id, func.count(Listing.id))
        .where(Listing.farmer_id.in_(ids), Listing.cancel_reason == "farmer").group_by(Listing.farmer_id)
    ).all())
    return {uid: _rate(cancelled.get(uid, 0), posted.get(uid, 0)) for uid in ids}


def user_rates(db: DBSession, user_id: int) -> dict:
    return {"as_bidder": bidder_rates(db, [user_id])[user_id], "as_farmer": farmer_rates(db, [user_id])[user_id]}
