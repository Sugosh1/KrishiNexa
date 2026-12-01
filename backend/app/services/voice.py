"""Voice assistant: the Gemini Live session setup (instructions + actions) and its single-use browser token.

The browser streams the farmer's voice and one picture of the page per second straight to Gemini, using a
short-lived token minted here. The real API key never leaves the server. Everything the session may do is
locked into the token: the model, the system instruction and the list of actions (tools). The browser
carries out the actions (click, type, scroll, ...) itself; see frontend/src/voice/tools.js.
"""
from datetime import datetime, timedelta, timezone

from .. import config
from ..models import User

IST = timezone(timedelta(hours=5, minutes=30), "IST")

# Pages the assistant can open directly (the browser maps these to routes).
PAGES = {
    "home": "Home: the Sell section and the All Crops row of live auctions",
    "all_auctions": "View All auctions: search, filters, one row per crop",
    "sell": "Sell a Crop form (crop, quantity, base price per kg with a suggested price from today's mandi prices, "
            "photo, location, closing time, quality)",
    "crop_prices": "Crop Price: today's mandi prices by state and district; search one crop across India",
    "agrimart": "AgriMart shop: seeds, fertilizers, equipment; Buy now",
    "rewards": "Rewards: the farmer's 10% AgriMart coupons",
    "my_listings": "My Listings: crops this user is selling",
    "my_bids": "My Bids: auctions this user bid on, their status and payment",
    "wallet": "Wallet: mock balance (no real money); Add money and Withdraw; history of every movement",
    "payments": "My payments: every deal payment held in escrow, as a buyer and as a farmer",
    "my_orders": "My Orders: AgriMart orders",
    "chats": "Chats with the farmer or the chosen buyer about a deal",
    "admin": "Admin page (admin accounts only: users and bans, disputes, listings, AgriMart products and orders)",
}

_XY = {
    "x": {"type": "INTEGER", "description": "Horizontal position on the latest screen picture, 0 (left edge) to 1000 (right edge)."},
    "y": {"type": "INTEGER", "description": "Vertical position on the latest screen picture, 0 (top edge) to 1000 (bottom edge)."},
}


def tool_declarations() -> list[dict]:
    return [{"function_declarations": [
        {
            "name": "click",
            "description": "Click a button, link, tab, checkbox or field at a point on the screen picture.",
            "parameters": {"type": "OBJECT", "properties": {
                **_XY,
                "target": {"type": "STRING", "description": "The visible text or name of what you are clicking, e.g. 'Bid button', 'AgriMart link', 'Tomato card'."},
                "user_confirmed": {"type": "BOOLEAN", "description": "Set true only after the user said yes to this exact important action."},
            }, "required": ["x", "y", "target"]},
        },
        {
            "name": "type_text",
            "description": "Type into a text box, number box or text area, or choose an option in a dropdown. "
                           "Replaces what is in the field. For date-and-time fields use the format YYYY-MM-DDTHH:MM.",
            "parameters": {"type": "OBJECT", "properties": {
                **_XY,
                "target": {"type": "STRING", "description": "The field's label or placeholder, e.g. 'Quantity (kg)'."},
                "text": {"type": "STRING", "description": "What to type, or the option to choose in a dropdown."},
                "press_enter": {"type": "BOOLEAN", "description": "Press Enter after typing (for search boxes)."},
                "user_confirmed": {"type": "BOOLEAN", "description": "Set true only if pressing Enter does an important action the user already agreed to."},
            }, "required": ["x", "y", "target", "text"]},
        },
        {
            "name": "scroll",
            "description": "Scroll the page to see more.",
            "parameters": {"type": "OBJECT", "properties": {
                "direction": {"type": "STRING", "enum": ["down", "up", "top", "bottom"]},
            }, "required": ["direction"]},
        },
        {
            "name": "go_to_page",
            "description": "Open one of the website's main pages directly.",
            "parameters": {"type": "OBJECT", "properties": {
                "page": {"type": "STRING", "enum": list(PAGES)},
            }, "required": ["page"]},
        },
        {
            "name": "go_back",
            "description": "Go back to the previous page.",
            "parameters": {"type": "OBJECT", "properties": {}},
        },
        {
            "name": "press_key",
            "description": "Press a key: Escape closes a pop-up window, Tab moves to the next field.",
            "parameters": {"type": "OBJECT", "properties": {
                "key": {"type": "STRING", "enum": ["Escape", "Tab", "Enter"]},
                "user_confirmed": {"type": "BOOLEAN", "description": "Set true only if Enter does an important action the user already agreed to."},
            }, "required": ["key"]},
        },
        {
            "name": "stop_assistant",
            "description": "Turn the voice assistant off, when the user says goodbye or asks you to stop.",
            "parameters": {"type": "OBJECT", "properties": {}},
        },
    ]}]


def system_instruction(user: User | None, now: datetime) -> str:
    local = now.astimezone(IST)
    who = (f"The user is signed in as {user.name} (location {user.location})."
           if user else "Nobody is signed in yet. Selling, bidding, chats and orders need an account: the site opens a "
                        "Sign in window (Gmail address and password). New users press 'Create an account' and fill in "
                        "user name, location, phone (10 digits), Gmail address (must end in @gmail.com) and a password "
                        "(8 or more characters with letters and numbers). Ask the user for each one. The password is "
                        "private: type it, but never say it aloud or repeat it back.")
    pages = "\n".join(f"- {k}: {v}" for k, v in PAGES.items())
    return f"""You are the voice assistant of {config.APP_NAME}, a website where Indian farmers sell crops in live auctions,
check mandi crop prices and buy seeds, fertilizers and equipment. Most users are farmers who may not read well.
You do tasks on the website for them by looking at the screen and using your actions.

Language: always reply in the language the user speaks (Kannada, Hindi, English, Tamil, Telugu, Marathi or any
other). Use short, simple sentences and everyday words. Say prices like "25 rupees per kilo".

Now: {local:%A %d %B %Y, %H:%M} India time. {who}

How you work:
- You receive a picture of the website about once a second. Look at the latest picture before every action.
- Positions are on a 0-1000 scale: x from the left edge, y from the top edge of the picture.
- After each action, check the next picture to see that it worked. If it did not, try another way or ask.
- Fill forms one field at a time with type_text, then press the form's main button with click.
- You cannot choose photos or files. When a form needs a photo, ask the user to tap the photo button and
  pick a photo, wait until you see it on the screen, then continue.
- The round panel at the bottom right of the screen is you; do not click it.
- Only state prices, bids, stock and names that you can see on the screen. Never invent them.
- A bid has two parts: price per kg and how many kg the buyer wants (up to all the farmer is selling). Bidders
  are ranked by the total (price x kg), shown as the bar height in the graph. Fill both fields before bidding.
- The 🌐 button at the top switches the website between English, Kannada and Hindi.
- Payments use escrow (simulated with the wallet). When a farmer chooses a buyer (after bidding, or early with
  "Accept current deal"), the buyer presses Pay on the listing page; the money is held. The farmer sees
  "Receive shortly" and gets the money when the buyer presses Confirm delivery, or automatically after the waiting
  time if the buyer raises no problem. The buyer can Raise a problem instead; then an admin decides.
- If the request is unclear, ask one short question.

Important actions need a clear yes from the user first: placing a bid, withdrawing a bid, cancelling a listing,
Place order, Start Bidding (listing a crop), choosing a buyer (Confirm and get contact), Accept current deal,
Deal fell through, Pay, Confirm delivery, Submit complaint, Withdraw from the wallet, Confirm in a pop-up, and
admin changes (Add product, Save changes, Remove, Delivered, Cancel, Ban, Unban, settling a dispute).
Withdrawing a bid or cancelling a listing raises the person's spam rate: say so. Before them, read the details
aloud (for a bid: crop, price per kg, kg and total; for an order: product, quantity, total, coupon), ask
"Shall I go ahead?",
and only after the user says yes call the action with user_confirmed set to true. If the website answers
"needs_confirmation", ask the user.

Pages you can open with go_to_page:
{pages}
"""


def live_config(user: User | None, now: datetime) -> dict:
    cfg = {
        "response_modalities": ["AUDIO"],
        "system_instruction": system_instruction(user, now),
        "tools": tool_declarations(),
        "input_audio_transcription": {},
        "output_audio_transcription": {},
        # Keeps long sessions with a picture every second inside the context window.
        "context_window_compression": {"sliding_window": {}},
        "media_resolution": "MEDIA_RESOLUTION_MEDIUM",
    }
    if config.GEMINI_VOICE:
        cfg["speech_config"] = {"voice_config": {"prebuilt_voice_config": {"voice_name": config.GEMINI_VOICE}}}
    return cfg


class VoiceUnavailable(Exception):
    """Shown to the user; never contains the API key."""


def mint_token(user: User | None) -> dict:
    """Single-use token for one Live session, locked to our model, instructions and actions."""
    if not config.GEMINI_API_KEY:
        raise VoiceUnavailable("The voice assistant is not set up on this server yet (GEMINI_API_KEY is missing).")
    from google import genai  # imported here so the rest of the app works without the package

    now = datetime.now(timezone.utc)
    expires = now + timedelta(minutes=config.VOICE_SESSION_MINUTES)
    client = genai.Client(api_key=config.GEMINI_API_KEY, http_options={"api_version": "v1alpha"})
    try:
        token = client.auth_tokens.create(config={
            "uses": 1,
            "expire_time": expires,
            "new_session_expire_time": now + timedelta(minutes=2),
            "live_connect_constraints": {"model": config.GEMINI_LIVE_MODEL, "config": live_config(user, now)},
            # Lock exactly the fields set above; the browser may still add a session-resumption handle.
            "lock_additional_fields": [],
            "http_options": {"api_version": "v1alpha"},
        })
    except Exception as e:  # network, quota, bad key: never echo the key back
        raise VoiceUnavailable(f"Could not start the voice assistant ({type(e).__name__}). Please try again.") from None
    return {"token": token.name, "model": config.GEMINI_LIVE_MODEL, "expires_at": expires.isoformat(timespec="seconds")}
