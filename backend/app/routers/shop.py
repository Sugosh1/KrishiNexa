"""AgriMart: products added by admins; anyone can buy (cash on delivery). Farmers can apply a reward coupon."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import case, or_, select, update
from sqlalchemy.orm import Session as DBSession, selectinload

from .. import config
from ..auth import get_current_user
from ..database import get_db
from ..models import Coupon, Order, Product, User, utcnow
from ..ratelimit import RateLimiter
from ..services.shop import order_view, product_view
from ..utils import clean_text, money

# Seeds first, then fertilizers, then equipment (the order of config.PRODUCT_CATEGORIES).
_CATEGORY_ORDER = case({k: i for i, k in enumerate(config.PRODUCT_CATEGORIES)}, value=Product.category, else_=99)

router = APIRouter(prefix="/api/shop", tags=["agrimart"])
order_limiter = RateLimiter(5, 30)


@router.get("/products")
def products(category: str | None = None, q: str | None = None, db: DBSession = Depends(get_db)):
    stmt = select(Product).where(Product.is_active.is_(True))
    if category:
        if category not in config.PRODUCT_CATEGORIES:
            raise HTTPException(status_code=400, detail="Unknown category.")
        stmt = stmt.where(Product.category == category)
    term = clean_text(q, 60) if q else ""
    if term:
        like = f"%{term}%"
        stmt = stmt.where(or_(Product.name.ilike(like), Product.brand.ilike(like)))
    rows = db.scalars(stmt.order_by(_CATEGORY_ORDER, Product.name)).all()
    return {"categories": config.PRODUCT_CATEGORIES, "products": [product_view(p) for p in rows]}


class OrderIn(BaseModel):
    product_id: int
    quantity: int = Field(ge=1, le=config.MAX_ORDER_QUANTITY)
    address: str = Field(min_length=1, max_length=400)
    coupon_id: int | None = None


@router.post("/orders", status_code=201)
def buy_now(body: OrderIn, user: User = Depends(get_current_user), db: DBSession = Depends(get_db)):
    if not order_limiter.allow(f"user:{user.id}"):
        raise HTTPException(status_code=429, detail="Too many orders. Please wait a moment and try again.")
    address = clean_text(body.address, 200)
    if len(address) < 5:
        raise HTTPException(status_code=422, detail={"message": "Enter the delivery address.", "fields": {"address": "Enter the delivery address."}})
    product = db.get(Product, body.product_id)
    if not product or not product.is_active:
        raise HTTPException(status_code=404, detail="This product is no longer sold.")

    # Take the stock in one statement so two buyers can never get the last item twice.
    taken = db.execute(
        update(Product).where(Product.id == product.id, Product.is_active.is_(True), Product.stock >= body.quantity)
        .values(stock=Product.stock - body.quantity)
    ).rowcount
    if not taken:
        db.rollback()
        db.refresh(product)
        msg = "Out of stock." if product.stock <= 0 else f"Only {product.stock} left. Choose a smaller quantity."
        raise HTTPException(status_code=409, detail={"message": msg, "stock": product.stock})

    subtotal = money(product.price * body.quantity)
    discount, coupon = 0.0, None
    if body.coupon_id is not None:
        used = db.execute(
            update(Coupon).where(Coupon.id == body.coupon_id, Coupon.user_id == user.id, Coupon.status == "available")
            .values(status="used", used_at=utcnow())
        ).rowcount
        if not used:
            db.rollback()
            raise HTTPException(status_code=400, detail="This coupon cannot be used (already used, or not yours).")
        coupon = db.get(Coupon, body.coupon_id)
        discount = money(subtotal * coupon.percent / 100)

    order = Order(user_id=user.id, product_id=product.id, quantity=body.quantity, unit_price=product.price,
                  subtotal=subtotal, discount=discount, total=money(subtotal - discount),
                  coupon_id=coupon.id if coupon else None, address=address)
    db.add(order)
    db.commit()
    db.refresh(order)
    return order_view(order)


@router.get("/orders/mine")
def my_orders(user: User = Depends(get_current_user), db: DBSession = Depends(get_db)):
    rows = db.scalars(
        select(Order).where(Order.user_id == user.id)
        .options(selectinload(Order.product), selectinload(Order.coupon)).order_by(Order.id.desc())
    ).all()
    return [order_view(o) for o in rows]
