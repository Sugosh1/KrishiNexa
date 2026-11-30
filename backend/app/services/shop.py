"""AgriMart helpers shared by the shop and admin routers."""
from ..models import Order, Product
from ..utils import iso, money


def product_view(p: Product) -> dict:
    return {"id": p.id, "name": p.name, "category": p.category, "brand": p.brand, "price": money(p.price),
            "stock": p.stock, "photo_url": p.photo_url, "is_active": p.is_active}


def order_view(o: Order, for_admin: bool = False) -> dict:
    out = {
        "id": o.id, "created_at": iso(o.created_at), "status": o.status,
        "product": {"id": o.product.id, "name": o.product.name, "brand": o.product.brand,
                    "category": o.product.category, "photo_url": o.product.photo_url},
        "quantity": o.quantity, "unit_price": money(o.unit_price), "subtotal": money(o.subtotal),
        "discount": money(o.discount), "total": money(o.total),
        "coupon_code": o.coupon.code if o.coupon else None, "address": o.address,
    }
    if for_admin:
        out["buyer"] = {"name": o.user.name, "phone": o.user.phone}
    return out
