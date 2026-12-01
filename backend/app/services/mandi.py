"""Mandi (market) prices for the Crop Price page.

Sources (data.gov.in, Agmarknet; prices in rupees per quintal = 100 kg):
  * "Current Daily Price of Various Commodities from Various Markets (Mandi)"  -> today's prices
  * "Variety-wise Daily Market Prices Data of Commodity"                       -> prices by date (history)

Everything here works on plain "records" (state, district, market, commodity, variety, grade,
min/max/modal price, arrival date). Records come from the live API when it can be reached; otherwise
from a deterministic SAMPLE generator. Both go through the same calculations, and every response says
which source was used (`source: "live" | "sample"`), so sample numbers are always labelled.
"""
import json
import logging
import math
import random
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from statistics import mean

from .. import config

log = logging.getLogger("krishinexa.mandi")

API_URL = "https://api.data.gov.in/resource/{resource}"
PAGE_SIZE = 1000
IST = timezone(timedelta(hours=5, minutes=30), "IST")  # India has no daylight saving
HISTORY_DAYS = 7
GOOD_GRADE = "FAQ"  # Fair Average Quality


class LiveUnavailable(Exception):
    """The government API could not be used; the message is shown to the user (never contains the key)."""


class _BadFilter(LiveUnavailable):
    """HTTP 400: usually a filter field name the dataset does not know."""


# ---------------------------------------------------------------- small helpers

def _num(v) -> float | None:
    try:
        return float(str(v).replace(",", ""))
    except (TypeError, ValueError):
        return None


def _norm(r: dict) -> dict | None:
    """Make a record from either dataset look the same (their field names differ in case)."""
    r = {str(k).lower(): v for k, v in r.items()}
    modal = _num(r.get("modal_price"))
    if modal is None or modal <= 0:
        return None
    s = lambda k: str(r.get(k) or "").strip()  # noqa: E731
    return {
        "state": s("state"), "district": s("district") or "Unknown", "market": s("market"),
        "commodity": s("commodity"), "variety": s("variety"), "grade": s("grade"),
        "min_price": _num(r.get("min_price")), "max_price": _num(r.get("max_price")), "modal_price": modal,
        "arrival_date": s("arrival_date"),
    }


def today_ist() -> date:
    return datetime.now(IST).date()


def _week() -> list[date]:
    t = today_ist()
    return [t - timedelta(days=i) for i in range(HISTORY_DAYS - 1, -1, -1)]


def _dmy(d: date) -> str:
    return d.strftime("%d/%m/%Y")


def _parse_day(value: str) -> date | None:
    """Arrival dates come as 30/11/2026, 2026-11-30, 30-11-2026 or with a time; None if unknown."""
    value = (value or "").strip()[:10]
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            pass
    return None


_cache_lock = threading.Lock()
_cache: dict[str, tuple[float, object]] = {}


def clear_cache():
    with _cache_lock:
        _cache.clear()


# ---------------------------------------------------------------- live API

def _get(resource: str, filters: dict, max_pages: int) -> list[dict]:
    if not config.DATA_GOV_API_KEY:
        raise LiveUnavailable("No data.gov.in API key is set on the server (DATA_GOV_API_KEY).")
    out: list[dict] = []
    for page in range(max_pages):
        params = {"api-key": config.DATA_GOV_API_KEY, "format": "json", "limit": PAGE_SIZE, "offset": page * PAGE_SIZE}
        params.update({f"filters[{k}]": v for k, v in filters.items()})
        url = API_URL.format(resource=resource) + "?" + urllib.parse.urlencode(params)
        req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "KrishiNexa/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                body = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            # Never include the URL in messages or logs: it contains the API key.
            if e.code == 400:
                raise _BadFilter("The government website rejected the request (HTTP 400).") from None
            raise LiveUnavailable(f"The government website could not be reached from this server (HTTP {e.code}).") from None
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as e:
            raise LiveUnavailable(f"The government website could not be reached from this server ({type(e).__name__}).") from None
        batch = body.get("records") or []
        out.extend(batch)
        total = _num(body.get("total")) or 0
        if len(batch) < PAGE_SIZE or len(out) >= total:
            break
    return [n for n in (_norm(r) for r in out) if n]


def _keep(records: list[dict], state: str | None = None, crop: str | None = None, d: date | None = None) -> list[dict]:
    """Filter again locally, so a filter the API ignored can never mix in other states, crops or days."""
    def ok(r):
        if state and r["state"].lower() != state.lower():
            return False
        if crop and r["commodity"].lower() != crop.lower():
            return False
        if d and _parse_day(r["arrival_date"]) not in (None, d):
            return False
        return True
    return [r for r in records if ok(r)]


def _live_current_all() -> list[dict]:
    """Every mandi report published today (all states). The state list is taken from this data, so the
    names always match the government spelling."""
    return _keep(_get(config.MANDI_RESOURCE_ID, {}, 20))


def _live_current_crop(crop: str) -> list[dict]:
    return _keep(_get(config.MANDI_RESOURCE_ID, {"commodity": crop}, 5), crop=crop)


def _live_history(state: str | None, crop: str | None, d: date, max_pages: int) -> list[dict]:
    """Prices for one day. The history dataset documents capitalised field names (State, Commodity,
    Arrival_Date); lower-case names are tried if the API rejects those."""
    variants = [("State", "Commodity", "Arrival_Date"), ("state", "commodity", "arrival_date")]
    for i, (fs, fc, fd) in enumerate(variants):
        filters = {fd: _dmy(d)}
        if state:
            filters[fs] = state
        if crop:
            filters[fc] = crop
        try:
            return _keep(_get(config.MANDI_HISTORY_RESOURCE_ID, filters, max_pages), state=state, crop=crop, d=d)
        except _BadFilter:
            if i == len(variants) - 1:
                raise
    return []


# ---------------------------------------------------------------- sample data (clearly labelled)

SAMPLE_MARKETS = {
    "Karnataka": {"Bengaluru": ["Binny Mill (F&V)"], "Kolar": ["Kolar"], "Mysuru": ["Mysore (Bandipalya)"],
                  "Belagavi": ["Belgaum"], "Mandya": ["Mandya"], "Hassan": ["Hassan"], "Dharwad": ["Hubli (Amaragol)"]},
    "Maharashtra": {"Nashik": ["Lasalgaon", "Pimpalgaon"], "Pune": ["Pune"], "Nagpur": ["Nagpur"]},
    "Andhra Pradesh": {"Kurnool": ["Kurnool"], "Chittoor": ["Madanapalli"]},
    "Tamil Nadu": {"Coimbatore": ["Coimbatore"], "Madurai": ["Madurai"]},
    "Telangana": {"Hyderabad": ["Bowenpally"], "Warangal": ["Warangal"]},
    "Madhya Pradesh": {"Indore": ["Indore"], "Bhopal": ["Bhopal"]},
    "Uttar Pradesh": {"Agra": ["Agra"], "Lucknow": ["Lucknow"]},
    "Gujarat": {"Ahmedabad": ["Ahmedabad"], "Rajkot": ["Rajkot"]},
}
SAMPLE_CROPS = {  # commodity -> (typical modal ₹/quintal, varieties)
    "Tomato": (1500, ["Hybrid", "Local"]), "Onion": (2200, ["Big", "Local"]), "Potato": (1800, ["Local", "Jyoti"]),
    "Banana": (3500, ["Yelakki", "Robusta"]), "Green Chilli": (2800, ["Local"]), "Cabbage": (900, ["Local"]),
    "Carrot": (2200, ["Local"]), "Beans": (3000, ["Local"]), "Brinjal": (1800, ["Local"]),
    "Cauliflower": (1600, ["Local"]), "Maize": (2150, ["Hybrid", "Local"]), "Paddy(Dhan)(Common)": (2250, ["Common"]),
    "Wheat": (2700, ["Local"]), "Groundnut": (5900, ["Bold"]), "Cotton": (7200, ["DCH"]), "Soyabean": (4400, ["Yellow"]),
    "Coconut": (1300, ["Big"]), "Garlic": (9000, ["Desi"]), "Ginger(Green)": (3200, ["Local"]), "Dry Chillies": (22000, ["Byadgi"]),
}


def _rng(*parts) -> random.Random:
    return random.Random(zlib.crc32("|".join(map(str, parts)).encode()))


def _sample_records(d: date, state: str | None = None, crop: str | None = None) -> list[dict]:
    """Deterministic example prices for one day (same inputs always give the same numbers)."""
    out = []
    for st, districts in SAMPLE_MARKETS.items():
        if state and st.lower() != state.lower():
            continue
        for district, markets in districts.items():
            for market in markets:
                for commodity, (base, varieties) in SAMPLE_CROPS.items():
                    if crop and commodity.lower() != crop.lower():
                        continue
                    if _rng("trades", market, commodity).random() > 0.7:  # not every mandi trades every crop
                        continue
                    if _rng("day", market, commodity, d).random() > 0.85:  # some days no report
                        continue
                    level = base * _rng("level", st, market, commodity).uniform(0.8, 1.25)
                    # smooth ups and downs over a few weeks, different for each crop
                    day_index = (d - date(2026, 1, 1)).days
                    t = _rng("trend", commodity)
                    trend = 1 + t.uniform(0.04, 0.12) * math.sin(day_index / t.uniform(5, 11) + t.uniform(0, 6.3))
                    modal = round(level * trend * _rng("noise", market, commodity, d).uniform(0.96, 1.04))
                    variety = varieties[_rng("var", market, commodity).randrange(len(varieties))]
                    grade = GOOD_GRADE if _rng("grade", market, commodity, d).random() < 0.75 else "Non-FAQ"
                    out.append({"state": st, "district": district, "market": market, "commodity": commodity,
                                "variety": variety, "grade": grade, "min_price": round(modal * 0.85),
                                "max_price": round(modal * 1.12), "modal_price": modal, "arrival_date": _dmy(d)})
    return out


# ---------------------------------------------------------------- fetch with fallback

def _records(kind: str, live_fn, sample_fn, ttl: float):
    """(records, source, reason). Live data is cached for `ttl`; a failure is cached for 2 minutes."""
    def load():
        try:
            return live_fn(), "live", None
        except LiveUnavailable as e:
            log.warning("Live mandi prices unavailable (%s): %s", kind, e)
            return None, "sample", str(e)
    if config.DATA_GOV_API_KEY:
        with _cache_lock:
            hit = _cache.get(f"live:{kind}")
        if hit and hit[0] > time.time():
            recs, source, reason = hit[1]
        else:
            recs, source, reason = load()
            with _cache_lock:  # failures are retried after 2 minutes
                _cache[f"live:{kind}"] = (time.time() + (ttl if recs is not None else 120), (recs, source, reason))
    else:
        recs, source, reason = None, "sample", None
    if recs is None:
        if reason is None:
            reason = "No data.gov.in API key is set on the server (DATA_GOV_API_KEY)."
        return sample_fn(), "sample", reason
    return recs, source, reason


def _meta(source: str, reason: str | None) -> dict:
    return {"source": source, "reason": reason if source == "sample" else None, "fetched_at": int(time.time())}


def canonical_crop(name: str) -> str:
    """Match what the user typed to a commodity name the data uses ("tomato" -> "Tomato")."""
    name = " ".join(name.split())
    for known in list(SAMPLE_CROPS) + known_commodities():
        if known.lower() == name.lower():
            return known
    return name[:1].upper() + name[1:]


_known: set[str] = set()


def known_commodities() -> list[str]:
    return sorted(_known)


def _remember(records: list[dict]):
    _known.update(r["commodity"] for r in records if r["commodity"])


# ---------------------------------------------------------------- 1. state prices by district (default view)

def _by_district(records: list[dict]) -> list[dict]:
    districts: dict[str, list[dict]] = defaultdict(list)
    for r in records:
        districts[r["district"]].append({k: r[k] for k in ("commodity", "variety", "grade", "market", "min_price",
                                                            "max_price", "modal_price", "arrival_date")})
    return [{"district": d, "crops": sorted(rows, key=lambda c: (c["commodity"].lower(), c["market"].lower(), c["variety"].lower()))}
            for d, rows in sorted(districts.items(), key=lambda kv: kv[0].lower())]


class UnknownState(ValueError):
    pass


def _current_all():
    recs, source, reason = _records("all", _live_current_all, lambda: _sample_records(today_ist()),
                                    config.MANDI_CACHE_MINUTES * 60)
    _remember(recs)
    return recs, source, reason


def get_prices(state: str | None = None) -> dict:
    """Today's prices in one state, by district. `states` lists every state with prices today;
    without a choice the home state (Karnataka) is shown."""
    recs, source, reason = _current_all()
    states = sorted({r["state"] for r in recs if r["state"]}, key=str.lower)
    by_lower = {s.lower(): s for s in states}
    if state:
        if state.lower() not in by_lower:
            raise UnknownState(state)
        chosen = by_lower[state.lower()]
    else:
        chosen = by_lower.get(config.MANDI_STATE.lower(), states[0] if states else config.MANDI_STATE)
    rows = [r for r in recs if r["state"] == chosen]
    return {**_meta(source, reason), "state": chosen, "states": states, "districts": _by_district(rows)}


# ---------------------------------------------------------------- 2. one crop across India

def _avg(values):
    values = [v for v in values if v is not None]
    return round(mean(values), 2) if values else None


def history(crop: str, state: str | None = None, district: str | None = None, market: str | None = None) -> dict:
    """Last 7 days of modal prices: the India average, and (optionally) one mandi."""
    crop = canonical_crop(crop)
    days, source, reason = [], "live", None
    for d in _week():
        ttl = config.MANDI_CACHE_MINUTES * 60 if d == today_ist() else 6 * 3600
        recs, src, why = _records(f"hist:{crop.lower()}:{d}", lambda d=d: _live_history(None, crop, d, 3),
                                  lambda d=d: _sample_records(d, crop=crop), ttl)
        if src == "sample":
            source, reason = "sample", why
        mine = [r for r in recs if market and r["market"].lower() == market.lower()
                and (not district or r["district"].lower() == district.lower())
                and (not state or r["state"].lower() == state.lower())]
        days.append({"date": d.isoformat(), "india_avg": _avg(r["modal_price"] for r in recs),
                     "market_price": _avg(r["modal_price"] for r in mine) if market else None, "reports": len(recs)})

    def change(key):
        vals = [x[key] for x in days if x[key] is not None]
        return round((vals[-1] - vals[0]) / vals[0] * 100, 1) if len(vals) >= 2 and vals[0] else None

    week_avg = _avg(x["india_avg"] for x in days)
    return {**_meta(source, reason), "crop": crop, "state": state, "district": district, "market": market,
            "days": days, "india_change_pct": change("india_avg"), "market_change_pct": change("market_price"),
            "week_avg_india": week_avg}


def search(crop: str) -> dict:
    crop = canonical_crop(crop)
    recs, source, reason = _records(f"crop:{crop.lower()}", lambda: _live_current_crop(crop),
                                    lambda: _sample_records(today_ist(), crop=crop), config.MANDI_CACHE_MINUTES * 60)
    if source == "sample" and crop not in SAMPLE_CROPS:
        recs = []
    _remember(recs)

    states: dict[str, dict[str, list]] = defaultdict(lambda: defaultdict(list))
    for r in recs:
        states[r["state"]][r["district"]].append(r)
    state_rows = []
    for st, dists in sorted(states.items(), key=lambda kv: kv[0].lower()):
        rows = [r for rs in dists.values() for r in rs]
        state_rows.append({
            "state": st, "avg_price": _avg(r["modal_price"] for r in rows), "markets": len({r["market"] for r in rows}),
            "districts": [{"district": d, "rows": sorted(rs, key=lambda r: (r["market"].lower(), r["variety"].lower()))}
                          for d, rs in sorted(dists.items(), key=lambda kv: kv[0].lower())],
        })

    return {
        **_meta(source, reason), "crop": crop,
        "summary": {"markets": len({(r["state"], r["market"]) for r in recs}), "states": len(states)},
        "states": state_rows,
    }


def commodity_names() -> dict:
    """Names for the search box suggestions."""
    get_prices()  # makes sure today's state commodities are known
    names = sorted(set(known_commodities()) | set(SAMPLE_CROPS), key=str.lower)
    return {"commodities": names}


# ---------------------------------------------------------------- 3. suggested base price for the Sell form

# Sell-form crop names that Agmarknet reports under other commodity names.
CROP_COMMODITIES = {
    "Rice": ["Rice", "Paddy(Dhan)(Common)"],
    "Chilli": ["Green Chilli"],  # dry chillies cost ~10x more; averaging both would mislead
    "Soybean": ["Soyabean"],
    "Ginger": ["Ginger(Green)"],
}


INDIAN_STATES = [
    "Andaman and Nicobar", "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chandigarh", "Chhattisgarh",
    "Chattisgarh", "Dadra and Nagar Haveli", "Daman and Diu", "Delhi", "Goa", "Gujarat", "Haryana",
    "Himachal Pradesh", "Jammu and Kashmir", "Jharkhand", "Karnataka", "Kerala", "Ladakh", "Lakshadweep",
    "Madhya Pradesh", "Maharashtra", "Manipur", "Meghalaya", "Mizoram", "Nagaland", "Odisha", "Puducherry",
    "Punjab", "Rajasthan", "Sikkim", "Tamil Nadu", "Telangana", "Tripura", "Uttar Pradesh", "Uttarakhand",
    "West Bengal",
]


def state_in(location: str, states: list[str]) -> str | None:
    """'Gokak, Belagavi, Karnataka' -> 'Karnataka' (the longest state name found in the text)."""
    text = f" {(location or '').lower()} "
    found = [s for s in states if s.lower() in text]
    return max(found, key=len) if found else None


def suggest_price(crop: str, location: str = "") -> dict:
    """Average of today's modal prices for the crop across every mandi in the farmer's state, in ₹ per kg.
    If no mandi in that state reported the crop today, the India average is used instead."""
    recs, source, reason = _current_all()
    states = sorted({r["state"] for r in recs if r["state"]}, key=str.lower)
    state = state_in(location, states) or state_in(location, INDIAN_STATES) or config.MANDI_STATE
    crop = canonical_crop(crop)
    names = {n.lower() for n in CROP_COMMODITIES.get(crop, [crop])}
    rows = [r for r in recs if r["commodity"].lower() in names and r["modal_price"] is not None]
    scope = "state"
    mine = [r for r in rows if r["state"].lower() == state.lower()]
    if not mine:
        mine, scope = rows, "india"
    out = {**_meta(source, reason), "crop": crop, "state": state, "scope": scope, "available": bool(mine)}
    if not mine:
        return out
    per_kg = [r["modal_price"] / 100 for r in mine]
    return {**out, "price_per_kg": round(mean(per_kg), 2), "min_per_kg": round(min(per_kg), 2),
            "max_per_kg": round(max(per_kg), 2), "markets": len({(r["state"], r["market"]) for r in mine}),
            "date": max((r["arrival_date"] for r in mine), key=lambda d: _parse_day(d) or date.min)}
