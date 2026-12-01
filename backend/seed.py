"""Reset the database and load clearly-fake demo data.

    python seed.py

Creates 10 demo accounts plus an admin (emails and passwords are printed at the end and listed in the
README), active and closed listings with bids (each bid has a price per kg and a quantity), withdrawn bids
and cancelled listings (spam rates), a deal in progress with backups, a full sale and a part sale whose
leftover quantity is up for bidding again, 43 AgriMart products, reward coupons, orders and deal chats.
Crop photos are real photos of crop stacks from seed_assets/crops (Fruits-360, CC BY-SA 4.0, see CREDITS.md).
Product photos are real photos from public GitHub repositories, demo only (see seed_assets/products/CREDITS.md).
"""
import json
import os
import random
import shutil
from collections import Counter
from datetime import timedelta
from pathlib import Path

from app import config
from app.auth import hash_password
from app.database import Base, SessionLocal, engine
from app import models  # noqa: F401
from app.models import (
    Bid, Coupon, Dispute, Listing, Message, Notification, Order, Payment, PaymentEvent, Product, Selection, User, WalletTxn,
    utcnow,
)
from app.services.wallet import to_paise

random.seed(7)

CROP_PHOTOS = Path(__file__).parent / "seed_assets" / "crops"

# name, phone, location, joined (days ago), email, password. Demo only: change or delete these on a real site.
DEMO_ACCOUNTS = [
    ("Ramesh Gowda", "9000000001", "Mandya, Mandya, Karnataka", 40, "ramesh.kndemo@gmail.com", "Ramesh@123"),
    ("Lakshmi Devi", "9000000002", "Pimpalgaon, Nashik, Maharashtra", 38, "lakshmi.kndemo@gmail.com", "Lakshmi@123"),
    ("Suresh Patil", "9000000003", "Gokak, Belagavi, Karnataka", 35, "suresh.kndemo@gmail.com", "Suresh@123"),
    ("Anil Sharma", "9000000004", "Yeshwanthpur, Bengaluru, Karnataka", 30, "anil.kndemo@gmail.com", "Anil@1234"),
    ("Ravi Kumar", "9000000005", "Mysuru, Mysuru, Karnataka", 28, "ravikumar.kndemo@gmail.com", "RaviK@123"),
    ("Ravi Shankar", "9000000006", "Hubballi, Dharwad, Karnataka", 20, "ravishankar.kndemo@gmail.com", "RaviS@123"),
    ("Priya Nair", "9000000007", "Ernakulam, Kochi, Kerala", 18, "priya.kndemo@gmail.com", "Priya@123"),
    ("Mohan Das", "9000000008", "Tumakuru, Tumakuru, Karnataka", 15, "mohan.kndemo@gmail.com", "Mohan@123"),
    ("Kavya Reddy", "9000000009", "Mulbagal, Kolar, Karnataka", 25, "kavya.kndemo@gmail.com", "Kavya@123"),
    ("Imran Khan", "9000000010", "Bowenpally, Hyderabad, Telangana", 22, "imran.kndemo@gmail.com", "Imran@123"),
]


def admin_login() -> tuple[str, str]:
    """The admin account. Set ADMIN_EMAIL / ADMIN_PASSWORD in .env before seeding a site others can reach."""
    # An empty value in .env means "not set" (use the demo default), never an empty password.
    email = (os.getenv("ADMIN_EMAIL") or "admin.kndemo@gmail.com").strip().lower()
    return email, os.getenv("ADMIN_PASSWORD") or "Admin@2026"
PRODUCT_DIR = Path(__file__).parent / "seed_assets" / "products"
def main():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    for sub in ("seed", "products"):
        shutil.rmtree(config.UPLOAD_DIR / sub, ignore_errors=True)

    db = SessionLocal()
    now = utcnow()

    used = Counter()

    def img_for_crop(crop):
        """Rotate through the real photos available for this crop so cards don't all look the same."""
        photos = sorted(CROP_PHOTOS.glob(f"{crop.lower()}-*.jpg"))
        if not photos:
            raise SystemExit(f"No photo for {crop} in {CROP_PHOTOS}")
        src = photos[used[crop] % len(photos)]
        used[crop] += 1
        dest = config.UPLOAD_DIR / "seed" / src.name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dest)
        return f"/uploads/seed/{src.name}"

    # ---------- Accounts (all fake). Emails are demo-only; nothing is ever sent to them. ----------
    users = []
    for name, phone, loc, days_ago, email, password in DEMO_ACCOUNTS:
        u = User(name=name, phone=phone, location=loc, email=email, password_hash=hash_password(password),
                 created_at=now - timedelta(days=days_ago))
        db.add(u)
        users.append(u)
    admin_email, admin_password = admin_login()
    db.add(User(name="KrishiNexa Admin", phone="9000000099", location="Bengaluru, Karnataka", email=admin_email,
                password_hash=hash_password(admin_password), is_admin=True, created_at=now - timedelta(days=60)))
    db.flush()
    ramesh, lakshmi, suresh, anil, ravi1, ravi2, priya, mohan, kavya, imran = users

    def listing(farmer, crop, qty, base, closes_in_h, grade=None, status="active", custom=False, created_h_ago=30,
                cancel_reason=None, parent=None):
        closes = now + timedelta(hours=closes_in_h)
        created = min(now, closes) - timedelta(hours=created_h_ago)
        l = Listing(farmer_id=farmer.id, crop_name=crop, is_custom_crop=custom, quantity_kg=qty, base_price=base,
                    photo_url=parent.photo_url if parent else img_for_crop(crop), location=farmer.location,
                    quality_grade=grade, closes_at=closes, status=status, created_at=created,
                    cancel_reason=cancel_reason, parent_id=parent.id if parent else None)
        db.add(l)
        db.flush()
        return l

    def bids(l, seq):
        """seq: (user, ₹ per kg, kg[, "withdrawn"]). Timestamps are spread between creation and min(now, close).
        A bidder's later offers always have a higher total, as the site requires."""
        end = min(now, l.closes_at) - timedelta(minutes=5)
        span = (end - l.created_at).total_seconds()
        for i, (u, amt, qty, *flag) in enumerate(seq, start=1):
            t = l.created_at + timedelta(seconds=span * i / (len(seq) + 1))
            db.add(Bid(listing_id=l.id, bidder_id=u.id, amount=amt, quantity_kg=qty, withdrawn=bool(flag), created_at=t))

    def note(user, msg, type_, lst, hours_ago, read=False):
        db.add(Notification(user_id=user.id, message=msg, type=type_, listing_id=lst.id, is_read=read,
                            created_at=now - timedelta(hours=hours_ago)))

    def choose(l, rows):
        """rows: (user, rank, status, ₹ per kg, kg[, hours ago completed]). Returns the primary selection."""
        out = []
        for u, rank, status, price, qty, *done in rows:
            sel = Selection(listing_id=l.id, bidder_id=u.id, rank=rank, status=status, price_per_kg=price,
                            quantity_kg=qty, completed_at=now - timedelta(hours=done[0]) if done else None,
                            created_at=l.closes_at + timedelta(hours=1))
            db.add(sel)
            out.append(sel)
        db.flush()
        return out[0]

    def wallet_move(user, rupees, kind, text, hours_ago, pay=None):
        """Mock wallet movement. Call in time order for each user so balance_after is right."""
        user.wallet_paise = (user.wallet_paise or 0) + to_paise(rupees)
        db.add(WalletTxn(user_id=user.id, kind=kind, amount_paise=to_paise(rupees), balance_after_paise=user.wallet_paise,
                         note=text, payment_id=pay.id if pay else None, created_at=now - timedelta(hours=hours_ago)))

    def escrow(l, sel, status, events, paid_h=None, settled_h=None, refund=0.0):
        """Escrow record for a deal. events: (status, note, hours ago)."""
        amount = to_paise(sel.price_per_kg * sel.quantity_kg)
        released = 0 if status in ("AWAITING_PAYMENT", "PAYMENT_HELD", "DISPUTED") else amount - to_paise(refund)
        paid = now - timedelta(hours=paid_h) if paid_h is not None else None
        p = Payment(listing_id=l.id, selection_id=sel.id, buyer_id=sel.bidder_id, farmer_id=l.farmer_id,
                    amount_paise=amount, status=status, paid_at=paid,
                    release_at=paid + timedelta(hours=config.ESCROW_RELEASE_HOURS) if paid else None,
                    released_paise=released, refunded_paise=to_paise(refund),
                    settled_at=now - timedelta(hours=settled_h) if settled_h is not None else None,
                    created_at=l.closes_at + timedelta(hours=1))
        db.add(p)
        db.flush()
        for st, text, h in events:
            db.add(PaymentEvent(payment_id=p.id, status=st, note=text, created_at=now - timedelta(hours=h)))
        return p

    # ---------- Active auctions (only crops we have real photos for) ----------
    l = listing(lakshmi, "Tomato", 1200, 18, 30, "High Quality")
    bids(l, [(anil, 18, 1200), (ravi1, 19, 500), (priya, 21, 300), (imran, 20, 1000), (anil, 19.5, 1200), (ravi2, 24, 400)])
    note(imran, "You are no longer the top bidder on Tomato by Lakshmi Devi. New top offer: ₹19.5 per kg for 1200 kg "
         "(₹23,400.00). Bid again before it closes.", "outbid", l, 3)
    l = listing(suresh, "Tomato", 800, 16, 72, "Average Quality")
    bids(l, [(ravi1, 16, 800), (priya, 16.5, 300, "withdrawn"), (ramesh, 17, 500)])
    listing(ramesh, "Tomato", 500, 20, 120, "High Quality", created_h_ago=3)
    l = listing(lakshmi, "Onion", 2000, 22, 48, "High Quality")
    bids(l, [(anil, 22, 2000), (priya, 25, 1000), (ravi1, 26, 1500), (imran, 23, 2000)])
    note(anil, "You are no longer the top bidder on Onion by Lakshmi Devi. New top offer: ₹23 per kg for 2000 kg "
         "(₹46,000.00). Bid again before it closes.", "outbid", l, 4)
    l = listing(suresh, "Onion", 1500, 20, 6)
    bids(l, [(ravi2, 20, 1500, "withdrawn"), (priya, 21, 600)])
    l = listing(ramesh, "Onion", 1000, 21, 29, "High Quality")
    bids(l, [(anil, 21, 1000), (ravi1, 23, 700), (priya, 24, 500), (suresh, 22, 400)])
    l = listing(ramesh, "Potato", 3000, 14, 96, "Average Quality")
    bids(l, [(anil, 14, 3000), (priya, 15, 1000), (anil, 16.5, 3000)])
    listing(suresh, "Potato", 1000, 15, 50, created_h_ago=10)
    l = listing(lakshmi, "Potato", 2200, 13, 140)
    bids(l, [(ramesh, 13, 800), (mohan, 13.5, 500, "withdrawn")])
    l = listing(suresh, "Banana", 1500, 24, 20)
    bids(l, [(ravi2, 24, 1500, "withdrawn"), (anil, 25, 1000)])
    l = listing(lakshmi, "Banana", 900, 26, 100, "High Quality")
    bids(l, [(ravi1, 26, 900), (ravi2, 27, 500)])
    listing(ramesh, "Banana", 2500, 19, 52, created_h_ago=8)
    l = listing(suresh, "Tomato", 4000, 15, 70)
    bids(l, [(priya, 15, 2000), (mohan, 16, 1000)])
    l = listing(kavya, "Tomato", 1500, 17, 40, "High Quality")
    bids(l, [(imran, 17, 1500), (anil, 18, 1000), (ravi2, 19, 800, "withdrawn")])
    l = listing(kavya, "Onion", 600, 23, 80)
    bids(l, [(imran, 23, 600), (lakshmi, 24, 300)])
    l = listing(mohan, "Potato", 900, 15, 60)
    bids(l, [(anil, 15, 900), (kavya, 15.5, 400)])

    # Traders sell a little too, so every account has both selling and bidding history.
    l = listing(anil, "Potato", 500, 16, 90, "Average Quality")
    bids(l, [(ravi1, 16, 500)])
    l = listing(ravi1, "Banana", 800, 22, 36)
    bids(l, [(imran, 23, 800), (suresh, 22.5, 400)])
    listing(ravi2, "Tomato", 300, 18, 44, created_h_ago=6)
    l = listing(priya, "Banana", 1000, 25, 64, "High Quality")
    bids(l, [(anil, 26, 600)])
    l = listing(imran, "Onion", 1200, 22, 26)
    bids(l, [(priya, 23, 1000), (kavya, 22, 500)])

    # ---------- Cancelled by the farmer (these count towards the farmer's spam rate) ----------
    listing(ravi2, "Onion", 700, 21, -10, status="cancelled", cancel_reason="farmer", created_h_ago=30)
    l = listing(mohan, "Tomato", 700, 19, -20, status="cancelled", cancel_reason="farmer", created_h_ago=50)
    bids(l, [(priya, 19, 700), (imran, 20, 500)])
    note(priya, "Mohan Das cancelled the listing for Tomato.", "cancelled", l, 22, read=True)
    note(imran, "Mohan Das cancelled the listing for Tomato.", "cancelled", l, 22)
    listing(mohan, "Onion", 400, 22, -40, status="cancelled", cancel_reason="farmer", created_h_ago=45)
    l = listing(ramesh, "Banana", 1200, 20, -80, status="cancelled", cancel_reason="farmer", created_h_ago=120)
    bids(l, [(ravi1, 20, 1200)])

    # ---------- Closed: Ramesh must choose a buyer ----------
    l = listing(ramesh, "Tomato", 900, 18, -2, "High Quality", status="closed", created_h_ago=72)
    bids(l, [(anil, 20, 900), (ravi1, 22, 600), (priya, 23, 900), (ravi2, 24, 500)])
    note(ramesh, "Bidding closed for your Tomato (900 kg). 4 bidders took part. Choose your buyer.", "listing_closed", l, 2)

    # Closed over 48 h ago, still no choice -> reminder banner
    l = listing(ramesh, "Potato", 700, 15, -72, status="closed", created_h_ago=96)
    bids(l, [(anil, 15, 700), (priya, 16, 500)])
    note(ramesh, "Bidding closed for your Potato (700 kg). 2 bidders took part. Choose your buyer.", "listing_closed", l, 72, read=True)

    # Closed with zero bids -> Relist / Close
    l = listing(ramesh, "Onion", 1000, 20, -24, status="closed", created_h_ago=96)
    note(ramesh, "Bidding closed for your Onion with no bids. You can relist it.", "listing_closed", l, 24)

    # ---------- Deal in progress (primary + 2 backups) ----------
    onion_deal = l = listing(lakshmi, "Onion", 1800, 21, -30, "Average Quality", status="deal_pending", created_h_ago=100)
    bids(l, [(ravi1, 21, 1800), (priya, 23, 1000), (anil, 24, 1800), (ravi1, 23.5, 1800)])
    onion_sel = choose(l, [(anil, "primary", "selected", 24, 1800), (ravi1, "backup1", "waiting", 23.5, 1800),
                           (priya, "backup2", "waiting", 23, 1000)])
    note(anil, "You have been selected for Onion by Lakshmi Devi: 1800 kg for ₹43,200.00. Pay from your wallet on the "
         "listing page; the money is held safely until you confirm delivery.", "selected", l, 26)
    note(lakshmi, "Anil Sharma paid ₹43,200 for your Onion. The money is held in escrow: please deliver the produce. "
         "You receive it when the buyer confirms delivery, or automatically if they raise no problem.", "payment_held", l, 20)
    note(priya, "You are next in line for Onion by Lakshmi Devi if the original deal is declined.", "backup", l, 26)
    note(ravi1, "You are next in line for Onion by Lakshmi Devi if the original deal is declined.", "backup", l, 26)

    # ---------- Sold (full quantity) ----------
    sold_banana = l = listing(suresh, "Banana", 3000, 25, -120, status="sold", created_h_ago=150)
    bids(l, [(ravi1, 25, 3000), (anil, 26, 2000), (ravi1, 27.5, 3000)])
    banana_sel = choose(l, [(ravi1, "primary", "completed", 27.5, 3000, 100)])
    note(ravi1, "Deal completed: 3000 kg of Banana from Suresh Patil. You can download the invoice from My Bids.",
         "completed", l, 100, read=True)
    # Suresh earned a 10% AgriMart coupon for this sale
    db.add(Coupon(user_id=suresh.id, code="KN10-DEMO7Q", percent=config.REWARD_PERCENT, listing_id=l.id,
                  created_at=now - timedelta(hours=100)))
    note(suresh, f"You earned a {config.REWARD_PERCENT}% AgriMart coupon (KN10-DEMO7Q) for selling your Banana. "
         "Open Rewards to see it.", "reward", l, 100)

    # ---------- Sold in part: 1000 of 1600 kg; the other 600 kg went back up for bidding ----------
    kavya_banana = l = listing(kavya, "Banana", 1600, 24, -60, "High Quality", status="sold", created_h_ago=110)
    bids(l, [(anil, 25, 800), (imran, 26, 1000)])
    kavya_sel = choose(l, [(imran, "primary", "completed", 26, 1000, 40)])
    db.add(Coupon(user_id=kavya.id, code="KN10-DEMO8K", percent=config.REWARD_PERCENT, listing_id=l.id,
                  created_at=now - timedelta(hours=40)))
    note(imran, "Deal completed: 1000 kg of Banana from Kavya Reddy. You can download the invoice from My Bids.",
         "completed", l, 40)
    rest = listing(kavya, "Banana", 600, 24, 30, "High Quality", created_h_ago=40, parent=l)
    bids(rest, [(ravi1, 25, 300)])
    note(kavya, "The other 600 kg of your Banana is open for bidding again.", "remainder", rest, 40)
    note(anil, "600 kg of Banana by Kavya Reddy is open for bidding again.", "remainder", rest, 40)

    # ---------- More escrow examples ----------
    # Waiting for payment: Imran was chosen for Suresh's potatoes 10 hours ago and has not paid yet.
    potato_deal = l = listing(suresh, "Potato", 600, 15, -12, "Average Quality", status="deal_pending", created_h_ago=60)
    bids(l, [(anil, 16.5, 600), (imran, 17, 600)])
    potato_sel = choose(l, [(imran, "primary", "selected", 17, 600), (anil, "backup1", "waiting", 16.5, 600)])
    note(imran, "You have been selected for Potato by Suresh Patil: 600 kg for ₹10,200.00. Pay from your wallet on the "
         "listing page; the money is held safely until you confirm delivery.", "selected", l, 10)

    # Disputed (the demo story): 100 kg onions for ₹5,000; the buyer says 10 kg were damaged. An admin decides.
    disputed = l = listing(ramesh, "Onion", 100, 40, -80, "High Quality", status="deal_pending", created_h_ago=40)
    bids(l, [(priya, 50, 100)])
    disputed_sel = choose(l, [(priya, "primary", "selected", 50, 100)])
    note(ramesh, "Priya Nair raised a problem about your Onion (damaged). The payment is on hold until an admin decides. "
         "Add your side on the listing page.", "disputed", l, 20)
    note(ramesh, "Priya Nair paid ₹5,000 for your Onion. The money is held in escrow: please deliver the produce.",
         "payment_held", l, 60, read=True)

    # Decided dispute (history): 400 kg potatoes, 20 kg short -> ₹280 back to the buyer, ₹5,320 to the farmer.
    settled = l = listing(lakshmi, "Potato", 400, 13, -150, status="sold", created_h_ago=50)
    bids(l, [(ravi2, 14, 400)])
    settled_sel = choose(l, [(ravi2, "primary", "completed", 14, 400, 30)])
    db.add(Coupon(user_id=lakshmi.id, code="KN10-DEMO9L", percent=config.REWARD_PERCENT, listing_id=l.id,
                  created_at=now - timedelta(hours=30)))
    note(lakshmi, "Dispute decided for Potato: Admin refunded ₹280 to the buyer and released ₹5,320 to the farmer.",
         "dispute_resolved", l, 30)
    note(ravi2, "Dispute decided for Potato: Admin refunded ₹280 to the buyer and released ₹5,320 to the farmer.",
         "dispute_resolved", l, 30)

    # ---------- Escrow records + mock wallets (each user's movements in time order) ----------
    for u, start in ((ramesh, 5000), (lakshmi, 8000), (suresh, 3000), (anil, 250000), (ravi1, 150000), (ravi2, 20000),
                     (priya, 60000), (mohan, 2000), (kavya, 10000), (imran, 120000)):
        wallet_move(u, start, "deposit", "Added money", 300)

    agreed = "Deal agreed: {q} kg at ₹{p:g} per kg."
    pay_banana = escrow(sold_banana, banana_sel, "COMPLETED", [
        ("AWAITING_PAYMENT", agreed.format(q=3000, p=27.5), 118),
        ("PAYMENT_HELD", "₹82,500 paid by Ravi Kumar and held in escrow.", 110),
        ("DELIVERED", "Ravi Kumar confirmed the produce was delivered as agreed.", 100),
        ("COMPLETED", "₹82,500 released to Suresh Patil.", 100)], paid_h=110, settled_h=100)
    wallet_move(ravi1, -82500, "escrow_pay", "Paid into escrow: Banana from Suresh Patil", 110, pay_banana)
    wallet_move(suresh, 82500, "escrow_release", "Released from escrow: Banana sold to Ravi Kumar", 100, pay_banana)
    wallet_move(suresh, -50000, "withdraw", "Withdrawn to bank (simulated)", 90)

    pay_kavya = escrow(kavya_banana, kavya_sel, "COMPLETED", [
        ("AWAITING_PAYMENT", agreed.format(q=1000, p=26), 58),
        ("PAYMENT_HELD", "₹26,000 paid by Imran Khan and held in escrow.", 55),
        ("DELIVERED", "Imran Khan confirmed the produce was delivered as agreed.", 40),
        ("COMPLETED", "₹26,000 released to Kavya Reddy.", 40)], paid_h=55, settled_h=40)
    wallet_move(imran, -26000, "escrow_pay", "Paid into escrow: Banana from Kavya Reddy", 55, pay_kavya)
    wallet_move(kavya, 26000, "escrow_release", "Released from escrow: Banana sold to Imran Khan", 40, pay_kavya)

    pay_settled = escrow(settled, settled_sel, "PARTIALLY_SETTLED", [
        ("AWAITING_PAYMENT", agreed.format(q=400, p=14), 148),
        ("PAYMENT_HELD", "₹5,600 paid by Ravi Shankar and held in escrow.", 140),
        ("DISPUTED", "Ravi Shankar raised a problem: wrong quantity. The money is frozen.", 100),
        ("DISPUTED", "Lakshmi Devi sent their side of the story.", 80),
        ("PARTIALLY_SETTLED", "Admin refunded ₹280 to the buyer and released ₹5,320 to the farmer. "
         "Note: 20 kg short on the weighbridge slip.", 30)], paid_h=140, settled_h=30, refund=280)
    db.add(Dispute(payment_id=pay_settled.id, reason="wrong_quantity",
                   description="The weighbridge slip shows 380 kg, not the 400 kg I paid for.",
                   farmer_response="I weighed 400 kg at my farm; some bags may have lost weight on the road.",
                   farmer_responded_at=now - timedelta(hours=80), status="resolved", outcome="partial",
                   admin_note="20 kg short on the weighbridge slip.", resolved_at=now - timedelta(hours=30),
                   created_at=now - timedelta(hours=100)))
    wallet_move(ravi2, -5600, "escrow_pay", "Paid into escrow: Potato from Lakshmi Devi", 140, pay_settled)
    wallet_move(ravi2, 280, "escrow_refund", "Refund from escrow: Potato from Lakshmi Devi", 30, pay_settled)
    wallet_move(lakshmi, 5320, "escrow_release", "Released from escrow: Potato sold to Ravi Shankar", 30, pay_settled)

    pay_dispute = escrow(disputed, disputed_sel, "DISPUTED", [
        ("AWAITING_PAYMENT", agreed.format(q=100, p=50), 78),
        ("PAYMENT_HELD", "₹5,000 paid by Priya Nair and held in escrow.", 60),
        ("DISPUTED", "Priya Nair raised a problem: damaged. The money is frozen.", 20),
        ("DISPUTED", "Ramesh Gowda sent their side of the story.", 12)], paid_h=60)
    db.add(Dispute(payment_id=pay_dispute.id, reason="damaged",
                   description="About 10 kg of the 100 kg onions were rotten and smelled bad when we opened the bags.",
                   farmer_response="Only 2 or 3 kg had soft skins from the rain. The rest was fresh when I loaded it.",
                   farmer_responded_at=now - timedelta(hours=12), created_at=now - timedelta(hours=20)))
    wallet_move(priya, -5000, "escrow_pay", "Paid into escrow: Onion from Ramesh Gowda", 60, pay_dispute)

    pay_onion = escrow(onion_deal, onion_sel, "PAYMENT_HELD", [
        ("AWAITING_PAYMENT", agreed.format(q=1800, p=24), 26),
        ("PAYMENT_HELD", "₹43,200 paid by Anil Sharma and held in escrow.", 20)], paid_h=20)
    wallet_move(anil, -43200, "escrow_pay", "Paid into escrow: Onion from Lakshmi Devi", 20, pay_onion)

    escrow(potato_deal, potato_sel, "AWAITING_PAYMENT", [("AWAITING_PAYMENT", agreed.format(q=600, p=17), 10)])

    # ---------- Deal chats ----------
    def chat(listing, buyer, lines):
        for i, (who, text) in enumerate(lines):
            db.add(Message(listing_id=listing.id, buyer_id=buyer.id, sender_id=who.id, body=text, is_read=i < len(lines) - 1,
                           created_at=now - timedelta(hours=len(lines) - i)))

    chat(onion_deal, anil, [
        (lakshmi, "Namaste Anil ji, the 1800 kg onion is packed in 50 kg bags. When can you pick it up?"),
        (anil, "Thursday morning works for me. Is the price ₹24 per kg final?"),
        (lakshmi, "Yes, ₹24 per kg. Please bring your own truck, the road is fine for a 10-tonne lorry."),
    ])
    chat(sold_banana, ravi1, [
        (suresh, "Banana is ready for loading. Come after 10 am."),
        (ravi1, "Reached and loaded. Thank you, good quality!"),
    ])
    chat(kavya_banana, imran, [
        (imran, "I can take 1000 kg this week. The rest you can sell to someone else."),
        (kavya, "Okay, 1000 kg at ₹26 per kg. I will keep it ready on Monday."),
    ])

    # ---------- AgriMart products (sample items with real photos) ----------
    dest_dir = config.UPLOAD_DIR / "seed" / "products"
    dest_dir.mkdir(parents=True, exist_ok=True)
    products = {}
    for i, item in enumerate(json.loads((PRODUCT_DIR / "products.json").read_text())):
        shutil.copyfile(PRODUCT_DIR / f"{item['slug']}.jpg", dest_dir / f"{item['slug']}.jpg")
        prod = Product(name=item["name"], category=item["category"], brand=item["brand"], price=item["price"],
                       stock=item["stock"], photo_url=f"/uploads/seed/products/{item['slug']}.jpg",
                       created_at=now - timedelta(days=10, minutes=i))
        db.add(prod)
        products[item["slug"]] = prod
    db.flush()

    def order(user, slug, qty, status, hours_ago, address):
        prod = products[slug]
        sub = round(prod.price * qty, 2)
        db.add(Order(user_id=user.id, product_id=prod.id, quantity=qty, unit_price=prod.price, subtotal=sub, discount=0,
                     total=sub, address=address, status=status, created_at=now - timedelta(hours=hours_ago)))

    order(ravi1, "pruning-secateurs", 2, "delivered", 60, ravi1.location)
    order(anil, "bharat-urea", 4, "placed", 5, anil.location)
    order(priya, "seminis-abhilash-tomato", 1, "placed", 2, priya.location)
    order(kavya, "pruning-secateurs", 1, "placed", 20, kavya.location)

    db.commit()
    db.close()
    print("Seeded demo data. Demo accounts (email / password):")
    for name, _, _, _, email, password in DEMO_ACCOUNTS:
        print(f"  {name:<14} {email:<28} {password}")
    print(f"  {'Admin':<14} {admin_email:<28} {'(from ADMIN_PASSWORD)' if os.getenv('ADMIN_PASSWORD') else admin_password}")


if __name__ == "__main__":
    main()
