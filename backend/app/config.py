"""Central settings. Every value can be overridden from the environment / .env file."""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _int(name: str, default: int) -> int:
    return int(os.getenv(name, default))


def _float(name: str, default: float) -> float:
    return float(os.getenv(name, default))


APP_NAME = os.getenv("APP_NAME", "KrishiNexa")

DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{BASE_DIR / 'krishinexa.db'}")

UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", str(BASE_DIR / "uploads")))
if not UPLOAD_DIR.is_absolute():
    UPLOAD_DIR = (BASE_DIR / UPLOAD_DIR).resolve()
MAX_UPLOAD_MB = _int("MAX_UPLOAD_MB", 5)
ALLOWED_IMAGE_TYPES = {"jpeg": "jpg", "png": "png", "webp": "webp"}  # Pillow format -> file extension

# Bidding can last from 1 minute (handy for demos) up to 7 days.
MIN_AUCTION_MINUTES = _float("MIN_AUCTION_MINUTES", 1)
MAX_AUCTION_DAYS = _float("MAX_AUCTION_DAYS", 7)
# Grace so a farmer who picks "1 minute from now" is not rejected for the seconds spent submitting.
AUCTION_MIN_GRACE_SECONDS = 45

BID_RATE_LIMIT_COUNT = _int("BID_RATE_LIMIT_COUNT", 5)
BID_RATE_LIMIT_SECONDS = _int("BID_RATE_LIMIT_SECONDS", 10)

SELECTION_REMINDER_HOURS = _int("SELECTION_REMINDER_HOURS", 48)
MAX_BACKUPS = 2
MIN_BID_QUANTITY_KG = 1  # a bidder can ask for any amount from 1 kg up to the full listing

# Mock wallet and escrow (no real money). Money paid for a deal is held until the buyer confirms delivery or,
# if nobody complains, ESCROW_RELEASE_HOURS after payment (0.05 = 3 minutes, handy for demos).
WALLET_MAX_TXN = _float("WALLET_MAX_TXN", 1_000_000)       # one add or withdraw, in ₹
WALLET_MAX_BALANCE = _float("WALLET_MAX_BALANCE", 10_000_000)
ESCROW_RELEASE_HOURS = _float("ESCROW_RELEASE_HOURS", 48)
DISPUTE_REASONS = ["wrong_quantity", "poor_quality", "damaged", "not_delivered", "other"]
DISPUTE_MAX_PHOTOS = 3
DISPUTE_TEXT_MAX = 1000

# Login. Only @gmail.com addresses are accepted. Sessions last SESSION_DAYS; passwords are stored as hashes.
SESSION_DAYS = _int("SESSION_DAYS", 30)
PASSWORD_MIN_LENGTH = 8
LOGIN_RATE_LIMIT_COUNT = _int("LOGIN_RATE_LIMIT_COUNT", 10)
LOGIN_RATE_LIMIT_SECONDS = _int("LOGIN_RATE_LIMIT_SECONDS", 300)
# The Snowsight preview (and some proxies) drop the Authorization header. When this is on, the site also sends
# the session token as a ?session= URL parameter. Keep it off on a real server: URLs end up in logs.
SESSION_IN_URL = os.getenv("SESSION_IN_URL", "").lower() in ("1", "true", "yes")

# Voice assistant (Gemini Live). The key stays on the server; browsers get a short-lived, single-use token.
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_LIVE_MODEL = os.getenv("GEMINI_LIVE_MODEL", "gemini-3.8-live")
# Hosting: AUTO_SEED=true loads the demo data on startup when the database has no users yet (for hosts such as
# Render where nobody can run `python seed.py`). It never touches a database that already has users.
AUTO_SEED = os.getenv("AUTO_SEED", "").strip().lower() in ("1", "true", "yes")
GEMINI_VOICE = os.getenv("GEMINI_VOICE", "")  # optional prebuilt voice name, e.g. "Kore"; empty = model default
VOICE_SESSION_MINUTES = _int("VOICE_SESSION_MINUTES", 30)

# AgriMart and rewards
REWARD_PERCENT = 10  # discount of the coupon a farmer gets for each completed crop sale
PRODUCT_CATEGORIES = {"seeds": "Seeds", "fertilizers": "Fertilizers", "equipment": "Equipment"}
MAX_ORDER_QUANTITY = 99
MAX_PRODUCT_PRICE = 5_000_000  # ₹ (a mini tractor fits; typos like 1e9 do not)
CHAT_MESSAGE_MAX = 500
AUTO_CLOSE_INTERVAL_SECONDS = _int("AUTO_CLOSE_INTERVAL_SECONDS", 15)

# Live mandi prices: data.gov.in "Current Daily Price of Various Commodities from Various Markets (Mandi)".
DATA_GOV_API_KEY = os.getenv("DATA_GOV_API_KEY", "")
MANDI_RESOURCE_ID = os.getenv("MANDI_RESOURCE_ID", "9ef84268-d588-465a-a308-a864a43d0070")
# "Variety-wise Daily Market Prices Data of Commodity": prices by date, used for the 7-day history.
MANDI_HISTORY_RESOURCE_ID = os.getenv("MANDI_HISTORY_RESOURCE_ID", "35985678-0d79-46b4-9ed6-6f13308a1d24")
MANDI_STATE = os.getenv("MANDI_STATE", "Karnataka")
MANDI_CACHE_MINUTES = _int("MANDI_CACHE_MINUTES", 30)

CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",") if o.strip()]

FRONTEND_DIST = BASE_DIR.parent / "frontend" / "dist"

COMMON_CROPS = [
    "Tomato", "Onion", "Potato", "Rice", "Wheat", "Maize",
    "Chilli", "Cotton", "Sugarcane", "Groundnut", "Soybean", "Banana",
]
QUALITY_GRADES = ["High Quality", "Average Quality"]
