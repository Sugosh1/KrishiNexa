# KrishiNexa

A prototype marketplace where farmers **auction their crops with live bidding** and buyers **bid in real time**.

> **No passwords.** The first time someone sells a crop or places a bid, the site asks for their **name, phone and location**. The **name is their user name** and must be unique (a taken name is refused when creating a user). Existing users **Sign in** with their user name only and **Sign out** from the top bar. Each browser tab can be signed in as a different user, so several users can be tested side by side. Everything (listings, bids, notifications) is stored under the user name. This is a prototype; privacy and access control will be added later. All seed data is fake.

The site name is set in one place: `frontend/src/config.js → APP_NAME`.

---

## Features

| Area | What you get |
|---|---|
| **Your details** | Asked once, at the first sale or bid: name (= user name, unique, upper/lower case ignored), phone (exactly 10 digits), location. Taken names are refused. |
| **Sign in / Sign out** | **Sign in** (top bar, when nobody is signed in): type an existing user name. **Sign out**: top-bar button (in the name menu on phones). Each tab has its own user; a new tab starts as the last user signed in. After switching, every page reloads that user's data. |
| **Back button** | "← Back" at the top of every page except Home: goes to the previous page, or Home if there is none. |
| **Sell Your Crop** | Sidebar link opens the form directly. Crop (list + "Other"), quantity, base ₹/kg, photo (jpg/png/webp ≤ 5 MB, preview), location, closing time (**anything from 1 minute to 7 days** — pick 1–2 minutes ahead for a quick demo), optional quality grade. **Start Bidding** → asks for your details the first time → opens the live view. Placeholder for a future "AI suggested price". |
| **Live bar graph** | One bar per bidder, in order of first bid; a bidder's bar grows when they bid again; the top bar is gold with a 👑 and a dashed line; tooltip shows name, bid and time; names tilt when bars are narrow; bid history below. Updates instantly over WebSocket, or every 4 s if WebSockets are blocked (as in some previews). |
| **Bidding** | Button **Bid**. The amount must beat the top bid by ₹1/kg (or be at least the base price), checked before anything else and again on the server, including when two bids arrive at once ("Someone just bid higher…"). Rate-limited. Closed after the closing time. "You are the highest bidder / You have been outbid". Sellers cannot bid on their own crop. |
| **After closing** | Listings close automatically. The farmer is notified, picks a **primary** buyer (gets their name, phone, location) and up to **2 backups** (notified "You are next in line…"). **Deal Declined** promotes Backup #1. **Completed** marks it sold. No bids → **Relist** (prefilled) or **Close**. Reminder after 48 h. |
| **Live Auctions** | Home shows only the **All Crops** row with a **View All** button. The View All page has search and filters (crop, location, quality, ending in 24 h) and then **one row per crop** (Tomato, Onion, Potato, Banana, …) for the matching listings. |
| **My Listings / My Bids** | For the user signed in on this tab. Bid status: leading, outbid, won, backup, lost, awaiting seller. |
| **Notifications** | Bell with unread count (in-site only). Includes **"You are no longer the top bidder"** (with the new top bid) the moment someone outbids you; raising your own bid sends nothing. |
| **Chat** | Chat icon in the top bar (with unread count) opens **Chats**. A chat opens between the farmer and the **buyer they chose**: "Chat with …" in the farmer's deal panel, "Chat with the farmer" on the buyer's listing page and in My Bids. Backups cannot chat until promoted; if a deal is declined that chat stays readable but closed. New messages appear within ~3 s (no refresh). Enter sends, Shift+Enter makes a new line; up to 500 characters. |
| **Admin** | **Admin** button in the top bar opens the admin page directly (no password for now). **Users** tab: every user's name, phone, location, label (Farmer / Bidder / Both / Registered only), number of listings and bids, joined date, with search and a label filter. **Overview** tab: stats (incl. products, orders, coupons). **Listings** tab: all listings. **AgriMart products** tab: add a product (name, category Seeds / Fertilizers / Equipment, brand, price, stock, photo), edit it (incl. a new photo) or remove it. **AgriMart orders** tab: every order with buyer name and phone, product, quantity, total, coupon and address; mark **Delivered** or **Cancel** (gives back stock and coupon). |
| **Crop Price** | Sidebar → **Crop Price** (government data from data.gov.in / Agmarknet). **Default view:** choose any **State** (Karnataka first); its prices are shown **district by district**, one simple table per district (Crop, Mandi, ₹ per kg, ₹ per quintal), with a **District** filter. The state list comes from today's data, so names match the government spelling. **Search** any crop (with suggestions): today's price in every state, one table per state (Mandi, District, ₹ per kg, ₹ per quintal), with a **State** filter. Variety is shown only when a mandi reports the same crop more than once. **Click any row** for a **7-day history** chart and table: that mandi vs. the all-India average. If the server cannot reach `api.data.gov.in` (or no key is set), every view shows **Sample data, not live** with example numbers, and switches to real data by itself once reachable. |
| **Voice assistant** | **Speak** button (bottom right, every page). The farmer talks in any language (Kannada, Hindi, English, Tamil, Telugu, …); **Gemini 3.8 Live** answers by voice, sees this tab about once a second and does the task on the website: opens pages, clicks buttons, types into forms, chooses dropdown options, scrolls, goes back. On computers it uses **screen sharing of this tab** (the browser asks; pick "This tab"). Phones cannot share the screen, so there the site sends its own picture of the page instead (no prompt). Each click snaps to the nearest real button/field, preferring the one whose name matches what Gemini said, and is shown with a ring and outline. **Important actions need a spoken yes:** placing a bid, Place order, Start Bidding, choosing a buyer, Deal Declined, Mark deal as Completed, pop-up Confirm and admin changes (these buttons carry `data-confirm`; the action is refused unless Gemini passes `user_confirmed`). It cannot pick photos for you (it asks you to tap the photo button). Captions of what you and the assistant said are shown in the panel. |
| **AgriMart** | Sidebar → **AgriMart**: 43 sample products with real photos (15 seeds, 12 fertilizers, 16 equipment) with category tabs and search. **Buy now** on a product: quantity, delivery address (pre-filled), optional reward coupon, total; **cash on delivery** (no online payment). Stock goes down; "Only N left" / "Out of stock". **My Orders** (name menu) lists your orders and their status. "Add product (Admin)" opens the admin product form. |
| **Rewards** | Sidebar → **Rewards**. Each time a farmer presses **Mark deal as Completed**, they get one **10% AgriMart coupon** (code like `KN10-ABC234`) and a notification. One coupon = 10% off one order; it never expires; it is used up by that order (given back if the admin cancels the order). Only the farmer (seller) earns it. |

Labels (Farmer, Bidder, Both, Registered only) are computed from listings and bids, never stored.

---

## How it identifies people (and why bidding failed before)

Every request from the site carries the user name as a URL parameter, e.g. `POST /api/listings/5/bids?user=Kiran%20Rao`. An earlier version sent a hidden `Authorization` header instead; the Snowsight preview drops that header, so every bid was refused. URL parameters pass through such proxies.

---

## Folder structure

```
krishinexa/
├── backend/
│   ├── app/
│   │   ├── main.py          # app, background auto-close job, serves frontend/dist
│   │   ├── config.py        # settings (env-overridable)
│   │   ├── models.py        # users, listings, bids, selections, notifications
│   │   ├── auth.py          # find the acting user from ?user=<name>
│   │   ├── routers/         # users, listings & bids, selections, notifications, prices, shop, rewards, chats, voice, admin
│   │   ├── services/        # listing helpers + auto-close, labels, mandi prices, shop, rewards, voice (Gemini token), pricing (AI hook)
│   │   ├── storage.py       # image upload checks + local storage
│   │   └── realtime.py      # WebSocket rooms
│   ├── seed.py              # resets the database and loads demo data
│   ├── seed_assets/crops/   # real crop-stack photos (credits in CREDITS.md)
│   ├── seed_assets/products/ # 43 sample AgriMart products with real photos (sources in CREDITS.md)
│   ├── schema.sql           # reference schema (PostgreSQL)
│   ├── tests/test_api.py
│   ├── requirements.txt
│   └── .env.example
└── frontend/
    └── src/
        ├── config.js        # APP_NAME, sidebar items
        ├── i18n/en.js       # all UI text (add kn.js / hi.js later)
        ├── api.js           # adds ?user=<name> to every request
        ├── context/IdentityContext.jsx
        ├── components/      # Header, Sidebar, VoiceAgent, ChatButton, BuyNowModal, BidGraph, BidPanel, SelectionPanel, …
        ├── voice/           # voice assistant: audio.js (mic + playback), screen.js (tab share / page pictures), tools.js (actions)
        └── pages/           # Home, SellCrop, ListingPage, AllAuctions, CropPrice, AgriMart, Rewards, Chats, MyListings, MyBids, MyOrders, Admin
```

---

## Setup and run

Requirements: **Python 3.11+** and **Node 18+**.

```bash
# backend
cd backend
python -m venv .venv && source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
python seed.py                                        # creates krishinexa.db with demo data (re-run to reset)

# frontend (build once)
cd ../frontend
npm install
npm run build

# run everything on one port
cd ../backend
uvicorn app.main:app --host 0.0.0.0 --port 8000      # open http://localhost:8000
```

For frontend development with hot reload: run the backend on port 8001 (`uvicorn app.main:app --reload --port 8001`) and `npm run dev` in `frontend/` (http://localhost:5173).

API docs: http://localhost:8000/docs · Tests: `cd backend && pytest -q`

> Stop the server before running `seed.py`, then start it again.

---

## Demo data

Demo users (their names are taken, so new visitors must choose other names):

| Name | Phone | Has |
|---|---|---|
| Ramesh Gowda | 9000000001 | Closed Tomato waiting for a buyer choice, Potato closed > 48 h (reminder), Onion closed with no bids (Relist/Close), live listings, and bids |
| Lakshmi Devi | 9000000002 | Onion deal in progress (primary + 2 backups), chat with buyer Anil Sharma |
| Suresh Patil | 9000000003 | A sold Banana listing, so a 10% AgriMart coupon (`KN10-DEMO7Q`) and a chat with buyer Ravi Kumar |
| Anil Sharma, Ravi Kumar, Ravi Shankar, Priya Nair | 9000000004–7 | Bids on many listings |
| Mohan Das | 9000000008 | Nothing yet (Registered only) |

To see a seed user's screens, press **Sign in** and type their name (e.g. `Ramesh Gowda`). Open another tab and sign in as someone else (e.g. `Priya Nair`) to test both at once.

**Crop photos:** real photos of crop stacks and crates from the Fruits-360 "multiple fruits" collection (CC BY-SA 4.0); see `backend/seed_assets/crops/CREDITS.md`. Good free stack photos were found only for **Tomato, Onion, Potato and Banana**, so the demo listings use those crops. People who list crops upload their own photo.

---

## How to test

0. **Switch users:** **Sign in** as `Ramesh Gowda` → My Listings shows his listings. Open a second tab, **Sign out**, **Sign in** as `Priya Nair` → My Bids shows her bids, while the first tab stays Ramesh. Bid on the same listing from both tabs: each shows its own "highest bidder / outbid" status.
1. **Bid as a new visitor:** open a listing, type an amount, press **Bid** → "Your details" → try the name `ravi kumar` (taken, refused) → use a new name → bid placed, name shown in the top bar. Bid again: no form. A too-low amount shows a message straight away.
2. **Live updates:** open the same listing in a second browser with another name and bid; the first browser switches to "You have been outbid" by itself.
3. **Sell:** **Sell a Crop** → fill the form → **Start Bidding** → details (first time) → live view. It appears in **My Listings**.
4. **Close and choose a buyer:** wait for the closing time (or shorten it in the database), open the listing as the seller → choose primary + backups → contact shown for the primary → **Deal Declined** promotes the backup → **Completed** marks it sold. Bidders get notifications.
5. **Admin:** press **Admin** in the top bar → Users tab lists everyone with their details; filter by label; Overview and Listings tabs.
6. **AgriMart and Rewards:** sign in as `Suresh Patil` (he has a coupon from his banana sale) → sidebar → **Rewards** shows it → **AgriMart** → Buy now on any product → pick the coupon → 10% off → **Place order** → My Orders. As admin: **Admin → AgriMart products** to add/edit/remove, **AgriMart orders** to mark Delivered. To earn a new coupon, complete a deal (step 4).
7. **1-minute auction:** Sell a Crop with the closing time 1–2 minutes ahead, bid on it from another tab (signed in as someone else), wait: the seller's page switches to "Choose your buyer" by itself and the bell shows "Bidding closed". Choose the buyer to see their name and phone.
8. **Crop Price:** sidebar → Crop Price → search `onion` → one table per state → click a row for the 7-day chart. Clear the search and pick another state from the **State** menu. Live data needs the server to reach `api.data.gov.in` with `DATA_GOV_API_KEY` set; otherwise sample data is clearly labelled.
9. **Outbid notice:** bid on a listing in one tab, bid higher in another tab as someone else → the first user's bell shows "You are no longer the top bidder".
10. **Chat:** sign in as `Lakshmi Devi` → chat icon → conversation with Anil Sharma about her onion deal; open another tab as `Anil Sharma` and reply. Or choose a buyer for a closed listing and press **Chat with …**.
11. **Voice assistant** (needs `GEMINI_API_KEY`, a microphone, Chrome or Edge, and internet; it does not work inside the Snowsight preview): press **Speak** → allow the microphone → on a computer choose **This tab** to share → say e.g. "Show me onion prices in Kolar", "Go to AgriMart and buy two bags of Bharat Urea" (it reads the order back and waits for "yes"), or "Bid 30 rupees on the first tomato". Press **Stop** or say "stop".

---

## Configuration (`backend/.env`)

| Variable | Default | Meaning |
|---|---|---|
| `MIN_AUCTION_MINUTES` / `MAX_AUCTION_DAYS` | `1` / `7` | Allowed closing-time window |
| `DATA_GOV_API_KEY` | (empty) | Your data.gov.in API key for live mandi prices (keep it in `.env`, never in code) |
| `MANDI_STATE` / `MANDI_CACHE_MINUTES` | `Karnataka` / `30` | Home state shown first on Crop Price, and how long fetched prices are reused |
| `MANDI_RESOURCE_ID` / `MANDI_HISTORY_RESOURCE_ID` | data.gov.in ids | "Current Daily Price…" (today) and "Variety-wise Daily Market Prices…" (7-day history) datasets |
| `GEMINI_API_KEY` | (empty) | Google AI Studio key for the voice assistant. Server only: browsers get a single-use, 30-minute token locked to the model, instructions and actions |
| `GEMINI_LIVE_MODEL` / `GEMINI_VOICE` | `gemini-3.8-live` / (default) | Live model, and an optional prebuilt voice (e.g. `Kore`, `Puck`, `Aoede`) |
| `VOICE_SESSION_MINUTES` | `30` | How long one voice session's token is valid |
| `MIN_BID_INCREMENT` | `1` | ₹ per kg over the current top bid |
| `BID_RATE_LIMIT_COUNT` / `_SECONDS` | `5` / `10` | Max bids per user per window |
| `MAX_UPLOAD_MB` | `5` | Photo size limit |
| `SELECTION_REMINDER_HOURS` | `48` | When the "choose a buyer" reminder appears |
| `AUTO_CLOSE_INTERVAL_SECONDS` | `15` | Auto-close job interval |
| `DATABASE_URL`, `UPLOAD_DIR`, `CORS_ORIGINS`, `APP_NAME` | | See `.env.example` |

---

## Known limitations (prototype)

- **No access control yet:** anyone who types or sends a user name acts as that user, and the admin page is open to everyone. Add login/verification and protect `/admin` before real use.
- Sign in needs only the user name, so anyone can sign in as anyone (fine for testing; add verification later).
- The live government API could not be tested from the sandbox. The code follows the published field names (and tries lower-case names if the history dataset rejects capitalised ones), and is tested with records in that format, but check Crop Price the first time you run it with internet access.
- In the Snowsight sandbox, `api.data.gov.in` is blocked by the sandbox network rules, so Crop Price shows sample prices there. Run the project on your own computer/server (or ask your Snowflake account admin to allow that site) to see live prices.
- Uploaded files stay on local disk; WebSocket rooms, bid locks and the rate limiter are in-process (single server).
- Not built yet: AI suggested price, online payments (AgriMart is cash on delivery), SMS/email notifications, delivery tracking.
- **AgriMart product photos are for the private demo only.** They are real product photos (mostly manufacturer packaging, e.g. Seminis, Syngenta, VNR, IFFCO, Gromor) taken from public GitHub projects that give no licence, plus a few ImageNet sample photos; every source is listed in `backend/seed_assets/products/CREDITS.md`. Replace them with your own or licensed photos (Admin → AgriMart products → Edit) before the site is public. Prices and stock are made up.
- Chat updates by checking every few seconds (no push), and only inside the site.
- **Voice assistant was not tested against the real Gemini service:** the Snowsight sandbox cannot reach Google's servers. The token request was checked against the official `google-genai` library offline, and every website action (click, type, dropdown, scroll, pages, back, keys, confirmation rule, phone page pictures) is tested in a real browser without Gemini (the `window.knVoice.tools` test hook runs the same actions Gemini would ask for). Try it on your computer first and tell me what Gemini does wrong.
- Voice assistant: while it is on, the farmer's voice and pictures of the tab go to Google Gemini (the panel says so). It sends the user's name and location in its instructions, never the phone number. Screen sharing exists only on computers; on phones the page picture may miss the sticky top bar after scrolling (the assistant can still open pages with `go_to_page`). Gemini sees about one picture per second, so it is slower than a person and may need to retry small buttons.
- The sell/listing contact card shows "Email not provided" because people enter only name, phone and location.
