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
from app.routers.voice import token_limiter  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(autouse=True)
def _no_rate_limit():
    for limiter in (bid_limiter, chat_limiter, order_limiter, token_limiter):
        limiter.reset()


def new_user(c, name, phone="9000011111", location="Mandya, Karnataka"):
    """'Your details' step. Returns the query params the site sends to act as this user."""
    r = c.post("/api/users", json={"name": name, "phone": phone, "location": location})
    assert r.status_code == 201, r.text
    return {"user": name}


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


@pytest.mark.parametrize("phone", ["12345", "12345678901", "98765abcde", "+919876543", "98765 4321", ""])
def test_phone_must_be_exactly_10_digits(client, phone):
    r = client.post("/api/users", json={"name": f"Someone {phone}", "phone": phone, "location": "Mandya"})
    assert r.status_code == 422 and "phone" in r.json()["detail"]["fields"]


def test_taken_names_are_refused(client):
    new_user(client, "Asha")
    for same in ["Asha", "asha", " ASHA "]:
        r = client.post("/api/users", json={"name": same, "phone": "9000022222", "location": "Hassan"})
        assert r.status_code == 409 and "already taken" in r.json()["detail"]["fields"]["name"]
    assert client.get("/api/users/asha").json()["name"] == "Asha"
    assert client.get("/api/users/Nobody").status_code == 404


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


def test_details_required_before_selling_or_bidding(client):
    r = client.post("/api/listings/1/bids", json={"amount": 10})
    assert r.status_code == 401 and r.json()["detail"]["code"] == "details_required"
    r = client.post("/api/listings/1/bids", json={"amount": 10}, params={"user": "Unknown Person"})
    assert r.status_code == 401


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
    lid = create_listing(client, farmer).json()["id"]
    assert client.get(f"/api/listings/{lid}", params=farmer).json()["is_owner"] is True
    assert client.get(f"/api/listings/{lid}", params=b1).json()["is_owner"] is False

    assert client.post(f"/api/listings/{lid}/bids", json={"amount": 50}, params=farmer).status_code == 403
    assert client.post(f"/api/listings/{lid}/bids", json={"amount": 9}, params=b1).status_code == 400  # < base
    assert client.post(f"/api/listings/{lid}/bids", json={"amount": 10}, params=b1).status_code == 200
    assert client.post(f"/api/listings/{lid}/bids", json={"amount": 10.5}, params=b2).status_code == 400  # < increment
    r = client.post(f"/api/listings/{lid}/bids", json={"amount": 10, "seen_top": 9}, params=b2)
    assert r.status_code == 409 and "Someone just bid higher" in r.json()["detail"]["message"]
    assert client.post(f"/api/listings/{lid}/bids", json={"amount": 12}, params=b2).status_code == 200
    live = client.post(f"/api/listings/{lid}/bids", json={"amount": 15}, params=b1).json()
    # one bar per bidder, ordered by first bid; existing bar grew
    assert [b["label"] for b in live["bars"]] == ["Bidder One", "Bidder Two"]
    assert live["bars"][0]["amount"] == 15 and live["bars"][0]["is_top"]
    assert len(live["history"]) == 3

    detail = client.get(f"/api/listings/{lid}", params=b2).text
    assert "9555555555" not in detail and "9444444444" not in detail
    assert client.get(f"/api/listings/{lid}/selection", params=b2).status_code == 403


def test_close_select_decline_complete(client):
    farmer = new_user(client, "Farmer C", "9777777771")
    bidders = [new_user(client, f"Buyer {i}", f"977777778{i}") for i in range(3)]
    lid = create_listing(client, farmer).json()["id"]
    for i, who in enumerate(bidders):
        assert client.post(f"/api/listings/{lid}/bids", json={"amount": 10 + i * 2}, params=who).status_code == 200

    expire(lid)
    assert client.get(f"/api/listings/{lid}").json()["status"] == "closed"
    assert client.post(f"/api/listings/{lid}/bids", json={"amount": 99}, params=bidders[0]).status_code == 400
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

    r = client.post(f"/api/listings/{lid}/selection/complete", params=farmer).json()
    assert r["status"] == "sold"
    assert client.get("/api/bids/mine", params=bidders[1]).json()[0]["my_status"] == "won"
    assert client.get("/api/bids/mine", params=bidders[2]).json()[0]["my_status"] == "lost"
    mine = client.get("/api/listings/mine", params=farmer).json()
    assert [l["id"] for l in mine] == [lid]


def test_admin_shows_user_details(client):
    new_user(client, "Kiran Rao", "9123456780", "Hassan, Karnataka")
    stats = client.get("/api/admin/stats").json()
    assert stats["total_users"] >= 1 and set(stats["labels"]) == {"Farmer", "Bidder", "Both", "Registered only"}
    users = client.get("/api/admin/users", params={"q": "kiran"}).json()
    assert users[0]["name"] == "Kiran Rao" and users[0]["phone"] == "9123456780" and users[0]["location"] == "Hassan, Karnataka"
    bidders = client.get("/api/admin/users", params={"label": "Bidder"}).json()
    assert bidders and all(u["label"] == "Bidder" for u in bidders)
    assert client.get("/api/admin/listings").status_code == 200


def test_outbid_notification(client):
    farmer = new_user(client, "Farmer O", "9202020201")
    a = new_user(client, "Outbid A", "9202020202")
    b = new_user(client, "Outbid B", "9202020203")
    lid = create_listing(client, farmer).json()["id"]
    note = lambda who: [n for n in client.get("/api/notifications", params=who).json()["items"] if n["type"] == "outbid"]  # noqa: E731
    client.post(f"/api/listings/{lid}/bids", json={"amount": 10}, params=a)
    client.post(f"/api/listings/{lid}/bids", json={"amount": 11}, params=a)  # raising your own bid: no notice
    assert note(a) == []
    client.post(f"/api/listings/{lid}/bids", json={"amount": 13}, params=b)
    msgs = note(a)
    assert len(msgs) == 1 and "no longer the top bidder" in msgs[0]["message"] and "₹13" in msgs[0]["message"]
    assert msgs[0]["listing_id"] == lid and note(b) == [] and note(farmer) == []
    client.post(f"/api/listings/{lid}/bids", json={"amount": 15}, params=a)
    assert len(note(b)) == 1 and len(note(a)) == 1


def _sold_listing(client, farmer, buyer):
    lid = create_listing(client, farmer).json()["id"]
    client.post(f"/api/listings/{lid}/bids", json={"amount": 12}, params=buyer)
    expire(lid)
    buyer_id = client.get(f"/api/listings/{lid}/selection", params=farmer).json()["candidates"][0]["bidder_id"]
    client.post(f"/api/listings/{lid}/selection", json={"primary_bidder_id": buyer_id}, params=farmer)
    return lid, buyer_id


def _add_product(client, **over):
    form = {"name": "Tomato Seeds 10 g", "category": "seeds", "brand": "GreenGrow", "price": "250", "stock": "3", **over}
    return client.post("/api/admin/products", data=form, files={"photo": ("p.png", png_bytes(), "image/png")})


def test_coupon_for_completed_sale_and_buy_now(client):
    farmer = new_user(client, "Coupon Farmer", "9303030301")
    buyer = new_user(client, "Coupon Buyer", "9303030302")
    assert client.get("/api/rewards", params=farmer).json()["available"] == 0
    lid, _ = _sold_listing(client, farmer, buyer)
    assert client.get("/api/rewards", params=farmer).json()["available"] == 0  # deal not completed yet
    client.post(f"/api/listings/{lid}/selection/complete", params=farmer)
    client.post(f"/api/listings/{lid}/selection/complete", params=farmer)  # second click changes nothing
    r = client.get("/api/rewards", params=farmer).json()
    assert r["available"] == 1 and len(r["coupons"]) == 1
    coupon = r["coupons"][0]
    assert coupon["percent"] == 10 and coupon["code"].startswith("KN10-") and coupon["sale"]["listing_id"] == lid
    assert any(n["type"] == "reward" for n in client.get("/api/notifications", params=farmer).json()["items"])
    assert client.get("/api/rewards", params=buyer).json()["available"] == 0  # only the farmer is rewarded

    pid = _add_product(client).json()["id"]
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
    orders = client.get("/api/admin/orders").json()
    mine = next(x for x in orders if x["id"] == o["id"])
    assert mine["buyer"]["phone"] == "9303030301" and mine["address"] == "Mandya, Karnataka"
    assert client.post(f"/api/admin/orders/{o['id']}/status", json={"status": "cancelled"}).json()["status"] == "cancelled"
    assert client.post(f"/api/admin/orders/{o['id']}/status", json={"status": "delivered"}).status_code == 400
    assert next(p for p in client.get("/api/shop/products").json()["products"] if p["id"] == pid)["stock"] == 2
    assert client.get("/api/rewards", params=farmer).json()["available"] == 1


def test_admin_products_add_edit_remove(client):
    r = _add_product(client, name="", category="toys", price="-5", stock="many")
    assert r.status_code == 422 and set(r.json()["detail"]["fields"]) == {"name", "category", "price", "stock"}
    r = client.post("/api/admin/products", data={"name": "Urea", "category": "fertilizers", "brand": "IFFCO", "price": "266", "stock": "10"})
    assert r.status_code == 422 and "photo" in r.json()["detail"]["fields"]
    p = _add_product(client, name="<b>Urea</b> 45 kg", category="fertilizers", brand="IFFCO", price="266.5", stock="10").json()
    assert p["name"] == "Urea 45 kg" and p["price"] == 266.5 and p["photo_url"].startswith("/uploads/products/")
    e = client.post(f"/api/admin/products/{p['id']}", data={"name": "Urea 45 kg", "category": "fertilizers", "brand": "IFFCO", "price": "270", "stock": "8"}).json()
    assert e["price"] == 270 and e["stock"] == 8 and e["photo_url"] == p["photo_url"]
    assert client.delete(f"/api/admin/products/{p['id']}").json()["ok"]
    assert all(x["id"] != p["id"] for x in client.get("/api/shop/products").json()["products"])
    assert client.get("/api/shop/products", params={"q": "urea"}).json()["products"] == []
    assert client.get("/api/admin/stats").json()["products"] >= 1


def test_chat_only_farmer_and_chosen_buyer(client):
    farmer = new_user(client, "Chat Farmer", "9404040401")
    buyer = new_user(client, "Chat Buyer", "9404040402")
    backup = new_user(client, "Chat Backup", "9404040403")
    lid = create_listing(client, farmer).json()["id"]
    client.post(f"/api/listings/{lid}/bids", json={"amount": 12}, params=backup)
    client.post(f"/api/listings/{lid}/bids", json={"amount": 14}, params=buyer)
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
    codes = [client.post(f"/api/listings/{lid}/bids", json={"amount": 10 + i}, params=b).status_code for i in range(8)]
    assert 429 in codes
