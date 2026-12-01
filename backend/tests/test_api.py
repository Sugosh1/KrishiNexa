"""API tests for the main rules.  Run:  pytest -q"""
import io
import os
import tempfile
from datetime import datetime, timedelta, timezone

_tmp = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["UPLOAD_DIR"] = f"{_tmp}/uploads"
os.environ["DATA_GOV_API_KEY"] = ""  # tests never call the real government API

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from PIL import Image  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Listing  # noqa: E402
from app.routers.chats import chat_limiter  # noqa: E402
from app.routers.listings import bid_limiter  # noqa: E402
from app.routers.shop import order_limiter  # noqa: E402
from app.routers.users import login_limiter  # noqa: E402
from app.routers.voice import token_limiter  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(autouse=True)
def _no_rate_limit():
    for limiter in (bid_limiter, chat_limiter, order_limiter, token_limiter, login_limiter):
        limiter.reset()


def email_for(name):
    return "".join(ch for ch in name.lower().replace(" ", ".") if ch.isalnum() or ch == ".") + "@gmail.com"


def new_user(c, name, phone="9000011111", location="Mandya, Karnataka"):
    """Sign up. Returns the query params that act as this user (?session=<token>; the site normally sends
    the token as an Authorization header, which the tests also check)."""
    r = c.post("/api/auth/signup", json={"name": name, "phone": phone, "location": location,
                                         "email": email_for(name), "password": "Secret123"})
    assert r.status_code == 201, r.text
    return {"session": r.json()["token"]}


@pytest.fixture(scope="module")
def admin(client):
    from app.auth import hash_password
    from app.models import User
    db = SessionLocal()
    db.add(User(name="Test Admin", phone="9999999999", location="Bengaluru", email="test.admin@gmail.com",
                password_hash=hash_password("Admin1234"), is_admin=True))
    db.commit()
    db.close()
    r = client.post("/api/auth/login", json={"email": "test.admin@gmail.com", "password": "Admin1234"})
    return {"session": r.json()["token"]}


def bid(c, lid, who, amount, qty=100):
    return c.post(f"/api/listings/{lid}/bids", json={"amount": amount, "quantity_kg": qty}, params=who)


def png_bytes():
    buf = io.BytesIO()
    Image.new("RGB", (20, 20), "red").save(buf, "PNG")
    return buf.getvalue()


def create_listing(c, as_user, **over):
    closes = (datetime.now(timezone.utc) + timedelta(days=2)).isoformat()
    form = {"crop_name": "Tomato", "quantity_kg": "100", "base_price": "10", "location": "Mandya",
            "closes_at": closes, "quality_grade": "High Quality", **over}
    return c.post("/api/listings", data=form, files={"photo": ("a.png", png_bytes(), "image/png")}, params=as_user)


def expire(listing_id):
    db = SessionLocal()
    l = db.get(Listing, listing_id)
    l.closes_at = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(minutes=1)
    db.commit()
    db.close()


def signup(c, **over):
    body = {"name": "Signup Person", "phone": "9000044444", "location": "Mandya", "email": "signup.person@gmail.com",
            "password": "Secret123", **over}
    return c.post("/api/auth/signup", json=body)


@pytest.mark.parametrize("phone", ["12345", "12345678901", "98765abcde", "+919876543", "98765 4321", ""])
def test_phone_must_be_exactly_10_digits(client, phone):
    r = signup(client, name=f"Someone {phone}", phone=phone)
    assert r.status_code == 422 and "phone" in r.json()["detail"]["fields"]


@pytest.mark.parametrize("email", ["ravi@yahoo.com", "ravi@gmail.co", "ravi@gmail.com.evil.in", "ravi@googlemail.com",
                                   "@gmail.com", "ra vi@gmail.com", "ravi..k@gmail.com", "ravi@GMAIL.com.in", ""])
def test_only_gmail_addresses(client, email):
    r = signup(client, email=email)
    assert r.status_code == 422 and "email" in r.json()["detail"]["fields"]


@pytest.mark.parametrize("password", ["short1", "lettersonly", "12345678", ""])
def test_password_rules(client, password):
    r = signup(client, password=password)
    assert r.status_code == 422 and "password" in r.json()["detail"]["fields"]


def test_signup_login_logout(client):
    r = signup(client, name="Login Person", email="Login.Person@Gmail.com")
    assert r.status_code == 201
    token, me = r.json()["token"], r.json()["user"]
    assert me["email"] == "login.person@gmail.com" and me["is_admin"] is False and "password" not in r.text
    assert me["spam"]["as_bidder"]["rate"] is None  # nothing done yet
    # header (normal site) and ?session= (behind proxies that drop headers) both work
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"}).json()["name"] == "Login Person"
    assert client.get("/api/auth/me", params={"session": token}).json()["name"] == "Login Person"
    assert client.get("/api/auth/me").status_code == 401
    # same email or same name again is refused
    again = signup(client, name="login person", email="login.person@gmail.com").json()["detail"]["fields"]
    assert "already exists" in again["email"] and "already taken" in again["name"]
    # sign in
    bad = client.post("/api/auth/login", json={"email": "login.person@gmail.com", "password": "Wrong123"})
    assert bad.status_code == 401 and bad.json()["detail"]["message"] == "Wrong email or password."
    assert client.post("/api/auth/login", json={"email": "nobody@gmail.com", "password": "Secret123"}).status_code == 401
    assert client.post("/api/auth/login", json={"email": "x@yahoo.com", "password": "Secret123"}).status_code == 422
    ok = client.post("/api/auth/login", json={"email": " LOGIN.person@gmail.com ", "password": "Secret123"})
    assert ok.status_code == 200 and ok.json()["user"]["name"] == "Login Person"
    t2 = ok.json()["token"]
    assert client.post("/api/auth/logout", headers={"Authorization": f"Bearer {t2}"}).json()["ok"]
    assert client.get("/api/auth/me", params={"session": t2}).status_code == 401  # signed out
    assert client.get("/api/auth/me", params={"session": token}).status_code == 200  # other browser still in
    # the database never holds the password or the token
    from app.models import AuthSession, User
    db = SessionLocal()
    u = db.query(User).filter_by(email="login.person@gmail.com").one()
    assert "Secret123" not in u.password_hash and u.password_hash.startswith("pbkdf2_sha256$")
    assert all(token not in s.token_hash for s in db.query(AuthSession).all())
    db.close()


def test_login_rate_limit(client):
    codes = [client.post("/api/auth/login", json={"email": "guess.me@gmail.com", "password": f"Guess{i}x"}).status_code
             for i in range(12)]
    assert codes[0] == 401 and 429 in codes


def test_bidding_time_from_one_minute_to_seven_days(client):
    me = new_user(client, "Quick Farmer", "9000033333")
    at = lambda **kw: (datetime.now(timezone.utc) + timedelta(**kw)).isoformat()
    assert create_listing(client, me, closes_at=at(minutes=1)).status_code == 201
    assert create_listing(client, me, closes_at=at(seconds=40)).status_code == 201  # picked 1 min, took 20 s to submit
    for bad in [at(seconds=5), at(minutes=-1), at(days=8)]:
        r = create_listing(client, me, closes_at=bad)
        assert r.status_code == 422 and "closes_at" in r.json()["detail"]["fields"]


def test_crop_prices_sample_when_live_unavailable(client):
    from app.services import mandi
    mandi.clear_cache()
    data = client.get("/api/prices").json()
    assert data["source"] == "sample" and data["reason"] and data["districts"]
    assert data["state"] == "Karnataka" and "Maharashtra" in data["states"]
    crop = data["districts"][0]["crops"][0]
    assert {"commodity", "market", "modal_price", "min_price", "max_price"} <= set(crop)


def _rec(state, district, market, commodity, modal, grade="FAQ", day="30/11/2026", variety="Local"):
    return {"state": state, "district": district, "market": market, "commodity": commodity, "variety": variety,
            "grade": grade, "arrival_date": day, "min_price": str(modal - 100), "max_price": str(modal + 100),
            "modal_price": str(modal)}


def test_crop_prices_live_by_state_and_district(client, monkeypatch):
    from app import config
    from app.services import mandi
    records = [mandi._norm(r) for r in [
        _rec("Karnataka", "Kolar", "Kolar", "Tomato", 1400),
        _rec("Karnataka", "Bangalore", "Binny Mill", "Onion", 2200),
        _rec("Karnataka", "Bangalore", "Binny Mill", "Beans", 3000),
        _rec("Maharashtra", "Nashik", "Lasalgaon", "Onion", 2500),
        _rec("Chattisgarh", "Raipur", "Raipur", "Tomato", 1200),
    ]]
    monkeypatch.setattr(config, "DATA_GOV_API_KEY", "test-key")
    monkeypatch.setattr(mandi, "_live_current_all", lambda: records)
    mandi.clear_cache()
    data = client.get("/api/prices").json()
    assert data["source"] == "live" and data["reason"] is None
    assert data["state"] == "Karnataka" and data["states"] == ["Chattisgarh", "Karnataka", "Maharashtra"]  # spelling from the data
    assert [d["district"] for d in data["districts"]] == ["Bangalore", "Kolar"]
    assert [c["commodity"] for c in data["districts"][0]["crops"]] == ["Beans", "Onion"]
    mh = client.get("/api/prices", params={"state": "maharashtra"}).json()
    assert mh["state"] == "Maharashtra" and [c["market"] for d in mh["districts"] for c in d["crops"]] == ["Lasalgaon"]
    assert client.get("/api/prices", params={"state": "Atlantis"}).status_code == 404
    mandi.clear_cache()


def test_crop_search_across_india_sample(client):
    from app.services import mandi
    mandi.clear_cache()
    data = client.get("/api/prices/search", params={"crop": "tomato"}).json()
    assert data["source"] == "sample" and data["crop"] == "Tomato"
    assert data["summary"]["states"] >= 3 and data["summary"]["markets"] >= data["summary"]["states"]
    all_rows = [r for st in data["states"] for d in st["districts"] for r in d["rows"]]
    assert all(r["commodity"] == "Tomato" for r in all_rows)
    assert "best" not in data and "suggested_base_per_kg" not in data
    assert client.get("/api/prices/search", params={"crop": "Not A Crop"}).json()["summary"]["markets"] == 0
    assert client.get("/api/prices/search", params={"crop": "x"}).status_code == 422


def test_crop_history_week(client):
    from app.services import mandi
    s = client.get("/api/prices/search", params={"crop": "Onion"}).json()
    best = max((r for st in s["states"] for d in st["districts"] for r in d["rows"]), key=lambda r: r["modal_price"])
    h = client.get("/api/prices/history", params={"crop": "Onion", "state": best["state"],
                                                  "district": best["district"], "market": best["market"]}).json()
    assert len(h["days"]) == 7 and h["days"][-1]["date"] == mandi.today_ist().isoformat()
    assert h["days"][-1]["market_price"] == best["modal_price"]
    assert all(d["india_avg"] for d in h["days"] if d["reports"])


def test_live_week_history(client, monkeypatch):
    from app import config
    from app.services import mandi
    week = mandi._week()
    def fake_history(state, crop, d, pages):
        i = week.index(d)
        return [mandi._norm(_rec("Maharashtra", "Nashik", "Lasalgaon", "Onion", 2000 + 100 * i, day=mandi._dmy(d))),
                mandi._norm(_rec("Karnataka", "Kolar", "Kolar", "Onion", 1000 + 100 * i, day=mandi._dmy(d)))]
    monkeypatch.setattr(config, "DATA_GOV_API_KEY", "test-key")
    monkeypatch.setattr(mandi, "_live_history", fake_history)
    monkeypatch.setattr(mandi, "_live_current_crop", lambda crop: fake_history(None, crop, week[-1], 1))
    mandi.clear_cache()
    s = client.get("/api/prices/search", params={"crop": "Onion"}).json()
    assert s["source"] == "live" and [st["state"] for st in s["states"]] == ["Karnataka", "Maharashtra"]
    h = client.get("/api/prices/history", params={"crop": "Onion", "state": "Karnataka", "district": "Kolar", "market": "Kolar"}).json()
    assert [d["market_price"] for d in h["days"]] == [1000 + 100 * i for i in range(7)]
    assert h["market_change_pct"] == 60.0
    mandi.clear_cache()


def test_history_field_name_fallback(monkeypatch):
    from app.services import mandi
    calls = []
    def fake_get(resource, filters, pages):
        calls.append(sorted(filters))
        if "Arrival_Date" in filters:
            raise mandi._BadFilter("HTTP 400")
        return [_rec("Karnataka", "Kolar", "Kolar", "Tomato", 1500, day=filters["arrival_date"])]
    monkeypatch.setattr(mandi, "_get", fake_get)
    d = mandi.today_ist()
    rows = mandi._live_history("Karnataka", "Tomato", d, 1)
    assert len(rows) == 1 and calls == [["Arrival_Date", "Commodity", "State"], ["arrival_date", "commodity", "state"]]


def test_login_required_before_selling_or_bidding(client):
    r = client.post("/api/listings/1/bids", json={"amount": 10, "quantity_kg": 100})
    assert r.status_code == 401 and r.json()["detail"]["code"] == "login_required"
    r = client.post("/api/listings/1/bids", json={"amount": 10, "quantity_kg": 100}, params={"session": "made-up"})
    assert r.status_code == 401
    assert client.get("/api/listings/mine", params={"user": "Ramesh Gowda"}).status_code == 401  # old name trick is gone


def test_listing_validation(client):
    me = new_user(client, "Farmer A")
    soon = (datetime.now(timezone.utc) + timedelta(seconds=5)).isoformat()
    r = create_listing(client, me, closes_at=soon, quantity_kg="0")
    assert r.status_code == 422
    fields = r.json()["detail"]["fields"]
    assert "closes_at" in fields and "quantity_kg" in fields
    r = client.post("/api/listings", data={"crop_name": "Tomato", "quantity_kg": "1", "base_price": "1",
                                           "location": "X town", "closes_at": soon},
                    files={"photo": ("a.png", b"not an image", "image/png")}, params=me)
    assert "photo" in r.json()["detail"]["fields"]


def test_bidding_rules_and_privacy(client):
    farmer = new_user(client, "Farmer B", "9444444444")
    b1 = new_user(client, "Bidder One", "9555555555")
    b2 = new_user(client, "Bidder Two", "9666666666")
    lid = create_listing(client, farmer).json()["id"]  # 100 kg, base ₹10 per kg
    assert client.get(f"/api/listings/{lid}", params=farmer).json()["is_owner"] is True
    assert client.get(f"/api/listings/{lid}", params=b1).json()["is_owner"] is False

    assert bid(client, lid, farmer, 50).status_code == 403
    assert bid(client, lid, b1, 9).status_code == 400  # < base price
    r = bid(client, lid, b1, 10, qty=101)  # more than the farmer is selling
    assert r.status_code == 400 and r.json()["detail"]["field"] == "quantity_kg"
    assert bid(client, lid, b1, 10, qty=0.5).status_code == 400  # less than 1 kg
    assert bid(client, lid, b1, 10, qty=0).status_code == 422
    assert bid(client, lid, b1, 20, qty=40).status_code == 200  # ₹800
    assert bid(client, lid, b2, 12, qty=100).status_code == 200  # ₹1200: lower price, bigger total -> top
    r = bid(client, lid, b1, 19, qty=40)  # own offer must grow
    assert r.status_code == 400 and "higher than your current total" in r.json()["detail"]["message"]
    bid_limiter.reset()  # 5 bids per 10 s per person
    live = bid(client, lid, b1, 15, qty=90).json()  # ₹1350 -> top again
    # one bar per bidder, ordered by first bid; the bar shows the latest offer
    assert [b["label"] for b in live["bars"]] == ["Bidder One", "Bidder Two"]
    one, two = live["bars"]
    assert (one["amount"], one["quantity_kg"], one["total"], one["is_top"], one["rank"]) == (15, 90, 1350, True, 1)
    assert (two["total"], two["is_top"], two["rank"]) == (1200, False, 2)
    assert live["top_offer"] == {"amount": 15, "quantity_kg": 90, "total": 1350}
    assert len(live["history"]) == 3
    assert client.get(f"/api/listings/{lid}", params=b1).json()["my_offer"]["total"] == 1350

    detail = client.get(f"/api/listings/{lid}", params=b2).text
    assert "9555555555" not in detail and "9444444444" not in detail and "@gmail.com" not in detail
    assert client.get(f"/api/listings/{lid}/selection", params=b2).status_code == 403


def test_close_select_decline_complete(client):
    farmer = new_user(client, "Farmer C", "9777777771")
    bidders = [new_user(client, f"Buyer {i}", f"977777778{i}") for i in range(3)]
    lid = create_listing(client, farmer).json()["id"]
    for i, who in enumerate(bidders):
        assert client.post(f"/api/listings/{lid}/bids", json={"amount": 10 + i * 2, "quantity_kg": 100}, params=who).status_code == 200

    expire(lid)
    assert client.get(f"/api/listings/{lid}").json()["status"] == "closed"
    assert client.post(f"/api/listings/{lid}/bids", json={"amount": 99, "quantity_kg": 100}, params=bidders[0]).status_code == 400
    notes = client.get("/api/notifications", params=farmer).json()
    assert notes["unread"] >= 1 and "Bidding closed" in notes["items"][0]["message"]

    sel = client.get(f"/api/listings/{lid}/selection", params=farmer).json()
    ids = [c["bidder_id"] for c in sel["candidates"]]  # highest first
    r = client.post(f"/api/listings/{lid}/selection",
                    json={"primary_bidder_id": ids[0], "backup_bidder_ids": ids[1:]}, params=farmer).json()
    assert r["selection"]["primary"]["contact"]["phone"] == "9777777782"
    assert "contact" not in r["selection"]["backup1"]
    assert "next in line" in client.get("/api/notifications", params=bidders[1]).json()["items"][0]["message"]
    assert client.get("/api/bids/mine", params=bidders[1]).json()[0]["my_status"] == "backup"

    r = client.post(f"/api/listings/{lid}/selection/decline", params=farmer).json()
    assert r["selection"]["primary"]["bidder_id"] == ids[1]
    assert r["selection"]["backup1"]["bidder_id"] == ids[2] and "backup2" not in r["selection"]
    assert "You have been selected" in client.get("/api/notifications", params=bidders[1]).json()["items"][0]["message"]

    finish_deal(client, lid, bidders[1])
    assert client.get(f"/api/listings/{lid}").json()["status"] == "sold"
    assert client.get("/api/bids/mine", params=bidders[1]).json()[0]["my_status"] == "won"
    assert client.get("/api/bids/mine", params=bidders[2]).json()[0]["my_status"] == "lost"
    mine = client.get("/api/listings/mine", params=farmer).json()
    assert [l["id"] for l in mine] == [lid]


def test_admin_only_for_admins(client, admin):
    kiran = new_user(client, "Kiran Rao", "9123456780", "Hassan, Karnataka")
    assert client.get("/api/admin/stats").status_code == 401
    assert client.get("/api/admin/stats", params=kiran).status_code == 403
    assert client.get("/api/auth/me", params=admin).json()["is_admin"] is True
    stats = client.get("/api/admin/stats", params=admin).json()
    assert stats["total_users"] >= 1 and set(stats["labels"]) == {"Farmer", "Bidder", "Both", "Registered only"}
    users = client.get("/api/admin/users", params={**admin, "q": "kiran"}).json()
    assert users[0]["name"] == "Kiran Rao" and users[0]["phone"] == "9123456780" and users[0]["location"] == "Hassan, Karnataka"
    assert users[0]["email"] == "kiran.rao@gmail.com" and "password" not in str(users)
    bidders = client.get("/api/admin/users", params={**admin, "label": "Bidder"}).json()
    assert all(u["label"] == "Bidder" for u in bidders)
    assert client.get("/api/admin/listings", params=admin).status_code == 200


def test_outbid_notification_by_total(client):
    farmer = new_user(client, "Farmer O", "9202020201")
    a = new_user(client, "Outbid A", "9202020202")
    b = new_user(client, "Outbid B", "9202020203")
    c = new_user(client, "Outbid C", "9202020204")
    lid = create_listing(client, farmer).json()["id"]
    note = lambda who: [n for n in client.get("/api/notifications", params=who).json()["items"] if n["type"] == "outbid"]  # noqa: E731
    bid(client, lid, a, 20, qty=50)   # ₹1000
    bid(client, lid, a, 21, qty=50)   # raising your own bid: no notice
    assert note(a) == []
    bid(client, lid, c, 30, qty=20)   # ₹600: higher price per kg but lower total, A is still top
    assert note(a) == []
    bid(client, lid, b, 12, qty=100)  # ₹1200 -> B is top
    msgs = note(a)
    assert len(msgs) == 1 and "no longer the top bidder" in msgs[0]["message"] and "₹1,200.00" in msgs[0]["message"]
    assert msgs[0]["listing_id"] == lid and note(b) == [] and note(c) == [] and note(farmer) == []
    bid(client, lid, a, 25, qty=60)   # ₹1500
    assert len(note(b)) == 1 and len(note(a)) == 1


def _sold_listing(client, farmer, buyer):
    lid = create_listing(client, farmer).json()["id"]
    client.post(f"/api/listings/{lid}/bids", json={"amount": 12, "quantity_kg": 100}, params=buyer)
    expire(lid)
    buyer_id = client.get(f"/api/listings/{lid}/selection", params=farmer).json()["candidates"][0]["bidder_id"]
    client.post(f"/api/listings/{lid}/selection", json={"primary_bidder_id": buyer_id}, params=farmer)
    return lid, buyer_id


def finish_deal(client, lid, buyer):
    """Buyer adds the money, pays into escrow and confirms delivery: the farmer is paid and the listing is sold."""
    p = client.get(f"/api/listings/{lid}/payment", params=buyer).json()
    assert client.post("/api/wallet/deposit", json={"amount": p["amount"]}, params=buyer).status_code == 200
    assert client.post(f"/api/listings/{lid}/payment/pay", params=buyer).json()["status"] == "PAYMENT_HELD"
    r = client.post(f"/api/listings/{lid}/payment/confirm", params=buyer)
    assert r.status_code == 200 and r.json()["status"] == "COMPLETED", r.text
    return r.json()


def _add_product(client, admin, **over):
    form = {"name": "Tomato Seeds 10 g", "category": "seeds", "brand": "GreenGrow", "price": "250", "stock": "3", **over}
    return client.post("/api/admin/products", data=form, files={"photo": ("p.png", png_bytes(), "image/png")}, params=admin)


def test_coupon_for_completed_sale_and_buy_now(client, admin):
    farmer = new_user(client, "Coupon Farmer", "9303030301")
    buyer = new_user(client, "Coupon Buyer", "9303030302")
    assert client.get("/api/rewards", params=farmer).json()["available"] == 0
    lid, _ = _sold_listing(client, farmer, buyer)
    assert client.get("/api/rewards", params=farmer).json()["available"] == 0  # deal not completed yet
    finish_deal(client, lid, buyer)
    assert client.post(f"/api/listings/{lid}/payment/confirm", params=buyer).status_code == 400  # second click: nothing
    r = client.get("/api/rewards", params=farmer).json()
    assert r["available"] == 1 and len(r["coupons"]) == 1
    coupon = r["coupons"][0]
    assert coupon["percent"] == 10 and coupon["code"].startswith("KN10-") and coupon["sale"]["listing_id"] == lid
    assert any(n["type"] == "reward" for n in client.get("/api/notifications", params=farmer).json()["items"])
    assert client.get("/api/rewards", params=buyer).json()["available"] == 0  # only the farmer is rewarded

    pid = _add_product(client, admin).json()["id"]
    listed = client.get("/api/shop/products", params={"category": "seeds"}).json()["products"]
    assert any(p["id"] == pid and p["stock"] == 3 for p in listed)
    assert client.post("/api/shop/orders", json={"product_id": pid, "quantity": 1, "address": "Mandya"}).status_code == 401

    # someone else's coupon is refused, and nothing is taken from stock
    r = client.post("/api/shop/orders", json={"product_id": pid, "quantity": 1, "address": "Hassan town", "coupon_id": coupon["id"]}, params=buyer)
    assert r.status_code == 400
    o = client.post("/api/shop/orders", json={"product_id": pid, "quantity": 2, "address": "Mandya, Karnataka", "coupon_id": coupon["id"]}, params=farmer)
    assert o.status_code == 201, o.text
    o = o.json()
    assert (o["subtotal"], o["discount"], o["total"], o["coupon_code"]) == (500, 50, 450, coupon["code"])
    r = client.get("/api/rewards", params=farmer).json()
    assert r["available"] == 0 and r["coupons"][0]["status"] == "used" and r["coupons"][0]["order_id"] == o["id"]
    # used coupon cannot be used again
    r = client.post("/api/shop/orders", json={"product_id": pid, "quantity": 1, "address": "Mandya, Karnataka", "coupon_id": coupon["id"]}, params=farmer)
    assert r.status_code == 400
    # only 1 left
    r = client.post("/api/shop/orders", json={"product_id": pid, "quantity": 2, "address": "Hassan town"}, params=buyer)
    assert r.status_code == 409 and r.json()["detail"]["stock"] == 1
    assert client.post("/api/shop/orders", json={"product_id": pid, "quantity": 1, "address": "Hassan town"}, params=buyer).status_code == 201
    assert client.post("/api/shop/orders", json={"product_id": pid, "quantity": 1, "address": "Hassan town"}, params=buyer).json()["detail"]["message"] == "Out of stock."
    assert [x["id"] for x in client.get("/api/shop/orders/mine", params=farmer).json()] == [o["id"]]

    # admin sees the order with the buyer's phone; cancelling gives back stock and coupon
    orders = client.get("/api/admin/orders", params=admin).json()
    mine = next(x for x in orders if x["id"] == o["id"])
    assert mine["buyer"]["phone"] == "9303030301" and mine["address"] == "Mandya, Karnataka"
    assert client.post(f"/api/admin/orders/{o['id']}/status", json={"status": "cancelled"}, params=admin).json()["status"] == "cancelled"
    assert client.post(f"/api/admin/orders/{o['id']}/status", json={"status": "delivered"}, params=admin).status_code == 400
    assert next(p for p in client.get("/api/shop/products").json()["products"] if p["id"] == pid)["stock"] == 2
    assert client.get("/api/rewards", params=farmer).json()["available"] == 1


def test_admin_products_add_edit_remove(client, admin):
    r = _add_product(client, admin, name="", category="toys", price="-5", stock="many")
    assert r.status_code == 422 and set(r.json()["detail"]["fields"]) == {"name", "category", "price", "stock"}
    r = client.post("/api/admin/products", data={"name": "Urea", "category": "fertilizers", "brand": "IFFCO", "price": "266", "stock": "10"}, params=admin)
    assert r.status_code == 422 and "photo" in r.json()["detail"]["fields"]
    p = _add_product(client, admin, name="<b>Urea</b> 45 kg", category="fertilizers", brand="IFFCO", price="266.5", stock="10").json()
    assert p["name"] == "Urea 45 kg" and p["price"] == 266.5 and p["photo_url"].startswith("/uploads/products/")
    e = client.post(f"/api/admin/products/{p['id']}", data={"name": "Urea 45 kg", "category": "fertilizers", "brand": "IFFCO", "price": "270", "stock": "8"}, params=admin).json()
    assert e["price"] == 270 and e["stock"] == 8 and e["photo_url"] == p["photo_url"]
    assert client.delete(f"/api/admin/products/{p['id']}", params=admin).json()["ok"]
    assert all(x["id"] != p["id"] for x in client.get("/api/shop/products").json()["products"])
    assert client.get("/api/shop/products", params={"q": "urea"}).json()["products"] == []
    assert client.get("/api/admin/stats", params=admin).json()["products"] >= 1


def test_chat_only_farmer_and_chosen_buyer(client):
    farmer = new_user(client, "Chat Farmer", "9404040401")
    buyer = new_user(client, "Chat Buyer", "9404040402")
    backup = new_user(client, "Chat Backup", "9404040403")
    lid = create_listing(client, farmer).json()["id"]
    client.post(f"/api/listings/{lid}/bids", json={"amount": 12, "quantity_kg": 100}, params=backup)
    client.post(f"/api/listings/{lid}/bids", json={"amount": 14, "quantity_kg": 100}, params=buyer)
    expire(lid)
    cands = client.get(f"/api/listings/{lid}/selection", params=farmer).json()["candidates"]
    buyer_id, backup_id = cands[0]["bidder_id"], cands[1]["bidder_id"]
    assert client.get(f"/api/chats/{lid}/{buyer_id}", params=farmer).status_code == 404  # no buyer chosen yet
    client.post(f"/api/listings/{lid}/selection", json={"primary_bidder_id": buyer_id, "backup_bidder_ids": [backup_id]}, params=farmer)

    assert client.get(f"/api/listings/{lid}", params=buyer).json()["my_chat"] == {"buyer_id": buyer_id, "open": True}
    assert client.get(f"/api/listings/{lid}", params=backup).json()["my_chat"] is None
    assert client.get(f"/api/chats/{lid}/{buyer_id}", params=backup).status_code == 404
    assert client.post(f"/api/chats/{lid}/{backup_id}", json={"body": "hi"}, params=backup).status_code == 404

    m = client.post(f"/api/chats/{lid}/{buyer_id}", json={"body": "Can you pick up on Friday?"}, params=farmer)
    assert m.status_code == 201 and m.json()["mine"]
    assert client.get("/api/chats/unread", params=buyer).json()["unread"] == 1
    lst = client.get("/api/chats", params=buyer).json()
    assert lst["chats"][0]["other"] == {"name": "Chat Farmer", "role": "farmer"} and lst["chats"][0]["last"]["body"] == "Can you pick up on Friday?"
    t = client.get(f"/api/chats/{lid}/{buyer_id}", params=buyer).json()
    assert [x["body"] for x in t["messages"]] == ["Can you pick up on Friday?"] and not t["messages"][0]["mine"]
    assert client.get("/api/chats/unread", params=buyer).json()["unread"] == 0
    r = client.post(f"/api/chats/{lid}/{buyer_id}", json={"body": "Yes, <script>x</script>10 am"}, params=buyer).json()
    assert "<" not in r["body"]
    assert len(client.get(f"/api/chats/{lid}/{buyer_id}", params=farmer, ).json()["messages"]) == 2
    assert client.get(f"/api/chats/{lid}/{buyer_id}", params={**farmer, "after": r["id"]}).json()["messages"] == []
    assert client.post(f"/api/chats/{lid}/{buyer_id}", json={"body": "   "}, params=farmer).status_code == 422

    # deal declined: old chat stays readable but closed; the promoted backup gets a new chat
    client.post(f"/api/listings/{lid}/selection/decline", params=farmer)
    assert client.post(f"/api/chats/{lid}/{buyer_id}", json={"body": "hello?"}, params=buyer).status_code == 400
    assert client.get(f"/api/chats/{lid}/{buyer_id}", params=buyer).json()["can_send"] is False
    assert client.post(f"/api/chats/{lid}/{backup_id}", json={"body": "Hello, I can buy."}, params=backup).status_code == 201
    assert len(client.get("/api/chats", params=farmer).json()["chats"]) == 2


def test_voice_token_not_set_up(client, monkeypatch):
    from app import config
    monkeypatch.setattr(config, "GEMINI_API_KEY", "")
    assert client.get("/api/voice/status").json()["enabled"] is False
    r = client.post("/api/voice/token")
    assert r.status_code == 503 and "GEMINI_API_KEY" in r.json()["detail"]


def test_voice_token_locked_session(client, monkeypatch):
    import json
    import types as pytypes
    from google.genai import _api_client
    from app import config
    sent = {}

    def fake_request(self, method, path, body, http_options=None):
        sent.update(path=path, body=body, version=self._http_options.api_version)
        return pytypes.SimpleNamespace(body=json.dumps({"name": "auth_tokens/test-token"}), headers={})

    monkeypatch.setattr(config, "GEMINI_API_KEY", "secret-server-key")
    monkeypatch.setattr(_api_client.BaseApiClient, "request", fake_request)
    me = new_user(client, "Voice Farmer", "9505050501", "Kolar, Karnataka")
    r = client.post("/api/voice/token", params=me)
    assert r.status_code == 200 and r.json()["token"] == "auth_tokens/test-token" and r.json()["model"] == "gemini-3.8-live"
    assert "secret-server-key" not in r.text
    body = sent["body"]
    assert sent["path"] == "auth_tokens" and sent["version"] == "v1alpha" and body["uses"] == 1
    setup = body["bidiGenerateContentSetup"]
    assert setup["model"] == "models/gemini-3.8-live"
    assert [f["name"] for f in setup["tools"][0]["functionDeclarations"]] == [
        "click", "type_text", "scroll", "go_to_page", "go_back", "press_key", "stop_assistant"]
    assert setup["generationConfig"]["responseModalities"] == ["AUDIO"]
    instruction = setup["systemInstruction"]["parts"][0]["text"]
    assert "Voice Farmer" in instruction and "9505050501" not in instruction  # name yes, phone never sent to Google
    assert "user_confirmed" in json.dumps(setup["tools"]) and "Shall I go ahead?" in instruction
    assert "systemInstruction.parts" in body["fieldMask"] and "tools" in body["fieldMask"]  # locked
    codes = [client.post("/api/voice/token", params=me).status_code for _ in range(7)]
    assert 429 in codes


def test_voice_token_google_error_hides_key(client, monkeypatch):
    from google.genai import _api_client
    from app import config

    def boom(self, *a, **k):
        raise ConnectionError("https://generativelanguage.googleapis.com/?key=secret-server-key unreachable")

    monkeypatch.setattr(config, "GEMINI_API_KEY", "secret-server-key")
    monkeypatch.setattr(_api_client.BaseApiClient, "request", boom)
    r = client.post("/api/voice/token")
    assert r.status_code == 503 and "secret-server-key" not in r.text and "try again" in r.json()["detail"]


def test_bid_rate_limit(client):
    farmer = new_user(client, "Farmer R", "9101010101")
    b = new_user(client, "Spammer", "9101010102")
    lid = create_listing(client, farmer).json()["id"]
    codes = [client.post(f"/api/listings/{lid}/bids", json={"amount": 10 + i, "quantity_kg": 100}, params=b).status_code for i in range(8)]
    assert 429 in codes


def test_withdraw_bid_and_bidder_spam_rate(client):
    farmer = new_user(client, "Spam Farmer", "9606060601")
    a = new_user(client, "Spam A", "9606060602")
    b = new_user(client, "Spam B", "9606060603")
    l1 = create_listing(client, farmer).json()["id"]
    l2 = create_listing(client, farmer).json()["id"]
    bid(client, l1, a, 15)
    bid(client, l1, b, 12)
    bid(client, l2, a, 11)
    assert client.post(f"/api/listings/{l1}/bids/withdraw", params=farmer).status_code == 403  # not your bid
    r = client.post(f"/api/listings/{l1}/bids/withdraw", params=a)
    assert r.status_code == 200 and [x["label"] for x in r.json()["bars"]] == ["Spam B"] and r.json()["bars"][0]["is_top"]
    assert any(n["type"] == "top_again" for n in client.get("/api/notifications", params=b).json()["items"])
    assert client.post(f"/api/listings/{l1}/bids/withdraw", params=a).status_code == 400  # nothing left to withdraw
    r = bid(client, l1, a, 50)
    assert r.status_code == 400 and "withdrew" in r.json()["detail"]
    assert client.get(f"/api/listings/{l1}", params=a).json()["my_offer"]["withdrawn"] is True
    assert {x["id"]: x["my_status"] for x in client.get("/api/bids/mine", params=a).json()}[l1] == "withdrawn"
    me = client.get("/api/auth/me", params=a).json()["spam"]["as_bidder"]
    assert me == {"cancelled": 1, "total": 2, "rate": 50.0}  # withdrew from 1 of the 2 auctions bid in
    # the farmer (and only the farmer) sees every bidder's spam rate
    rates = client.get(f"/api/listings/{l1}/bidder-spam", params=farmer).json()
    assert rates[str(client.get("/api/auth/me", params=a).json()["id"])]["rate"] == 50.0
    assert client.get(f"/api/listings/{l1}/bidder-spam", params=b).status_code == 403
    assert "spam" not in str(client.get(f"/api/listings/{l1}", params=b).json()["live"])  # not in the public graph
    expire(l2)
    assert client.post(f"/api/listings/{l2}/bids/withdraw", params=a).status_code == 400  # only while bidding is open


def test_farmer_cancel_and_farmer_spam_rate(client):
    farmer = new_user(client, "Cancel Farmer", "9707070701")
    buyer = new_user(client, "Cancel Buyer", "9707070702")
    keep = create_listing(client, farmer).json()["id"]
    gone = create_listing(client, farmer).json()["id"]
    bid(client, gone, buyer, 12)
    assert client.post(f"/api/listings/{gone}/cancel", params=buyer).status_code == 403
    r = client.post(f"/api/listings/{gone}/cancel", params=farmer)
    assert r.status_code == 200 and r.json()["status"] == "cancelled"
    assert "cancelled the listing" in client.get("/api/notifications", params=buyer).json()["items"][0]["message"]
    assert {x["id"]: x["my_status"] for x in client.get("/api/bids/mine", params=buyer).json()}[gone] == "cancelled"
    assert bid(client, gone, buyer, 20).status_code == 400
    assert client.post(f"/api/listings/{gone}/cancel", params=farmer).status_code == 400  # already cancelled
    # bidders see the farmer's spam rate on every card
    cardrow = next(x for x in client.get("/api/listings").json() if x["id"] == keep)
    assert cardrow["farmer_spam"] == {"cancelled": 1, "total": 2, "rate": 50.0}
    # closing a listing that ended with no bids does not count
    empty = create_listing(client, farmer).json()["id"]
    expire(empty)
    client.post(f"/api/listings/{empty}/cancel", params=farmer)
    assert client.get("/api/auth/me", params=farmer).json()["spam"]["as_farmer"] == {"cancelled": 1, "total": 3, "rate": 33.3}
    # after a buyer is chosen it can no longer be cancelled
    lid, _ = _sold_listing(client, farmer, buyer)
    assert client.post(f"/api/listings/{lid}/cancel", params=farmer).status_code == 400


def test_partial_sale_relists_the_rest(client):
    farmer = new_user(client, "Part Farmer", "9808080801")
    small = new_user(client, "Small Buyer", "9808080802")
    other = new_user(client, "Other Buyer", "9808080803")
    lid = create_listing(client, farmer, quantity_kg="1000").json()["id"]
    bid(client, lid, small, 20, qty=300)  # ₹6000 -> top
    bid(client, lid, other, 10, qty=500)  # ₹5000
    expire(lid)
    cands = client.get(f"/api/listings/{lid}/selection", params=farmer).json()["candidates"]
    assert [(c["quantity_kg"], c["total"]) for c in cands] == [(300, 6000), (500, 5000)]
    assert all(c["spam"]["rate"] == 0.0 for c in cands)
    client.post(f"/api/listings/{lid}/selection", json={"primary_bidder_id": cands[0]["bidder_id"]}, params=farmer)
    assert finish_deal(client, lid, small)["amount"] == 6000
    rest_id = client.get(f"/api/listings/{lid}").json()["remainder_id"]
    assert rest_id
    rest = client.get(f"/api/listings/{rest_id}").json()
    assert (rest["status"], rest["quantity_kg"], rest["parent_id"], rest["bidder_count"]) == ("active", 700, lid, 0)
    sold = client.get(f"/api/listings/{lid}").json()
    assert sold["status"] == "sold" and sold["sold_kg"] == 300 and sold["remainder_id"] == rest_id
    assert any(n["type"] == "remainder" and n["listing_id"] == rest_id
               for n in client.get("/api/notifications", params=other).json()["items"])
    assert not any(n["type"] == "remainder" for n in client.get("/api/notifications", params=small).json()["items"])
    assert bid(client, rest_id, other, 10, qty=700).status_code == 200  # anyone can bid on the rest
    assert bid(client, rest_id, other, 10, qty=701).status_code == 400
    # buying everything leaves nothing to relist
    lid2 = create_listing(client, farmer).json()["id"]
    bid(client, lid2, small, 12, qty=100)
    expire(lid2)
    client.post(f"/api/listings/{lid2}/selection", json={"primary_bidder_id": cands[0]["bidder_id"]}, params=farmer)
    finish_deal(client, lid2, small)
    assert client.get(f"/api/listings/{lid2}").json()["remainder_id"] is None


def test_invoice_pdf_for_farmer_and_buyer_only(client):
    farmer = new_user(client, "Invoice Farmer", "9909090901", "Gokak, Belagavi, Karnataka")
    buyer = new_user(client, "Invoice Buyer", "9909090902", "Bowenpally, Hyderabad, Telangana")
    stranger = new_user(client, "Invoice Stranger", "9909090903")
    lid, _ = _sold_listing(client, farmer, buyer)
    assert client.get(f"/api/listings/{lid}/invoice", params=farmer).status_code == 404  # not completed yet
    assert client.get(f"/api/listings/{lid}", params=buyer).json()["can_invoice"] is False
    finish_deal(client, lid, buyer)
    assert client.get(f"/api/listings/{lid}", params=buyer).json()["can_invoice"] is True
    assert client.get(f"/api/listings/{lid}", params=stranger).json()["can_invoice"] is False
    assert next(x for x in client.get("/api/bids/mine", params=buyer).json() if x["id"] == lid)["can_invoice"]
    for who in (farmer, buyer):
        r = client.get(f"/api/listings/{lid}/invoice", params=who)
        assert r.status_code == 200 and r.headers["content-type"] == "application/pdf" and r.content[:5] == b"%PDF-"
        assert "attachment" in r.headers["content-disposition"] and "KN-INV-" in r.headers["content-disposition"]
    assert client.get(f"/api/listings/{lid}/invoice", params=stranger).status_code == 403
    assert client.get(f"/api/listings/{lid}/invoice").status_code == 401


def test_invoice_contents():
    from pypdf import PdfReader
    from app.services.invoice import amount_in_words, build_invoice
    from app.models import Listing, Selection, User
    farmer = User(name="ರಮೇಶ್ Gowda", phone="9000000001", location="Mandya, Karnataka", email="r@gmail.com")
    buyer = User(name="Anil Sharma", phone="9000000004", location="Bengaluru", email="a@gmail.com")
    listing = Listing(id=7, crop_name="Tomato", quality_grade="High Quality", location="Mandya, Karnataka")
    listing.farmer = farmer
    sale = Selection(id=3, price_per_kg=19.5, quantity_kg=1200, created_at=datetime(2026, 12, 1, 4, 30),
                     completed_at=datetime(2026, 12, 1, 4, 30))
    sale.bidder = buyer
    text = PdfReader(io.BytesIO(build_invoice(listing, sale))).pages[0].extract_text()
    for want in ["INVOICE", "KN-INV-2026-00003", "SELLER (FARMER)", "BUYER (BIDDER)", "Anil Sharma", "9000000004",
                 "a@gmail.com", "Tomato (High Quality)", "1200 kg", "₹19.50 / kg", "₹23,400.00",
                 "Twenty Three Thousand Four Hundred Rupees Only", "01 Dec 2026, 10:00 AM IST"]:
        assert want in text, want
    assert amount_in_words(10_00_00_000) == "Ten Crore Rupees Only"
    assert amount_in_words(1.05) == "One Rupees and Five Paise Only"


def test_suggested_base_price_is_state_average(client, monkeypatch):
    from app import config
    from app.services import mandi
    records = [mandi._norm(r) for r in [
        _rec("Karnataka", "Kolar", "Kolar", "Tomato", 1400),
        _rec("Karnataka", "Bangalore", "Binny Mill", "Tomato", 1800),
        _rec("Maharashtra", "Nashik", "Lasalgaon", "Tomato", 3000),
        _rec("Karnataka", "Hassan", "Hassan", "Soyabean", 4400),
    ]]
    monkeypatch.setattr(config, "DATA_GOV_API_KEY", "test-key")
    monkeypatch.setattr(mandi, "_live_current_all", lambda: records)
    mandi.clear_cache()
    s = client.get("/api/prices/suggest", params={"crop": "Tomato", "location": "Gokak, Belagavi, Karnataka"}).json()
    assert (s["source"], s["state"], s["scope"], s["price_per_kg"], s["markets"]) == ("live", "Karnataka", "state", 16.0, 2)
    assert (s["min_per_kg"], s["max_per_kg"]) == (14.0, 18.0)
    s = client.get("/api/prices/suggest", params={"crop": "Tomato", "location": "Nashik, maharashtra"}).json()
    assert (s["state"], s["price_per_kg"]) == ("Maharashtra", 30.0)
    s = client.get("/api/prices/suggest", params={"crop": "Soybean", "location": "Hassan, Karnataka"}).json()
    assert s["price_per_kg"] == 44.0  # sell-form name mapped to the Agmarknet name
    s = client.get("/api/prices/suggest", params={"crop": "Tomato", "location": "Kochi, Kerala"}).json()
    assert (s["scope"], s["price_per_kg"]) == ("india", 20.67)  # no Kerala mandi today -> India average
    assert client.get("/api/prices/suggest", params={"crop": "Wheat", "location": "Mandya"}).json()["available"] is False
    mandi.clear_cache()


# ---------------------------------------------------------------- wallet, escrow, disputes, bans

def _deal(client, farmer, buyer, price=50, qty=100, backups=()):
    """Listing of 100 kg, buyer bids price x qty (plus optional backup bidders), closed, buyer chosen."""
    lid = create_listing(client, farmer, quantity_kg="100", base_price="10").json()["id"]
    bid(client, lid, buyer, price, qty=qty)
    for i, b in enumerate(backups):
        bid(client, lid, b, price - 1 - i, qty=qty)
    expire(lid)
    cands = client.get(f"/api/listings/{lid}/selection", params=farmer).json()["candidates"]
    client.post(f"/api/listings/{lid}/selection", params=farmer,
                json={"primary_bidder_id": cands[0]["bidder_id"], "backup_bidder_ids": [c["bidder_id"] for c in cands[1:]]})
    return lid


def wallet_of(client, who):
    return client.get("/api/wallet", params=who).json()


def test_wallet_add_and_withdraw(client):
    me = new_user(client, "Wallet Person", "9121212121")
    assert wallet_of(client, me)["balance"] == 0
    assert client.post("/api/wallet/deposit", json={"amount": 100}, params=me).json()["balance"] == 100
    assert client.post("/api/wallet/withdraw", json={"amount": 40.5}, params=me).json()["balance"] == 59.5
    r = client.post("/api/wallet/withdraw", json={"amount": 60}, params=me)
    assert r.status_code == 400 and r.json()["detail"]["field"] == "amount"
    assert client.post("/api/wallet/deposit", json={"amount": 0}, params=me).status_code == 400
    assert client.post("/api/wallet/deposit", json={"amount": 2_000_000}, params=me).status_code == 400  # > ₹10 lakh at once
    w = wallet_of(client, me)
    assert [(x["kind"], x["amount"], x["balance_after"]) for x in w["txns"]] == [("withdraw", -40.5, 59.5), ("deposit", 100, 100)]
    assert client.get("/api/auth/me", params=me).json()["wallet"] == 59.5
    assert client.get("/api/wallet").status_code == 401


def test_escrow_pay_confirm_releases_to_farmer(client):
    farmer, buyer = new_user(client, "Escrow Farmer", "9131313101"), new_user(client, "Escrow Buyer", "9131313102")
    lid = _deal(client, farmer, buyer)  # ₹5,000
    p = client.get(f"/api/listings/{lid}/payment", params=buyer).json()
    assert (p["status"], p["amount"], p["can"]["pay"]) == ("AWAITING_PAYMENT", 5000, True)
    assert client.get(f"/api/listings/{lid}/payment", params=new_user(client, "Escrow Nosy", "9131313103")).status_code == 404
    r = client.post(f"/api/listings/{lid}/payment/pay", params=buyer)
    assert r.status_code == 400 and r.json()["detail"]["code"] == "not_enough_money" and r.json()["detail"]["needed"] == 5000
    client.post("/api/wallet/deposit", json={"amount": 6000}, params=buyer)
    assert client.post(f"/api/listings/{lid}/payment/pay", params=farmer).status_code == 403  # only the buyer pays
    p = client.post(f"/api/listings/{lid}/payment/pay", params=buyer).json()
    assert p["status"] == "PAYMENT_HELD" and p["release_at"] and p["can"]["confirm"] and p["can"]["dispute"]
    assert wallet_of(client, buyer)["balance"] == 1000 and wallet_of(client, buyer)["held_by_me"] == 5000
    assert wallet_of(client, farmer)["coming_to_me"] == 5000 and wallet_of(client, farmer)["balance"] == 0
    assert client.post(f"/api/listings/{lid}/payment/pay", params=buyer).status_code == 400  # no double payment
    assert any(n["type"] == "payment_held" for n in client.get("/api/notifications", params=farmer).json()["items"])
    # the deal can no longer be declined once paid
    assert client.post(f"/api/listings/{lid}/selection/decline", params=farmer).status_code == 400
    p = client.post(f"/api/listings/{lid}/payment/confirm", params=buyer).json()
    assert p["status"] == "COMPLETED" and p["released"] == 5000
    assert [e["status"] for e in p["events"]] == ["AWAITING_PAYMENT", "PAYMENT_HELD", "DELIVERED", "COMPLETED"]
    assert wallet_of(client, farmer)["balance"] == 5000
    assert client.get(f"/api/listings/{lid}").json()["status"] == "sold"
    assert client.get("/api/rewards", params=farmer).json()["available"] == 1
    mine = client.get("/api/payments/mine", params=farmer).json()
    assert [x["status"] for x in mine["as_farmer"]] == ["COMPLETED"] and mine["as_buyer"] == []


def test_escrow_released_automatically_when_nobody_complains(client):
    from app.models import Payment
    from app.services.escrow import auto_release_due
    farmer, buyer = new_user(client, "Auto Farmer", "9141414101"), new_user(client, "Auto Buyer", "9141414102")
    lid = _deal(client, farmer, buyer, price=20)  # ₹2,000
    client.post("/api/wallet/deposit", json={"amount": 2000}, params=buyer)
    client.post(f"/api/listings/{lid}/payment/pay", params=buyer)
    db = SessionLocal()
    assert auto_release_due(db) == []  # not due yet
    p = db.query(Payment).filter_by(listing_id=lid).one()
    p.release_at = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(seconds=1)
    db.commit()
    assert auto_release_due(db) == [lid]
    db.close()
    assert client.get(f"/api/listings/{lid}/payment", params=farmer).json()["status"] == "COMPLETED"
    assert wallet_of(client, farmer)["balance"] == 2000
    assert any(n["type"] == "payment_released" for n in client.get("/api/notifications", params=buyer).json()["items"])


def test_dispute_partial_settlement(client, admin):
    """The demo story: 100 kg onions for ₹5,000, 10 kg damaged -> ₹500 back to the buyer, ₹4,500 to the farmer."""
    farmer, buyer = new_user(client, "Dispute Farmer", "9151515101"), new_user(client, "Dispute Buyer", "9151515102")
    lid = _deal(client, farmer, buyer)
    client.post("/api/wallet/deposit", json={"amount": 5000}, params=buyer)
    client.post(f"/api/listings/{lid}/payment/pay", params=buyer)
    url = f"/api/listings/{lid}/payment/dispute"
    assert client.post(url, data={"reason": "bad", "description": "ten kilos rotten"}, params=buyer).status_code == 400
    assert client.post(url, data={"reason": "damaged", "description": "short"}, params=buyer).status_code == 400
    assert client.post(url, data={"reason": "damaged", "description": "10 kg of the onions were rotten"},
                       params=farmer).status_code == 403
    r = client.post(url, data={"reason": "damaged", "description": "10 kg of the onions were rotten"},
                    files=[("photos", ("a.png", png_bytes(), "image/png"))], params=buyer)
    assert r.status_code == 201, r.text
    p = r.json()
    assert p["status"] == "DISPUTED" and p["dispute"]["buyer_photos"][0].startswith("/uploads/disputes/")
    assert client.post(f"/api/listings/{lid}/payment/confirm", params=buyer).status_code == 400  # frozen
    assert any(n["type"] == "disputed" for n in client.get("/api/notifications", params=farmer).json()["items"])
    assert any(n["type"] == "dispute_admin" for n in client.get("/api/notifications", params=admin).json()["items"])
    resp = f"{url}/response"
    assert client.post(resp, data={"response": "Only 2 kg were soft, the rest fine"}, params=buyer).status_code == 403
    assert client.post(resp, data={"response": "Only 2 kg were soft, the rest fine"}, params=farmer).status_code == 200
    assert client.post(resp, data={"response": "Sending a second answer now"}, params=farmer).status_code == 400
    # admin only
    assert client.get("/api/admin/disputes", params=buyer).status_code == 403
    d = next(x for x in client.get("/api/admin/disputes", params=admin).json() if x["listing_id"] == lid)
    assert d["dispute"]["farmer_response"].startswith("Only 2 kg") and d["buyer_contact"]["phone"] == "9151515102"
    assert client.get("/api/admin/stats", params=admin).json()["open_disputes"] >= 1
    did = d["dispute"]["id"]
    bad = client.post(f"/api/admin/disputes/{did}/resolve", json={"outcome": "partial", "refund_amount": 5000}, params=admin)
    assert bad.status_code == 400
    r = client.post(f"/api/admin/disputes/{did}/resolve", json={"outcome": "partial", "refund_amount": 500,
                                                                "note": "10 kg damaged"}, params=admin).json()
    assert (r["status"], r["refunded"], r["released"]) == ("PARTIALLY_SETTLED", 500, 4500)
    assert wallet_of(client, buyer)["balance"] == 500 and wallet_of(client, farmer)["balance"] == 4500
    assert client.get(f"/api/listings/{lid}").json()["status"] == "sold"
    assert client.post(f"/api/admin/disputes/{did}/resolve", json={"outcome": "release"}, params=admin).status_code == 400
    from pypdf import PdfReader
    text = PdfReader(io.BytesIO(client.get(f"/api/listings/{lid}/invoice", params=buyer).content)).pages[0].extract_text()
    assert "Refunded to buyer" in text and "4,500" in text


def test_dispute_full_refund_gives_the_deal_to_the_backup(client, admin):
    farmer = new_user(client, "Refund Farmer", "9161616101")
    buyer, backup = new_user(client, "Refund Buyer", "9161616102"), new_user(client, "Refund Backup", "9161616103")
    lid = _deal(client, farmer, buyer, backups=[backup])
    client.post("/api/wallet/deposit", json={"amount": 5000}, params=buyer)
    client.post(f"/api/listings/{lid}/payment/pay", params=buyer)
    client.post(f"/api/listings/{lid}/payment/dispute", data={"reason": "not_delivered", "description": "Nothing arrived at all"},
                params=buyer)
    did = client.get(f"/api/listings/{lid}/payment", params=buyer).json()["dispute"]["id"]
    r = client.post(f"/api/admin/disputes/{did}/resolve", json={"outcome": "refund"}, params=admin).json()
    assert r["status"] == "REFUNDED" and wallet_of(client, buyer)["balance"] == 5000
    nxt = client.get(f"/api/listings/{lid}/payment", params=backup).json()
    assert nxt["status"] == "AWAITING_PAYMENT" and nxt["buyer"]["name"] == "Refund Backup" and nxt["amount"] == 4900
    assert client.get(f"/api/listings/{lid}/payment", params=buyer).status_code == 404  # no longer their deal
    assert client.get("/api/bids/mine", params=backup).json()[0]["my_status"] == "won"


def test_decline_before_payment_cancels_it(client):
    farmer = new_user(client, "Decline Farmer", "9171717101")
    buyer, backup = new_user(client, "Decline Buyer", "9171717102"), new_user(client, "Decline Backup", "9171717103")
    lid = _deal(client, farmer, buyer, backups=[backup])
    r = client.post(f"/api/listings/{lid}/selection/decline", params=farmer).json()
    assert r["payment"]["buyer"]["name"] == "Decline Backup" and r["payment"]["status"] == "AWAITING_PAYMENT"
    assert client.get("/api/payments/mine", params=buyer).json()["as_buyer"] == []  # the cancelled one is hidden


def test_accept_current_deal_during_bidding(client):
    farmer = new_user(client, "Early Farmer", "9181818101")
    a, b, c, d = (new_user(client, f"Early Bidder {i}", f"918181810{i + 2}") for i in range(4))
    lid = create_listing(client, farmer, quantity_kg="100", base_price="10").json()["id"]
    assert client.post(f"/api/listings/{lid}/selection/accept-now", params=farmer).status_code == 400  # no bids yet
    for who, price in ((a, 20), (b, 25), (c, 22), (d, 11)):
        bid(client, lid, who, price)
    assert client.post(f"/api/listings/{lid}/selection/accept-now", params=a).status_code == 403
    r = client.post(f"/api/listings/{lid}/selection/accept-now", params=farmer).json()
    assert r["status"] == "deal_pending"
    assert r["selection"]["primary"]["label"] == "Early Bidder 1" and r["selection"]["backup1"]["label"] == "Early Bidder 2"
    assert r["selection"]["backup2"]["label"] == "Early Bidder 0" and r["payment"]["amount"] == 2500
    assert bid(client, lid, d, 30).status_code == 400  # bidding is over
    assert any(n["type"] == "lost" for n in client.get("/api/notifications", params=d).json()["items"])
    assert client.post(f"/api/listings/{lid}/selection/accept-now", params=farmer).status_code == 400


def test_ban_blocks_sign_in_and_cleans_up(client, admin):
    bad = new_user(client, "Banned Person", "9191919101")
    farmer = new_user(client, "Ban Farmer", "9191919102")
    other = new_user(client, "Ban Other", "9191919103")
    own = create_listing(client, bad).json()["id"]
    bid(client, own, other, 12)
    theirs = create_listing(client, farmer).json()["id"]
    bid(client, theirs, bad, 15)
    me = client.get("/api/auth/me", params=bad).json()
    assert client.post(f"/api/admin/users/{me['id']}/ban", json={"reason": "x"}, params=admin).status_code == 400
    assert client.post(f"/api/admin/users/{me['id']}/ban", json={"reason": "Fake bids"}, params=bad).status_code == 403
    r = client.post(f"/api/admin/users/{me['id']}/ban", json={"reason": "Fake bids on many listings"}, params=admin).json()
    assert r == {"ok": True, "cancelled_listings": 1, "withdrawn_bids": 1}
    assert client.get("/api/auth/me", params=bad).status_code == 401  # signed out everywhere
    login = client.post("/api/auth/login", json={"email": email_for("Banned Person"), "password": "Secret123"})
    assert login.status_code == 403 and "Fake bids" in login.json()["detail"]["message"]
    assert client.post("/api/auth/login", json={"email": email_for("Banned Person"), "password": "wrong"}).status_code == 401
    assert client.get(f"/api/listings/{own}").json()["status"] == "cancelled"
    assert client.get(f"/api/listings/{theirs}").json()["bidder_count"] == 0
    row = next(u for u in client.get("/api/admin/users", params=admin).json() if u["id"] == me["id"])
    assert row["is_banned"] and row["ban_reason"] == "Fake bids on many listings"
    admin_id = client.get("/api/auth/me", params=admin).json()["id"]
    assert client.post(f"/api/admin/users/{admin_id}/ban", json={"reason": "testing it"}, params=admin).status_code == 400
    assert client.post(f"/api/admin/users/{me['id']}/unban", params=admin).json() == {"ok": True}
    assert client.post("/api/auth/login", json={"email": email_for("Banned Person"), "password": "Secret123"}).status_code == 200
