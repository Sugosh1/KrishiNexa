# KrishiNexa

A prototype marketplace where farmers **auction their crops with live bidding** and buyers **bid in real time**.

> **Accounts with email and password.** Browsing is open to everyone. To sell, bid, chat, order or see rewards, people **Sign in** with their **Gmail address** (only `@gmail.com` is accepted) and **password**, or **Create an account** with user name (unique, shown to others), location, phone (10 digits), Gmail address and password (8+ characters with letters and numbers). Passwords are stored only as salted hashes. The **Admin** page is for admin accounts only. All seed data is fake; the demo accounts are listed under [Demo data](#demo-data).

The site name is set in one place: `frontend/src/config.js → APP_NAME`.

---

## Features

| Area | What you get |
|---|---|
| **Login** | **Sign in** (top bar) with Gmail address + password; **Create an account** from the same window. Selling, bidding, chat, orders and rewards open the sign-in window first, then carry on with what you were doing. **Sign out**: top-bar button (in the name menu on phones). Sessions last 30 days. Each tab keeps its own sign-in, so two accounts can be tested side by side; a new tab starts signed in as the last account used. Sign-in attempts are rate-limited. |
| **Translate** | 🌐 button in the top bar on every page: **English, ಕನ್ನಡ (Kannada), हिन्दी (Hindi)**. All site text is stored in `frontend/src/i18n/en.js`, with the same keys translated in `kn.js` and `hi.js`; switching is instant (no reload, no network) and remembered. Crop names, quality grades and categories are translated too. Things people type (names, chats, product names) and messages sent by the server (notifications, some error messages) stay as written. |
| **Back button** | "← Back" at the top of every page except Home: goes to the previous page, or Home if there is none. |
| **Sell Your Crop** | Sidebar link opens the form directly. Crop (list + "Other"), quantity, base ₹/kg, photo (jpg/png/webp ≤ 5 MB, preview), location, closing time (**anything from 1 minute to 7 days** — pick 1–2 minutes ahead for a quick demo), optional quality grade. **Start Bidding** → sign in first if needed → opens the live view. **✨ Suggested base price:** as soon as a crop is chosen, the form shows today's **average mandi (Agmarknet) price of that crop across the farmer's state** (state read from the location), in ₹/kg, with the number of mandis and the range, and a **Use this price** button. If no mandi in that state reported the crop today, the all-India average is used (and it says so). |
| **Live bar graph** | One bar per bidder, in order of first bid. **Bar height = total offer (₹ per kg × kg wanted)**, so the tallest bar is the top bidder: gold with a 👑 and a dashed line; tooltip shows name, price per kg × kg, total and time. **The farmer also sees every bidder's spam rate** (tooltip and a table under the graph); bidders never see each other's; names tilt when bars are narrow; bid history below. Updates instantly over WebSocket, or every 4 s if WebSockets are blocked (as in some previews). |
| **Bidding** | A bid is **price per kg** (at least the base price) **and how many kg you want** (1 kg up to all the farmer is selling, "All … kg" button), with the total shown live. Bidders are **ranked by total = ₹/kg × kg** (a tie goes to whoever offered it first). Raising your own bid must increase your total. Checked in the browser and again on the server (bids on one listing are handled one at a time). Rate-limited. "You are the top bidder / You are no longer the top bidder". Sellers cannot bid on their own crop. **Withdraw my bid** (asks first): your bid leaves the graph, you cannot bid on that auction again, and it counts in your spam rate. |
| **Spam rate** | **Spam rate = cancellations ÷ bids × 100.** Bidder: auctions withdrawn from ÷ auctions bid in. Farmer: listings cancelled (**Cancel this listing**, before a buyer is chosen; bidders are told) ÷ listings posted; closing a listing that got no bids does not count. **Bidders see the farmer's spam rate on every auction card and listing page; only the farmer sees bidders' spam rates** (in the graph and when choosing a buyer). Your own rates are shown in My Bids, My Listings and the bid panel; admins see both for everyone. Green under 10 %, amber under 30 %, red from 30 %; "New" when there is no history yet. |
| **Accept current deal** | During live bidding the farmer can press **Accept current deal** (asks first): bidding ends at once, the current top bidder becomes the buyer and the next two become backups, exactly as if bidding had closed. Other bidders are told. |
| **After closing** | Listings close automatically. The farmer is notified, picks a **primary** buyer (gets their name, phone, location) and up to **2 backups** (notified "You are next in line…"). Buyers are listed by total offer with their kg and spam rate. **Deal fell through** (only before the buyer pays) promotes Backup #1. The deal is finished by the escrow payment below. **Part sale:** if the buyer took less than the full quantity (e.g. 100 of 300 kg), the other kg go **straight back up for bidding as a fresh auction** (same crop, price, photo and duration) that anyone can bid on; earlier bidders are told. No bids → **Relist** (prefilled) or **Close**. Reminder after 48 h. |
| **Escrow payment** | Buyer → escrow → farmer, simulated with the wallet (no real money). The chosen buyer sees **Pay ₹… now** (taken from their wallet; "Add money" if it is short) → the money shows as **₹… HELD IN ESCROW**. The farmer sees **Receive shortly**: deliver the produce. The money goes to the farmer's wallet when the buyer presses **Confirm delivery**, or **automatically after 48 h** (`ESCROW_RELEASE_HOURS`) if the buyer raises no problem. Statuses: AWAITING_PAYMENT, PAYMENT_HELD, DELIVERED, COMPLETED, DISPUTED, REFUNDED, PARTIALLY_SETTLED. **View transaction** shows the timeline. **My payments** (name menu, and from the Wallet) lists every deal payment as buyer and as farmer. The sale (sold, 10 % coupon, leftover kg relisted, invoice) happens when the money is released. |
| **Disputes** | While the money is held the buyer can **Raise a problem**: reason (wrong quantity, poor quality, damaged, not delivered, other), explanation and up to 3 photos. The money is frozen; the farmer and the admins are notified and the farmer can send their side once (text + photos). The admin's **Disputes** tab shows both sides, contacts and the timeline and decides: **Release full payment** (to the farmer), **Full refund** (to the buyer; the next backup buyer gets the deal) or **Partial settlement** (the admin enters the refund, the rest goes to the farmer, e.g. ₹500 back and ₹4,500 released of ₹5,000). Both sides are told the decision. |
| **Wallet** | Sidebar → **Wallet**: a mock balance with **Add money** and **Withdraw** (no bank, no checks: adding ₹100 gives ₹100; at most ₹10 lakh at a time), quick amounts, money held in escrow (paid by me / coming to me), and the history of every movement with the balance after it. |
| **Invoice** | After the money is released, the farmer and the buyer (only those two) can **Download invoice (PDF)**: on the listing page, in My Listings and in My Bids. It has an invoice number and date, the **farmer's and buyer's details** (name, place, phone, email), crop and grade, kg, ₹ per kg and the **amount of the trade** (in figures and in words), plus the pickup place. Kannada and Hindi names print correctly. After a partial settlement it also shows the refund and the amount paid to the farmer. |
| **Live Auctions** | Home shows only the **All Crops** row with a **View All** button. The View All page has search and filters (crop, location, quality, ending in 24 h) and then **one row per crop** (Tomato, Onion, Potato, Banana, …) for the matching listings. |
| **My Listings / My Bids** | For the user signed in on this tab. **My Bids** is in the sidebar and also as a row right under **🌾 All Crops** on the home page: every bid you placed with its status (leading, outbid, won, backup, lost, awaiting seller, withdrawn) and, for deals, the payment status with a **Pay now** / **Confirm delivery** shortcut. |
| **Notifications** | Bell with unread count (in-site only). Includes **"You are no longer the top bidder"** (with the new top offer: ₹/kg, kg and total) the moment someone's total passes yours; raising your own bid sends nothing. Also: listing cancelled by the farmer, the rest of a part sale open for bidding again, and "you are the top bidder again" when the leader withdraws. |
| **Chat** | Chat icon in the top bar (with unread count) opens **Chats**. A chat opens between the farmer and the **buyer they chose**: "Chat with …" in the farmer's deal panel, "Chat with the farmer" on the buyer's listing page and in My Bids. Backups cannot chat until promoted; if a deal is declined that chat stays readable but closed. New messages appear within ~3 s (no refresh). Enter sends, Shift+Enter makes a new line; up to 500 characters. |
| **Admin** | **Admin accounts only** (`is_admin`; the server refuses everyone else). The **Admin** button appears in the top bar for them. **Users** tab: every user's name, email, phone, location, bidder and farmer spam rates, wallet, label (Farmer / Bidder / Both / Registered only), number of listings and bids, joined date, with search and a label filter, and **Ban / Unban** (a reason is required; a banned user is signed out everywhere and cannot sign in, sees the reason when trying, their live listings are cancelled and their live bids withdrawn; deals already in escrow stay for the admin). **Disputes** tab: see Disputes above (a red count shows open ones). **Overview** tab: stats (incl. products, orders, coupons). **Listings** tab: all listings. **AgriMart products** tab: add a product (name, category Seeds / Fertilizers / Equipment, brand, price, stock, photo), edit it (incl. a new photo) or remove it. **AgriMart orders** tab: every order with buyer name and phone, product, quantity, total, coupon and address; mark **Delivered** or **Cancel** (gives back stock and coupon). |
| **Crop Price** | Sidebar → **Crop Price** (government data from data.gov.in / Agmarknet). **Default view:** choose any **State** (Karnataka first); its prices are shown **district by district**, one simple table per district (Crop, Mandi, ₹ per kg, ₹ per quintal), with a **District** filter. **Today's prices start loading as soon as the site opens**, so the page shows them at once. The state list comes from today's data, so names match the government spelling. **Search** any crop (with suggestions): today's price in every state, one table per state (Mandi, District, ₹ per kg, ₹ per quintal), with a **State** filter. Variety is shown only when a mandi reports the same crop more than once. **Click any row** for a **7-day history** chart and table: that mandi vs. the all-India average. If the server cannot reach `api.data.gov.in` (or no key is set), every view shows **Sample data, not live** with example numbers, and switches to real data by itself once reachable. |
| **Voice assistant** | **Speak** button (bottom right, every page). The farmer talks in any language (Kannada, Hindi, English, Tamil, Telugu, …); **Gemini 3.8 Live** answers by voice, sees this tab about once a second and does the task on the website: opens pages, clicks buttons, types into forms, chooses dropdown options, scrolls, goes back. On computers it uses **screen sharing of this tab** (the browser asks; pick "This tab"). Phones cannot share the screen, so there the site sends its own picture of the page instead (no prompt). Each click snaps to the nearest real button/field, preferring the one whose name matches what Gemini said, and is shown with a ring and outline. **Important actions need a spoken yes:** placing a bid, Place order, Start Bidding, choosing a buyer, Accept current deal, Deal fell through, Pay, Confirm delivery, Submit complaint, Withdraw from the wallet, pop-up Confirm and admin changes (incl. Ban and settling a dispute) (these buttons carry `data-confirm`; the action is refused unless Gemini passes `user_confirmed`). It cannot pick photos for you (it asks you to tap the photo button). Captions of what you and the assistant said are shown in the panel. |
| **AgriMart** | Sidebar → **AgriMart**: 43 sample products with real photos (15 seeds, 12 fertilizers, 16 equipment) with category tabs and search. **Buy now** on a product: quantity, delivery address (pre-filled), optional reward coupon, total; **cash on delivery** (no online payment). Stock goes down; "Only N left" / "Out of stock". **My Orders** (name menu) lists your orders and their status. "Add product (Admin)" opens the admin product form. |
| **Rewards** | Sidebar → **Rewards**. Each time a farmer's sale is paid out (escrow released, fully or partly), they get one **10% AgriMart coupon** (code like `KN10-ABC234`) and a notification. One coupon = 10% off one order; it never expires; it is used up by that order (given back if the admin cancels the order). Only the farmer (seller) earns it. |

Labels (Farmer, Bidder, Both, Registered only) are computed from listings and bids, never stored.

---

## How login works

Signing in returns a random session token (only its SHA-256 hash is stored). The site sends it as `Authorization: Bearer <token>` on every request. Some proxies, such as the Snowsight preview, drop that header; for them the server can be started with `SESSION_IN_URL=1`, and the site then also sends the token as a `?session=` URL parameter. Keep that off on a normal server, because URLs end up in logs.

---

## Put it online (Render)

Render runs the site from your GitHub repo, so the steps are: push to GitHub, then connect the repo on Render.

1. Push the project to GitHub (`git push`). `frontend/dist` (the built website) is committed on purpose, so Render needs no Node.
2. On render.com, sign in with GitHub, then **New + > Blueprint**, pick your repo and click **Connect**. Render reads `render.yaml`.
3. When it asks for **GEMINI_API_KEY**, paste your key (the voice assistant needs it). `DATA_GOV_API_KEY` is optional. Click **Apply**.
4. Wait for the first deploy to finish (a few minutes). Your public link is shown at the top of the service page, like `https://krishinexa-xxxx.onrender.com`.
5. The admin password is random: open your service > **Environment** > `ADMIN_PASSWORD`. Admin email: `admin.kndemo@gmail.com`.

**The free plan forgets everything.** A free service sleeps after 15 minutes without visitors (the next visit takes about a minute to wake it) and its files are wiped each time it sleeps, restarts or redeploys. Accounts, listings and bids people create are lost, and the demo data is loaded again. Fine for showing it to people. To keep data, delete `render.yaml`, rename `render-permanent.yaml` to `render.yaml`, commit and push: it uses a paid plan with a 1 GB disk that survives restarts. Check Render's pricing page for the current price.

**After you change the frontend**, run `npm run build` in `frontend/` and commit `frontend/dist` too, or the live site keeps the old pages.

**Other things to know**
- The demo accounts in this README have public passwords, so anyone who reads it can sign in as them on the live site. That is fine for a demo. A real launch needs a way to create the first admin without the demo data; that is not built yet.
- Keep one server process (the start command does). Live bidding, chat and rate limits live in memory.
- The voice assistant needs HTTPS, which Render gives you automatically.

## Folder structure

```
krishinexa/
├── backend/
│   ├── app/
│   │   ├── main.py          # app, background auto-close job, serves frontend/dist
│   │   ├── config.py        # settings (env-overridable)
│   │   ├── models.py        # users, sessions, listings, bids, selections, notifications, shop, chat
│   │   ├── auth.py          # passwords (salted hashes), sessions, who is signed in, admin check
│   │   ├── routers/         # users (sign up / in / out), listings & bids, selections (incl. accept now), payments (escrow), wallet, invoices, notifications, prices, shop, rewards, chats, voice, admin (incl. bans, disputes)
│   │   ├── services/        # listing helpers + auto-close + part-sale relisting, escrow (pay, release, disputes, auto-release), wallet, spam rates, invoice PDF, mandi prices + suggested price, labels, shop, rewards, voice
│   │   ├── assets/fonts/    # Noto Sans fonts for the invoice (SIL Open Font License, OFL.txt)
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
        ├── i18n/            # en.js (all UI text), kn.js (Kannada), hi.js (Hindi), index.js (t(), instant switch)
        ├── api.js           # sends the login token with every request; file downloads (invoice)
        ├── context/IdentityContext.jsx
        ├── components/      # Header, LanguageButton, AuthModal, Sidebar, VoiceAgent, ChatButton, BuyNowModal, BidGraph, BidPanel, SelectionPanel, InvoiceButton, …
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
python seed.py                                        # creates krishinexa.db with demo data and accounts (re-run to reset)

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
>
> **Updating from an older version?** The database layout changed (login, bid quantities, spam rates). Run `python seed.py` once; the server stops with a clear message if you forget.

---

## Demo data

Ten demo accounts plus an admin, each with its own selling, bidding and spam history. **Demo only: change or delete them before the site is public** (set `ADMIN_EMAIL` / `ADMIN_PASSWORD` in `.env` before seeding).

| Name | Email | Password | Has |
|---|---|---|---|
| Ramesh Gowda | `ramesh.kndemo@gmail.com` | `Ramesh@123` | Farmer, Mandya. Closed Tomato waiting for a buyer, Potato closed > 48 h (reminder), Onion with no bids (Relist/Close), live listings, 1 cancelled listing (spam 11.1 %), **a disputed ₹5,000 onion deal with Priya** (the demo story), ₹5,000 in his wallet |
| Lakshmi Devi | `lakshmi.kndemo@gmail.com` | `Lakshmi@123` | Farmer, Nashik. Onion deal with Anil: **₹43,200 held in escrow** (Receive shortly), chat with Anil, live Tomato with 5 bidders (see their spam rates), a settled dispute with Ravi Shankar |
| Suresh Patil | `suresh.kndemo@gmail.com` | `Suresh@123` | Farmer, Belagavi. Sold Banana (₹82,500 released) → coupon `KN10-DEMO7Q`, chat with Ravi Kumar, invoice; Potato deal **awaiting Imran's payment** |
| Anil Sharma | `anil.kndemo@gmail.com` | `Anil@1234` | Trader, Bengaluru. Bids on many listings; **paid ₹43,200 into escrow** for Lakshmi's onion (Confirm delivery / Raise a problem); ~₹2 lakh in his wallet |
| Ravi Kumar | `ravikumar.kndemo@gmail.com` | `RaviK@123` | Trader, Mysuru. Won Suresh's banana (invoice in My Bids), many bids, sells banana |
| Ravi Shankar | `ravishankar.kndemo@gmail.com` | `RaviS@123` | Withdrew 3 of 7 bids (bidder spam 42.9 %), cancelled 1 of 2 listings (farmer spam 50 %), a partly refunded potato deal |
| Priya Nair | `priya.kndemo@gmail.com` | `Priya@123` | Trader, Kochi. Many bids, 1 withdrawn (spam 7.7 %); her ₹5,000 for Ramesh's onion is frozen in a dispute |
| Mohan Das | `mohan.kndemo@gmail.com` | `Mohan@123` | Farmer, Tumakuru. Cancelled 2 of 3 listings (farmer spam 66.7 %), withdrew 1 of 2 bids |
| Kavya Reddy | `kavya.kndemo@gmail.com` | `Kavya@123` | Farmer, Kolar. Sold 1000 of 1600 kg banana to Imran (part sale; the other 600 kg is up for bidding again), coupon `KN10-DEMO8K` |
| Imran Khan | `imran.kndemo@gmail.com` | `Imran@123` | Trader, Hyderabad. Bought Kavya's banana (invoice), **chosen for Suresh's potato: Pay ₹10,200 now**, top bidder on several listings |
| KrishiNexa Admin | `admin.kndemo@gmail.com` | `Admin@2026` | Admin page: 1 open dispute (Priya vs Ramesh), 1 decided |

**Crop photos:** real photos of crop stacks and crates from the Fruits-360 "multiple fruits" collection (CC BY-SA 4.0); see `backend/seed_assets/crops/CREDITS.md`. Good free stack photos were found only for **Tomato, Onion, Potato and Banana**, so the demo listings use those crops. People who list crops upload their own photo.

---

## How to test

0. **Sign in / create an account:** press **Sign in** and use a demo account above. Or open a listing as a visitor, enter a price and kg, press **Bid** → the sign-in window opens → **Create an account** (try a `@yahoo.com` email or a short password: refused) → the bid goes through.
1. **Translate:** press 🌐 in the top bar → ಕನ್ನಡ or हिन्दी: the whole page changes at once.
2. **Bid with quantity:** as `ravikumar.kndemo@gmail.com`, open Lakshmi's Tomato → enter ₹ per kg and kg → see the total → **Bid**. A higher price for fewer kg can still be below the top bid: the ranking is by total. In a second tab as another account, outbid the total → the first tab switches to "You are no longer the top bidder" and its bell gets a notice.
3. **Withdraw / spam rate:** press **Withdraw my bid** → yes → your spam rate goes up (bid panel, My Bids). Sign in as `lakshmi.kndemo@gmail.com` and open her Tomato: the graph shows every bidder's spam rate (Ravi Shankar 50 %). As a farmer, **Cancel this listing** on a live listing → your farmer spam rate goes up, and bidders see it on the cards.
4. **Sell with a suggested price:** **Sell a Crop** → choose a crop and type your location → the ✨ Suggested base price box shows the state average → **Use this price** → finish the form → **Start Bidding**.
5. **Part sale, escrow and invoice:** as `ramesh.kndemo@gmail.com` open his closed Tomato → choose a buyer who wanted less than 900 kg (e.g. Ravi Kumar, 600 kg). In another tab as `ravikumar.kndemo@gmail.com` open that listing → **Pay ₹… now** → "HELD IN ESCROW"; Ramesh now sees **Receive shortly** → Ravi presses **Confirm delivery** → Ramesh's wallet gets the money, "600 kg of 900 kg sold", a link to the new auction for the other 300 kg, and **Download invoice (PDF)** for both.
6. **Dispute (the ₹5,000 onion story):** as `admin.kndemo@gmail.com` → **Admin → Disputes** → Priya vs Ramesh → read both sides → **Partial settlement** → refund ₹500 → Priya's wallet +₹500, Ramesh's +₹4,500, status PARTIALLY SETTLED. To raise one yourself: as `anil.kndemo@gmail.com` open Lakshmi's onion deal → **Raise a problem**.
7. **Accept early:** as `kavya.kndemo@gmail.com` open her live Onion → **Accept current deal** → bidding ends and Imran becomes the buyer.
8. **Ban:** Admin → Users → **Ban** someone (with a reason) → they are signed out and cannot sign in → **Unban**.
9. **Admin:** sign in as `admin.kndemo@gmail.com` → **Admin** → Users (emails, spam rates), Listings, AgriMart products and orders. A normal account opening `/admin` is refused.
10. **AgriMart and Rewards:** sign in as `suresh.kndemo@gmail.com` (he has a coupon) → **Rewards** → **AgriMart** → Buy now → pick the coupon → 10 % off → **Place order** → My Orders.
11. **Crop Price:** sidebar → Crop Price → search `onion` → one table per state → click a row for the 7-day chart. Clear the search and pick another state from the **State** menu. Live data needs the server to reach `api.data.gov.in` with `DATA_GOV_API_KEY` set; otherwise sample data is clearly labelled.
12. **Chat:** sign in as `lakshmi.kndemo@gmail.com` → chat icon → conversation with Anil Sharma about her onion deal; open another tab as `anil.kndemo@gmail.com` and reply. Or choose a buyer for a closed listing and press **Chat with …**.
13. **Voice assistant** (needs `GEMINI_API_KEY`, a microphone, Chrome or Edge, and internet; it does not work inside the Snowsight preview): press **Speak** → allow the microphone → on a computer choose **This tab** to share → say e.g. "Show me onion prices in Kolar", "Go to AgriMart and buy two bags of Bharat Urea" (it reads the order back and waits for "yes"), or "Bid 30 rupees per kilo for 200 kilos on the first tomato". Press **Stop** or say "stop".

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
| `SESSION_DAYS` | `30` | How long a sign-in lasts |
| `SESSION_IN_URL` | (off) | Also send the login token as `?session=` (only behind proxies that drop the `Authorization` header, e.g. the Snowsight preview) |
| `LOGIN_RATE_LIMIT_COUNT` / `_SECONDS` | `10` / `300` | Max sign-in (per email) and sign-up attempts (per address) per window |
| `ADMIN_EMAIL` / `ADMIN_PASSWORD` | demo values | The admin account `seed.py` creates. **Change before seeding a public site** |
| `BID_RATE_LIMIT_COUNT` / `_SECONDS` | `5` / `10` | Max bids per user per window |
| `MAX_UPLOAD_MB` | `5` | Photo size limit |
| `SELECTION_REMINDER_HOURS` | `48` | When the "choose a buyer" reminder appears |
| `ESCROW_RELEASE_HOURS` | `48` | Held money goes to the farmer this long after payment if the buyer raises no problem (`0.05` = 3 minutes, for demos) |
| `WALLET_MAX_TXN` / `WALLET_MAX_BALANCE` | `1000000` / `10000000` | Largest single add/withdraw, and largest wallet balance (₹) |
| `AUTO_CLOSE_INTERVAL_SECONDS` | `15` | Auto-close job interval |
| `DATABASE_URL`, `UPLOAD_DIR`, `CORS_ORIGINS`, `APP_NAME` | | See `.env.example` |

---

## Known limitations (prototype)

- **Demo accounts have published passwords** (above). Delete them or reseed with your own `ADMIN_EMAIL` / `ADMIN_PASSWORD` before real use. There is no "forgot password" or email verification yet (nothing sends email), so anyone can register any Gmail address.
- Server messages (notifications, some error texts) are in English only; the 🌐 translation covers the website's own text. Translations were written for this prototype; have a native speaker check them before launch.
- The suggested base price is a plain average of today's mandi prices (not a prediction), and uses sample prices when live prices cannot be loaded (it says so).
- The live government API could not be tested from the sandbox. The code follows the published field names (and tries lower-case names if the history dataset rejects capitalised ones), and is tested with records in that format, but check Crop Price the first time you run it with internet access.
- In the Snowsight sandbox, `api.data.gov.in` is blocked by the sandbox network rules, so Crop Price shows sample prices there. Run the project on your own computer/server (or ask your Snowflake account admin to allow that site) to see live prices.
- Uploaded files stay on local disk; WebSocket rooms, bid locks and the rate limiter are in-process (single server).
- **The wallet and escrow are simulated:** no real money, bank, UPI or KYC. Adding money just adds it; withdrawing just subtracts it. Real payments would need a licensed payment/escrow provider.
- Wallet money is held only in this database; on Render's free plan it is reset with everything else whenever the service restarts.
- A banned user's deals already in escrow are not cancelled automatically: the admin settles them from Disputes (or the buyer confirms).
- Not built yet: real online payments (AgriMart is cash on delivery), SMS/email notifications, delivery tracking.
- **AgriMart product photos are for the private demo only.** They are real product photos (mostly manufacturer packaging, e.g. Seminis, Syngenta, VNR, IFFCO, Gromor) taken from public GitHub projects that give no licence, plus a few ImageNet sample photos; every source is listed in `backend/seed_assets/products/CREDITS.md`. Replace them with your own or licensed photos (Admin → AgriMart products → Edit) before the site is public. Prices and stock are made up.
- Chat updates by checking every few seconds (no push), and only inside the site.
- **Voice assistant was not tested against the real Gemini service:** the Snowsight sandbox cannot reach Google's servers. The token request was checked against the official `google-genai` library offline, and every website action (click, type, dropdown, scroll, pages, back, keys, confirmation rule, phone page pictures) is tested in a real browser without Gemini (the `window.knVoice.tools` test hook runs the same actions Gemini would ask for). Try it on your computer first and tell me what Gemini does wrong.
- Voice assistant: while it is on, the farmer's voice and pictures of the tab go to Google Gemini (the panel says so). It sends the user's name and location in its instructions, never the phone number. Screen sharing exists only on computers; on phones the page picture may miss the sticky top bar after scrolling (the assistant can still open pages with `go_to_page`). Gemini sees about one picture per second, so it is slower than a person and may need to retry small buttons.
