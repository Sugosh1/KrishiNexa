"""Reset the database and load clearly-fake demo data.

    python seed.py

Creates demo users (some sell, some bid, some both), active and closed listings with bids,
a deal in progress with backups and a sold listing, 43 AgriMart products, a reward coupon,
a few orders and two deal chats.
Crop photos are real photos of crop stacks from seed_assets/crops (Fruits-360, CC BY-SA 4.0, see CREDITS.md).
Product photos are real photos from public GitHub repositories, demo only (see seed_assets/products/CREDITS.md).
"""
import json
import random
import shutil
from collections import Counter
from datetime import timedelta
from pathlib import Path

from app import config
from app.database import Base, SessionLocal, engine
from app import models  # noqa: F401
from app.models import Bid, Coupon, Listing, Message, Notification, Order, Product, Selection, User, utcnow

random.seed(7)

CROP_PHOTOS = Path(__file__).parent / "seed_assets" / "crops"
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

    # ---------- Users (all fake; names are unique usernames) ----------
    people = [
        ("Ramesh Gowda", "9000000001", "Mandya, Mandya, Karnataka", 40),
        ("Lakshmi Devi", "9000000002", "Pimpalgaon, Nashik, Maharashtra", 38),
        ("Suresh Patil", "9000000003", "Gokak, Belagavi, Karnataka", 35),
        ("Anil Sharma", "9000000004", "Yeshwanthpur, Bengaluru, Karnataka", 30),
        ("Ravi Kumar", "9000000005", "Mysuru, Mysuru, Karnataka", 28),
        ("Ravi Shankar", "9000000006", "Hubballi, Dharwad, Karnataka", 20),
        ("Priya Nair", "9000000007", "Ernakulam, Kochi, Kerala", 18),
        ("Mohan Das", "9000000008", "Tumakuru, Tumakuru, Karnataka", 5),
    ]
    users = []
    for name, phone, loc, days_ago in people:
        u = User(name=name, phone=phone, location=loc, created_at=now - timedelta(days=days_ago))
        db.add(u)
        users.append(u)
    db.flush()
    ramesh, lakshmi, suresh, anil, ravi1, ravi2, priya, mohan = users

    def listing(farmer, crop, qty, base, closes_in_h, grade=None, status="active", custom=False, created_h_ago=30):
        closes = now + timedelta(hours=closes_in_h)
        created = min(now, closes) - timedelta(hours=created_h_ago)
        l = Listing(farmer_id=farmer.id, crop_name=crop, is_custom_crop=custom, quantity_kg=qty, base_price=base,
                    photo_url=img_for_crop(crop), location=farmer.location, quality_grade=grade,
                    closes_at=closes, status=status, created_at=created)
        db.add(l)
        db.flush()
        return l

    def bids(l, seq):
        """seq: list of (user, amount). Spread timestamps between creation and min(now, close)."""
        end = min(now, l.closes_at) - timedelta(minutes=5)
        span = (end - l.created_at).total_seconds()
        for i, (u, amt) in enumerate(seq, start=1):
            t = l.created_at + timedelta(seconds=span * i / (len(seq) + 1))
            db.add(Bid(listing_id=l.id, bidder_id=u.id, amount=amt, created_at=t))

    # ---------- Active auctions (only crops we have real photos for) ----------
    l = listing(lakshmi, "Tomato", 1200, 18, 30, "High Quality")
    bids(l, [(anil, 18), (ravi1, 19), (priya, 21), (anil, 23), (ravi2, 24)])
    l = listing(suresh, "Tomato", 800, 16, 72, "Average Quality")
    bids(l, [(ravi1, 16), (ramesh, 17)])
    listing(ramesh, "Tomato", 500, 20, 120, "High Quality", created_h_ago=3)
    l = listing(lakshmi, "Onion", 2000, 22, 48, "High Quality")
    bids(l, [(anil, 22), (priya, 25), (ravi1, 26)])
    l = listing(suresh, "Onion", 1500, 20, 6)
    bids(l, [(ravi2, 20)])
    l = listing(ramesh, "Onion", 1000, 21, 29, "High Quality")
    bids(l, [(anil, 21), (ravi1, 23), (priya, 24)])
    l = listing(ramesh, "Potato", 3000, 14, 96, "Average Quality")
    bids(l, [(anil, 14), (priya, 15), (anil, 16.5)])
    listing(suresh, "Potato", 1000, 15, 50, created_h_ago=10)
    l = listing(lakshmi, "Potato", 2200, 13, 140)
    bids(l, [(ramesh, 13)])
    l = listing(suresh, "Banana", 1500, 24, 20)
    bids(l, [(ravi2, 24), (anil, 25)])
    l = listing(lakshmi, "Banana", 900, 26, 100, "High Quality")
    bids(l, [(ravi1, 26), (ravi2, 27)])
    listing(ramesh, "Banana", 2500, 19, 52, created_h_ago=8)
    l = listing(suresh, "Tomato", 4000, 15, 70)
    bids(l, [(priya, 15)])

    def note(user, msg, type_, lst, hours_ago, read=False):
        db.add(Notification(user_id=user.id, message=msg, type=type_, listing_id=lst.id, is_read=read,
                            created_at=now - timedelta(hours=hours_ago)))

    # ---------- Closed: Ramesh must choose a buyer ----------
    l = listing(ramesh, "Tomato", 900, 18, -2, "High Quality", status="closed", created_h_ago=72)
    bids(l, [(anil, 20), (ravi1, 22), (priya, 23), (ravi2, 24)])
    note(ramesh, f"Bidding closed for your Tomato (900 kg). 4 bidders took part. Choose your buyer.", "listing_closed", l, 2)

    # Closed over 48 h ago, still no choice -> reminder banner
    l = listing(ramesh, "Potato", 700, 15, -72, status="closed", created_h_ago=96)
    bids(l, [(anil, 15), (priya, 16)])
    note(ramesh, "Bidding closed for your Potato (700 kg). 2 bidders took part. Choose your buyer.", "listing_closed", l, 72, read=True)

    # Closed with zero bids -> Relist / Close
    l = listing(ramesh, "Onion", 1000, 20, -24, status="closed", created_h_ago=96)
    note(ramesh, "Bidding closed for your Onion with no bids. You can relist it.", "listing_closed", l, 24)

    # ---------- Deal in progress (primary + 2 backups) ----------
    l = listing(lakshmi, "Onion", 1800, 21, -30, "Average Quality", status="deal_pending", created_h_ago=100)
    bids(l, [(ravi1, 21), (priya, 23), (anil, 24), (ravi1, 23.5)])
    db.add_all([
        Selection(listing_id=l.id, bidder_id=anil.id, rank="primary", status="selected"),
        Selection(listing_id=l.id, bidder_id=priya.id, rank="backup1", status="waiting"),
        Selection(listing_id=l.id, bidder_id=ravi1.id, rank="backup2", status="waiting"),
    ])
    note(anil, "You have been selected for Onion by Lakshmi Devi. The farmer will contact you.", "selected", l, 26)
    note(priya, "You are next in line for Onion by Lakshmi Devi if the original deal is declined.", "backup", l, 26)
    note(ravi1, "You are next in line for Onion by Lakshmi Devi if the original deal is declined.", "backup", l, 26)

    # ---------- Sold ----------
    l = listing(suresh, "Banana", 3000, 25, -120, status="sold", created_h_ago=150)
    bids(l, [(ravi1, 25), (anil, 26), (ravi1, 27.5)])
    db.add(Selection(listing_id=l.id, bidder_id=ravi1.id, rank="primary", status="completed"))
    note(ravi1, "Deal completed for Banana by Suresh Patil. Thank you!", "completed", l, 100, read=True)
    # Suresh earned a 10% AgriMart coupon for this sale
    db.add(Coupon(user_id=suresh.id, code="KN10-DEMO7Q", percent=config.REWARD_PERCENT, listing_id=l.id,
                  created_at=now - timedelta(hours=100)))
    note(suresh, f"You earned a {config.REWARD_PERCENT}% AgriMart coupon (KN10-DEMO7Q) for selling your Banana. "
         "Open Rewards to see it.", "reward", l, 100)
    sold_banana = l

    # ---------- Deal chats ----------
    def chat(listing, buyer, lines):
        for i, (who, text) in enumerate(lines):
            db.add(Message(listing_id=listing.id, buyer_id=buyer.id, sender_id=who.id, body=text, is_read=i < len(lines) - 1,
                           created_at=now - timedelta(hours=len(lines) - i)))

    onion_deal = db.query(Listing).filter(Listing.status == "deal_pending").one()
    chat(onion_deal, anil, [
        (lakshmi, "Namaste Anil ji, the 1800 kg onion is packed in 50 kg bags. When can you pick it up?"),
        (anil, "Thursday morning works for me. Is the price ₹24 per kg final?"),
        (lakshmi, "Yes, ₹24 per kg. Please bring your own truck, the road is fine for a 10-tonne lorry."),
    ])
    chat(sold_banana, ravi1, [
        (suresh, "Banana is ready for loading. Come after 10 am."),
        (ravi1, "Reached and loaded. Thank you, good quality!"),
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

    db.commit()
    db.close()
    print("Seeded demo data. Demo users:")
    for name, phone, *_ in people:
        print(f"  {name:<14} {phone}")


if __name__ == "__main__":
    main()
