"""Admin page API. Only accounts marked as admin (users.is_admin) can use it.

Shows users with the details they entered, listings and overall stats, and manages AgriMart
(add / edit / remove products, see orders and mark them delivered or cancelled).
"""
from collections import Counter

import math

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from pydantic import BaseModel
from sqlalchemy import case, func, select, update
from sqlalchemy.orm import Session as DBSession, selectinload

from .. import config
from ..auth import get_admin
from ..database import get_db
from ..models import Bid, Coupon, Listing, Order, Product, User
from ..services.labels import LABELS, label_for, users_with_counts
from ..services.listings import cards, close_expired, notify
from ..services.spam import bidder_rates, farmer_rates
from ..services.shop import order_view, product_view
from ..storage import get_storage, read_validated_image
from ..utils import clean_text, iso, money

# Seeds first, then fertilizers, then equipment (the order of config.PRODUCT_CATEGORIES).
_CATEGORY_ORDER = case({k: i for i, k in enumerate(config.PRODUCT_CATEGORIES)}, value=Product.category, else_=99)

router = APIRouter(prefix="/api/admin", tags=["admin"], dependencies=[Depends(get_admin)])


@router.get("/stats")
def stats(db: DBSession = Depends(get_db)):
    close_expired(db)
    label_counts = Counter(label_for(nl, nb) for _, nl, nb in users_with_counts(db))
    by_status = dict(db.execute(select(Listing.status, func.count(Listing.id)).group_by(Listing.status)).all())
    top_listed = db.execute(
        select(Listing.crop_name, func.count(Listing.id).label("n")).group_by(Listing.crop_name)
        .order_by(func.count(Listing.id).desc(), Listing.crop_name).limit(5)
    ).all()
    top_bid_on = db.execute(
        select(Listing.crop_name, func.count(Bid.id).label("n")).join(Bid, Bid.listing_id == Listing.id)
        .group_by(Listing.crop_name).order_by(func.count(Bid.id).desc(), Listing.crop_name).limit(5)
    ).all()
    return {
        "total_users": db.scalar(select(func.count(User.id))) or 0,
        "labels": {k: label_counts.get(k, 0) for k in LABELS},
        "total_listings": db.scalar(select(func.count(Listing.id))) or 0,
        "listings_by_status": {s: by_status.get(s, 0) for s in ["active", "closed", "deal_pending", "sold", "cancelled"]},
        "total_bids": db.scalar(select(func.count(Bid.id))) or 0,
        "active_auctions": by_status.get("active", 0),
        "top_listed_crops": [{"crop": c, "count": n} for c, n in top_listed],
        "top_bid_crops": [{"crop": c, "count": n} for c, n in top_bid_on],
        "products": db.scalar(select(func.count(Product.id)).where(Product.is_active.is_(True))) or 0,
        "orders": db.scalar(select(func.count(Order.id))) or 0,
        "coupons_issued": db.scalar(select(func.count(Coupon.id))) or 0,
        "coupons_used": db.scalar(select(func.count(Coupon.id)).where(Coupon.status == "used")) or 0,
    }


@router.get("/users")
def users(q: str | None = None, label: str | None = Query(None), db: DBSession = Depends(get_db)):
    term = clean_text(q, 60).lower() if q else ""
    rows = users_with_counts(db)
    ids = [u.id for u, _, _ in rows]
    bidder, farmer = bidder_rates(db, ids), farmer_rates(db, ids)
    out = []
    for u, nl, nb in rows:
        lab = label_for(nl, nb)
        if label and lab != label:
            continue
        if term and term not in u.name.lower() and term not in u.phone and term not in u.email:
            continue
        out.append({"id": u.id, "name": u.name, "phone": u.phone, "email": u.email, "location": u.location,
                    "label": lab, "is_admin": u.is_admin, "listings": nl, "bids": nb, "joined": iso(u.created_at),
                    "spam_bidder": bidder.get(u.id, {}).get("rate"), "spam_farmer": farmer.get(u.id, {}).get("rate")})
    return out


@router.get("/listings")
def listings(db: DBSession = Depends(get_db)):
    close_expired(db)
    rows = db.scalars(
        select(Listing).options(selectinload(Listing.farmer), selectinload(Listing.bids).selectinload(Bid.bidder),
                                selectinload(Listing.selections)).order_by(Listing.created_at.desc())
    ).all()
    return cards(db, rows)


# ---------------------------------------------------------------- AgriMart

def _product_fields(name: str, category: str, brand: str, price: str, stock: str) -> tuple[dict, dict]:
    errors, out = {}, {}
    out["name"] = clean_text(name, 80)
    if len(out["name"]) < 2:
        errors["name"] = "Enter the product name."
    out["category"] = category
    if category not in config.PRODUCT_CATEGORIES:
        errors["category"] = "Choose Seeds, Fertilizers or Equipment."
    out["brand"] = clean_text(brand, 60)
    if not out["brand"]:
        errors["brand"] = "Enter the brand."
    try:
        out["price"] = money(float(price))
        if not math.isfinite(out["price"]) or out["price"] <= 0 or out["price"] > config.MAX_PRODUCT_PRICE:
            raise ValueError
    except ValueError:
        errors["price"] = f"Enter a price between ₹1 and ₹{config.MAX_PRODUCT_PRICE:,}."
    try:
        out["stock"] = int(stock)
        if out["stock"] < 0 or out["stock"] > 100_000:
            raise ValueError
    except ValueError:
        errors["stock"] = "Enter how many are in stock (0 or more, whole number)."
    return out, errors


@router.get("/products")
def admin_products(db: DBSession = Depends(get_db)):
    rows = db.scalars(select(Product).where(Product.is_active.is_(True)).order_by(_CATEGORY_ORDER, Product.name)).all()
    return {"categories": config.PRODUCT_CATEGORIES, "products": [product_view(p) for p in rows]}


@router.post("/products", status_code=201)
async def add_product(name: str = Form(""), category: str = Form(""), brand: str = Form(""), price: str = Form(""),
                      stock: str = Form(""), photo: UploadFile | None = File(None), db: DBSession = Depends(get_db)):
    fields, errors = _product_fields(name, category, brand, price, stock)
    if not photo or not photo.filename:
        errors["photo"] = "Add a photo of the product."
    if errors:
        raise HTTPException(status_code=422, detail={"message": "Please check the highlighted fields.", "fields": errors})
    data, ext = await read_validated_image(photo)
    p = Product(**fields, photo_url=get_storage().save(data, ext, "products"))
    db.add(p)
    db.commit()
    db.refresh(p)
    return product_view(p)


@router.post("/products/{product_id}")
async def edit_product(product_id: int, name: str = Form(""), category: str = Form(""), brand: str = Form(""),
                       price: str = Form(""), stock: str = Form(""), photo: UploadFile | None = File(None),
                       db: DBSession = Depends(get_db)):
    p = db.get(Product, product_id)
    if not p or not p.is_active:
        raise HTTPException(status_code=404, detail="Product not found.")
    fields, errors = _product_fields(name, category, brand, price, stock)
    if errors:
        raise HTTPException(status_code=422, detail={"message": "Please check the highlighted fields.", "fields": errors})
    if photo and photo.filename:
        data, ext = await read_validated_image(photo)
        p.photo_url = get_storage().save(data, ext, "products")
    for k, v in fields.items():
        setattr(p, k, v)
    db.commit()
    return product_view(p)


@router.delete("/products/{product_id}")
def remove_product(product_id: int, db: DBSession = Depends(get_db)):
    """Hide the product from AgriMart. It is kept so old orders still show what was bought."""
    p = db.get(Product, product_id)
    if not p or not p.is_active:
        raise HTTPException(status_code=404, detail="Product not found.")
    p.is_active = False
    db.commit()
    return {"ok": True}


@router.get("/orders")
def admin_orders(db: DBSession = Depends(get_db)):
    rows = db.scalars(
        select(Order).options(selectinload(Order.product), selectinload(Order.coupon), selectinload(Order.user))
        .order_by(Order.id.desc())
    ).all()
    return [order_view(o, for_admin=True) for o in rows]


class OrderStatusIn(BaseModel):
    status: str


@router.post("/orders/{order_id}/status")
def set_order_status(order_id: int, body: OrderStatusIn, db: DBSession = Depends(get_db)):
    o = db.get(Order, order_id)
    if not o:
        raise HTTPException(status_code=404, detail="Order not found.")
    if body.status not in ("delivered", "cancelled"):
        raise HTTPException(status_code=400, detail="Status must be delivered or cancelled.")
    if o.status != "placed":
        raise HTTPException(status_code=400, detail=f"This order is already {o.status}.")
    o.status = body.status
    if body.status == "cancelled":
        # Give back the stock and the coupon.
        db.execute(update(Product).where(Product.id == o.product_id).values(stock=Product.stock + o.quantity))
        if o.coupon_id:
            db.execute(update(Coupon).where(Coupon.id == o.coupon_id).values(status="available", used_at=None))
        notify(db, o.user_id, f"Your AgriMart order #{o.id} ({o.product.name}) was cancelled."
               + (" Your coupon can be used again." if o.coupon_id else ""), "order")
    else:
        notify(db, o.user_id, f"Your AgriMart order #{o.id} ({o.product.name}) was delivered.", "order")
    db.commit()
    db.refresh(o)
    return order_view(o, for_admin=True)
