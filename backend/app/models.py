"""Database tables. Plain SQLAlchemy types only, so the schema moves to PostgreSQL unchanged.

Farmer / Bidder / Both labels are NOT stored: they are computed from `listings` and `bids`.
"""
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean, DateTime, Float, ForeignKey, Integer, String, Index, func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def utcnow() -> datetime:
    # Stored as naive UTC so SQLite and PostgreSQL behave the same.
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(Base):
    """An account. Signs in with email (@gmail.com) + password; the name is the public user name (unique)."""
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    phone: Mapped[str] = mapped_column(String(10), index=True)
    location: Mapped[str] = mapped_column(String(160), default="")
    email: Mapped[str] = mapped_column(String(120), unique=True)  # stored lower-case
    password_hash: Mapped[str] = mapped_column(String(200))
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False)
    # Mock wallet, in paise (₹1 = 100) so sums never drift. No real money.
    wallet_paise: Mapped[int] = mapped_column(Integer, default=0)
    # Banned by an admin: cannot sign in; reason shown on the sign-in screen and in the Admin page.
    is_banned: Mapped[bool] = mapped_column(Boolean, default=False)
    ban_reason: Mapped[str | None] = mapped_column(String(300), nullable=True)
    banned_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class AuthSession(Base):
    """A signed-in browser. Only a SHA-256 hash of the token is stored."""
    __tablename__ = "auth_sessions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime)

    user: Mapped[User] = relationship()


class Listing(Base):
    __tablename__ = "listings"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    farmer_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    crop_name: Mapped[str] = mapped_column(String(60), index=True)
    is_custom_crop: Mapped[bool] = mapped_column(Boolean, default=False)
    quantity_kg: Mapped[float] = mapped_column(Float)
    base_price: Mapped[float] = mapped_column(Float)
    photo_url: Mapped[str] = mapped_column(String(255))
    location: Mapped[str] = mapped_column(String(160))
    quality_grade: Mapped[str | None] = mapped_column(String(30), nullable=True)
    closes_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    # active | closed | deal_pending | sold | cancelled
    status: Mapped[str] = mapped_column(String(20), default="active", index=True)
    # Why it was cancelled: "farmer" (Cancel listing; counts for the spam rate), "no_bids" or "relisted" (do not count).
    cancel_reason: Mapped[str | None] = mapped_column(String(12), nullable=True)
    # Set on the auction that is opened automatically for the quantity left over after a partial sale.
    parent_id: Mapped[int | None] = mapped_column(ForeignKey("listings.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    farmer: Mapped[User] = relationship()
    bids: Mapped[list["Bid"]] = relationship(back_populates="listing", order_by="Bid.created_at")
    selections: Mapped[list["Selection"]] = relationship(back_populates="listing", order_by="Selection.id")


class Bid(Base):
    """Every bid is kept as history. A bidder's offer is their latest bid: ₹ per kg for the kg they want.
    Bidders are ranked by the total (amount × quantity_kg). Withdrawn bids stay as history but do not count."""
    __tablename__ = "bids"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    listing_id: Mapped[int] = mapped_column(ForeignKey("listings.id", ondelete="CASCADE"), index=True)
    bidder_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    amount: Mapped[float] = mapped_column(Float)  # ₹ per kg
    quantity_kg: Mapped[float] = mapped_column(Float)
    withdrawn: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    @property
    def total(self) -> float:
        return round(self.amount * self.quantity_kg, 2)

    listing: Mapped[Listing] = relationship(back_populates="bids")
    bidder: Mapped[User] = relationship()


class Selection(Base):
    __tablename__ = "selections"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    listing_id: Mapped[int] = mapped_column(ForeignKey("listings.id", ondelete="CASCADE"), index=True)
    bidder_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    rank: Mapped[str] = mapped_column(String(10))  # primary | backup1 | backup2
    status: Mapped[str] = mapped_column(String(12))  # selected | declined | completed | waiting | refunded
    # The bidder's offer when chosen (kept for the deal and the invoice).
    price_per_kg: Mapped[float] = mapped_column(Float)
    quantity_kg: Mapped[float] = mapped_column(Float)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    listing: Mapped[Listing] = relationship(back_populates="selections")
    bidder: Mapped[User] = relationship()


class Notification(Base):
    __tablename__ = "notifications"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    message: Mapped[str] = mapped_column(String(300))
    type: Mapped[str] = mapped_column(String(30))
    listing_id: Mapped[int | None] = mapped_column(ForeignKey("listings.id", ondelete="SET NULL"), nullable=True)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Product(Base):
    """AgriMart item added by an admin. Removed products are hidden (kept for old orders)."""
    __tablename__ = "products"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    category: Mapped[str] = mapped_column(String(20), index=True)  # seeds | fertilizers | equipment
    brand: Mapped[str] = mapped_column(String(60))
    price: Mapped[float] = mapped_column(Float)  # ₹ per item
    stock: Mapped[int] = mapped_column(Integer)
    photo_url: Mapped[str] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Coupon(Base):
    """10% AgriMart reward. One per completed crop sale (listing), used on one order."""
    __tablename__ = "coupons"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    percent: Mapped[int] = mapped_column(Integer, default=10)
    listing_id: Mapped[int | None] = mapped_column(ForeignKey("listings.id", ondelete="SET NULL"), unique=True, nullable=True)
    status: Mapped[str] = mapped_column(String(10), default="available")  # available | used
    used_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    listing: Mapped[Listing | None] = relationship()


class Order(Base):
    """'Buy now' order for one product. Cash on delivery; no online payment yet."""
    __tablename__ = "orders"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), index=True)
    quantity: Mapped[int] = mapped_column(Integer)
    unit_price: Mapped[float] = mapped_column(Float)
    subtotal: Mapped[float] = mapped_column(Float)
    discount: Mapped[float] = mapped_column(Float, default=0)
    total: Mapped[float] = mapped_column(Float)
    coupon_id: Mapped[int | None] = mapped_column(ForeignKey("coupons.id"), nullable=True)
    address: Mapped[str] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(12), default="placed")  # placed | delivered | cancelled
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    user: Mapped[User] = relationship()
    product: Mapped[Product] = relationship()
    coupon: Mapped[Coupon | None] = relationship()


class Message(Base):
    """Chat about a deal. One conversation per (listing, buyer): the farmer and the buyer they chose."""
    __tablename__ = "messages"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    listing_id: Mapped[int] = mapped_column(ForeignKey("listings.id", ondelete="CASCADE"))
    buyer_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    sender_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    body: Mapped[str] = mapped_column(String(500))
    is_read: Mapped[bool] = mapped_column(Boolean, default=False)  # read by the other person
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class WalletTxn(Base):
    """One wallet movement. amount_paise is + for money in, - for money out."""
    __tablename__ = "wallet_txns"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    # deposit | withdraw | escrow_pay | escrow_release | escrow_refund
    kind: Mapped[str] = mapped_column(String(20))
    amount_paise: Mapped[int] = mapped_column(Integer)
    balance_after_paise: Mapped[int] = mapped_column(Integer)
    payment_id: Mapped[int | None] = mapped_column(ForeignKey("payments.id", ondelete="SET NULL"), nullable=True)
    note: Mapped[str] = mapped_column(String(200), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Payment(Base):
    """Escrow for one deal (one chosen buyer of one listing). Simulated: money moves between mock wallets.

    AWAITING_PAYMENT -> (buyer pays) PAYMENT_HELD -> COMPLETED (buyer confirms delivery, or nobody complains
    before release_at). PAYMENT_HELD -> DISPUTED -> admin: COMPLETED | REFUNDED | PARTIALLY_SETTLED.
    CANCELLED = the farmer said the deal fell through before the buyer paid."""
    __tablename__ = "payments"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    listing_id: Mapped[int] = mapped_column(ForeignKey("listings.id", ondelete="CASCADE"), index=True)
    selection_id: Mapped[int] = mapped_column(ForeignKey("selections.id", ondelete="CASCADE"), unique=True)
    buyer_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    farmer_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    amount_paise: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(20), default="AWAITING_PAYMENT", index=True)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    release_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)  # automatic release time
    released_paise: Mapped[int] = mapped_column(Integer, default=0)  # to the farmer
    refunded_paise: Mapped[int] = mapped_column(Integer, default=0)  # back to the buyer
    settled_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    listing: Mapped[Listing] = relationship()
    selection: Mapped[Selection] = relationship()
    buyer: Mapped[User] = relationship(foreign_keys=[buyer_id])
    farmer: Mapped[User] = relationship(foreign_keys=[farmer_id])
    events: Mapped[list["PaymentEvent"]] = relationship(order_by="PaymentEvent.id", cascade="all, delete-orphan")
    dispute: Mapped["Dispute | None"] = relationship(back_populates="payment", uselist=False)


class PaymentEvent(Base):
    """Timeline of a payment ("View transaction")."""
    __tablename__ = "payment_events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    payment_id: Mapped[int] = mapped_column(ForeignKey("payments.id", ondelete="CASCADE"), index=True)
    status: Mapped[str] = mapped_column(String(20))
    note: Mapped[str] = mapped_column(String(300), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Dispute(Base):
    """Buyer's complaint about a held payment. Both sides can add photos; an admin decides."""
    __tablename__ = "disputes"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    payment_id: Mapped[int] = mapped_column(ForeignKey("payments.id", ondelete="CASCADE"), unique=True)
    reason: Mapped[str] = mapped_column(String(20))  # wrong_quantity | poor_quality | damaged | not_delivered | other
    description: Mapped[str] = mapped_column(String(1000))
    buyer_photos: Mapped[str] = mapped_column(String(1000), default="")  # newline-separated photo URLs
    farmer_response: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    farmer_photos: Mapped[str] = mapped_column(String(1000), default="")
    farmer_responded_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    status: Mapped[str] = mapped_column(String(10), default="open")  # open | resolved
    outcome: Mapped[str | None] = mapped_column(String(10), nullable=True)  # release | refund | partial
    admin_note: Mapped[str | None] = mapped_column(String(500), nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    payment: Mapped[Payment] = relationship(back_populates="dispute")


Index("ix_messages_thread", Message.listing_id, Message.buyer_id, Message.id)
Index("ix_bids_listing_bidder", Bid.listing_id, Bid.bidder_id)
# No two users with the same name, ignoring upper/lower case ("ravi" == "Ravi").
Index("uq_users_name_lower", func.lower(User.name), unique=True)
