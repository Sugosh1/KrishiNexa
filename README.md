# KrishiNexa

**A multilingual, voice-driven crop marketplace for Indian farmers: live auctions over WebSockets, escrow payments with dispute resolution, real mandi prices, and a Gemini Live AI agent that operates the whole website by voice.**

> Farmers list a harvest in minutes. Buyers anywhere bid in real time. The farmer can accept the best offer at any moment. The buyer's money is held in escrow until the produce is delivered, and an admin settles any dispute. Farmers who cannot read or type well can do all of this by talking to the site in Kannada, Hindi, English or another Indian language.

| | |
|---|---|
| **Demo video** | [`docs/demo/krishinexa-demo.mp4`](docs/demo/krishinexa-demo.mp4) (80 s, screen recording of the running app) |
| **Screenshots** | [Gallery below](#3-demo-screenshots-and-video) · files in [`docs/screenshots/`](docs/screenshots) |
| **Diagrams (PNG, for slides)** | [`docs/diagrams/`](docs/diagrams): architecture, bid sequence, voice-agent loop, multi-agent plan, escrow states, database ER |
| **Live API docs** | `http://localhost:8000/docs` (Swagger UI) and `/redoc`, generated from the code |
| **Stack** | React 18 · Vite · Tailwind · FastAPI · SQLAlchemy · WebSockets · Gemini Live (function calling) · Recharts · fpdf2 + HarfBuzz |
| **Tests** | 55 backend API tests (`pytest`), plus browser end-to-end checks run during development |

---

## Contents

1. [Problem and solution](#1-problem-and-solution)
2. [Features](#2-features)
3. [Demo: screenshots and video](#3-demo-screenshots-and-video)
4. [Technology stack (mapped to the hackathon list)](#4-technology-stack-mapped-to-the-hackathon-list)
5. [Architecture](#5-architecture)
6. [AI agent workflow (tool calling)](#6-ai-agent-workflow-tool-calling)
7. [Real-time bidding over WebSockets](#7-real-time-bidding-over-websockets)
8. [AI / ML and data logic](#8-ai--ml-and-data-logic)
9. [Escrow payments and disputes](#9-escrow-payments-and-disputes)
10. [Database schema and sample data](#10-database-schema-and-sample-data)
11. [Repository structure](#11-repository-structure)
12. [Run it locally](#12-run-it-locally)
13. [Environment configuration](#13-environment-configuration)
14. [API documentation](#14-api-documentation)
15. [Testing](#15-testing)
16. [Deployment](#16-deployment)
17. [Datasets, sources and attribution](#17-datasets-sources-and-attribution)
18. [Security and privacy](#18-security-and-privacy)
19. [Limitations and roadmap](#19-limitations-and-roadmap)
20. [Presentation outline (for the PPT)](#20-presentation-outline-for-the-ppt)

---

## 1. Problem and solution

**Problem**
- Small farmers sell through middlemen at the local mandi and rarely see competing offers or today's prices elsewhere.
- Many farmers are not comfortable with typing, English-only apps or long forms.
- Buyers and farmers who have never met do not trust each other with advance payment or with delivery first.
- Fake bids and last-minute cancellations waste everyone's time.

**KrishiNexa's answer**

| Need | What KrishiNexa does |
|---|---|
| Fair price discovery | Open **live auctions**; every viewer sees each bid instantly on a live bar graph (WebSockets). Buyers bid a **price per kg and how many kg they want**, ranked by total value. |
| Know the market | **Crop Price** page with government **Agmarknet** mandi prices (data.gov.in) by state and district, a 7-day history, and a **suggested base price** on the Sell form. |
| Speed | The farmer can **accept the current top offer at any time**, without waiting for the auction to end. Leftover quantity is re-auctioned automatically. |
| Trust | **Escrow**: the buyer's money is held until delivery is confirmed (or released automatically), with **disputes** decided by an admin (release, refund, or split). |
| Reliability | **Spam rate** for every buyer and seller (cancellations ÷ bids); admins can **ban** abusers. |
| Accessibility | **Voice AI agent** (Gemini Live) that understands any Indian language and clicks, types and navigates for the farmer; whole UI in **English, ಕನ್ನಡ, हिन्दी**. |
| Extra income | **AgriMart** shop for seeds, fertilizers and tools, and a **10% reward coupon** for every completed sale. |

---

## 2. Features

| Area | Highlights |
|---|---|
| **Accounts** | Gmail-only sign-up (name, phone, location, email, password); PBKDF2 password hashing; revocable bearer-token sessions; login rate limiting; admin role. |
| **Sell a crop** | Crop, quantity, base ₹/kg, photo (validated by content), location, closing time (1 minute to 7 days), quality grade. **Suggested base price** = today's state average from Agmarknet. |
| **Live auction** | Live bar graph (bar height = ₹/kg × kg), bid history, countdown, outbid notifications. **WebSocket** push with automatic polling fallback. |
| **Bidding rules** | At least the base price; 1 kg up to the full quantity; your own new bid must raise your total; per-listing lock so bids are processed one at a time; per-user rate limit. |
| **Accept current deal** | The farmer ends bidding early: the top bidder becomes the buyer and the next two become backups. |
| **Winner selection** | After closing, the farmer picks a primary buyer and up to 2 backups (ranked by total, with spam rates). "Deal fell through" promotes the next backup. |
| **Part sales** | If the buyer takes less than the full quantity, the rest is re-listed automatically as a fresh auction, and earlier bidders are notified. |
| **Escrow payments** | Pay from wallet → held in escrow → farmer delivers → buyer confirms, or automatic release after 48 h → money in the farmer's wallet. Full timeline ("View transaction"). |
| **Disputes** | Buyer raises a problem (reason, text, up to 3 photos); farmer answers once with text and photos; the admin releases, refunds (the next backup gets the deal) or does a partial settlement. |
| **Wallet** | Mock wallet: add money, withdraw, see held / incoming escrow money and the full history (amounts stored in paise, atomic updates). |
| **Spam rate** | Bidder: withdrawn auctions ÷ auctions bid on. Farmer: cancelled listings ÷ listings posted. Bidders see the farmer's rate; only the farmer sees bidders' rates. |
| **Invoice** | PDF invoice for completed deals (farmer and buyer only), with Kannada/Hindi text shaping, amount in words and any dispute refund. |
| **Chat** | Farmer ↔ chosen-buyer chat per deal, with unread badges. |
| **Notifications** | Outbid, selected / backup, payment held / released, disputes, remainder re-listed, listing closed, and more. |
| **Crop Price** | State → district tables, search across India, 7-day history chart, data preloaded when the site opens. |
| **AgriMart and Rewards** | 43 sample products; Buy now (cash on delivery); 10% coupon per completed sale. |
| **Admin** | Users (ban / unban, spam rates, wallets), Disputes, Overview stats, Listings, AgriMart products and orders. |
| **Languages** | 633 UI strings in `en`, `kn` and `hi`; switching is instant with no reload; crop names and grades are translated too. |
| **Voice agent** | "Speak" on every page; any Indian language; 7 tools; screen-share vision; spoken confirmation before important actions. |

---

## 3. Demo: screenshots and video

**Video:** [`docs/demo/krishinexa-demo.mp4`](docs/demo/krishinexa-demo.mp4). In 80 seconds it shows: home → translate to Kannada/Hindi → crop prices → a live WebSocket bid → the farmer sees spam rates and accepts the deal early → the buyer pays into escrow → "Receive shortly" → confirm delivery → the farmer's wallet → the admin settles a dispute (₹500 refund / ₹4,500 released) → bans → AgriMart → voice agent button.

| | |
|---|---|
| ![Home](docs/screenshots/01-home.png) **Home:** Sell, All Crops, My Bids | ![Live bidding](docs/screenshots/02-live-bidding.png) **Live bidding:** price × kg, outbid alert |
| ![Farmer view](docs/screenshots/03-farmer-graph-spam.png) **Farmer's view:** bidders' spam rates, Accept current deal | ![Sell](docs/screenshots/04-sell-suggested-price.png) **Sell:** suggested base price from Agmarknet |
| ![Escrow buyer](docs/screenshots/08-escrow-buyer-held.png) **Escrow (buyer):** ₹43,200 held, Confirm delivery / Raise a problem | ![Escrow farmer](docs/screenshots/09-escrow-farmer-receive-shortly.png) **Escrow (farmer):** Receive shortly, timeline |
| ![Admin disputes](docs/screenshots/10-admin-disputes.png) **Admin disputes:** both sides, release / refund / partial | ![Admin users](docs/screenshots/11-admin-users-ban.png) **Admin users:** ban / unban, spam rates, wallet |
| ![Wallet](docs/screenshots/07-wallet.png) **Wallet:** balance, escrow, history | ![Crop prices](docs/screenshots/05-crop-prices.png) **Crop Price:** state and district mandi prices |
| ![AgriMart](docs/screenshots/06-agrimart.png) **AgriMart** shop | ![Chat](docs/screenshots/13-chat.png) **Deal chat**, farmer ↔ buyer |
| ![Kannada](docs/screenshots/14-kannada-mobile.png) **Kannada**, phone | ![Hindi](docs/screenshots/15-hindi-mobile-bidding.png) **Hindi**, phone bidding |
| ![Admin overview](docs/screenshots/12-admin-overview.png) **Admin overview** stats | |

---

## 4. Technology stack (mapped to the hackathon list)

**Legend:** **Used** = in this repository and working. **Equivalent** = the same job, done with the tool named (and why). **Planned** = designed, but not in the code yet (see [Roadmap](#19-limitations-and-roadmap)).

| Category | Suggested tools | KrishiNexa | Status | Where |
|---|---|---|---|---|
| Frontend | React.js, HTML, CSS, JavaScript | **React 18** (hooks, context, lazy routes), **Vite 6**, **Tailwind CSS 3**, JavaScript (ES modules), HTML5, react-router 6 | Used | `frontend/src` |
| Backend | Flask / FastAPI / Django | **FastAPI** (Python 3.12, ASGI on Uvicorn), **Pydantic v2** validation, **SQLAlchemy 2** ORM, background asyncio jobs | Used | `backend/app` |
| Database | MySQL, PostgreSQL, MongoDB | **SQLite** for development and the demo (zero setup), through SQLAlchemy, so the same models run on **PostgreSQL** by changing `DATABASE_URL`. The PostgreSQL DDL is in `backend/schema.sql` | Equivalent (PostgreSQL-ready; add the `psycopg` driver) | `app/models.py`, `schema.sql` |
| AI agent | LangChain, LangGraph, LLM APIs | **Gemini Live API** (LLM with native **function calling** / tool use, real-time audio and vision); custom **perceive → plan → act → verify** loop with 7 tools and a confirmation guardrail | Used (LLM API); LangGraph: Planned | `services/voice.py`, `frontend/src/voice/` |
| Agent orchestration | LangGraph, CrewAI, AutoGen | Own orchestrator: the LLM agent plus rule-based background **workers** (auction closer, escrow auto-release, notifier, spam scorer), coordinated through the database and WebSocket events (see §6.4) | Equivalent; multi-agent LangGraph: Planned | `main.py`, `services/` |
| Machine learning | Scikit-learn, XGBoost | **Statistical price model:** state-wise mean of Agmarknet modal prices with min/max and market count, India-wide fallback. **Spam scoring** formula | Equivalent; XGBoost price forecasting: Planned | `services/mandi.py`, `services/spam.py` |
| NLP | Indic NLP, AI4Bharat, multilingual LLMs | **Multilingual LLM** (Gemini understands and answers in Kannada, Hindi, Tamil, Telugu, English, and more); full **i18n** UI (en/kn/hi: 633 strings, plus crop and grade names); **HarfBuzz** shaping of Indic scripts in PDFs | Used; AI4Bharat IndicTrans2: Planned | `i18n/`, `services/invoice.py` |
| Speech recognition | Bhashini APIs, Whisper | **Gemini Live native audio input:** 16 kHz PCM streamed from a browser **AudioWorklet**, with live input transcription | Equivalent; Bhashini ASR fallback: Planned | `voice/audio.js`, `public/voice-capture-worklet.js` |
| Text-to-speech | Bhashini, Indic TTS | **Gemini Live native audio output** (24 kHz, natural voices, the user's language), with output transcription | Equivalent; Bhashini TTS: Planned | `voice/audio.js` |
| Real-time bidding | WebSockets, Socket.IO | **Native WebSockets** (FastAPI/Starlette): a room per listing, server push of every bid / close / payment change, keep-alive, **auto-fallback to polling** behind proxies | Used | `app/realtime.py`, `hooks/useLiveListing.js` |
| Maps | Google Maps API, OpenStreetMap | Locations are typed text (village, district, state); the state is detected for prices | Planned (Leaflet + OpenStreetMap distance to mandis) | n/a |
| Cloud | AWS, Azure, Firebase | **Render** PaaS with Infrastructure-as-Code Blueprints (`render.yaml`, `render-permanent.yaml` with a persistent disk), HTTPS, auto-deploy from GitHub | Equivalent | `render*.yaml` |
| Authentication | Firebase Authentication, JWT | **Bearer-token auth:** 256-bit random tokens (only their SHA-256 is stored, so sessions can be revoked, unlike plain JWT), **PBKDF2-SHA256** password hashes, roles (admin), bans, rate limiting | Equivalent; Firebase / JWT: optional | `app/auth.py`, `routers/users.py` |
| Payments | Payment gateway sandbox | **Simulated escrow** with a mock wallet: full state machine, atomic money moves, disputes, automatic release | Equivalent (sandbox-style); Razorpay test mode: Planned | `services/escrow.py`, `services/wallet.py` |
| Data visualisation | Chart.js, Plotly | **Recharts** (React + D3): live bid bar chart, 7-day price history lines | Equivalent | `components/BidGraph.jsx`, `PriceHistory.jsx` |
| Version control | Git, GitHub | Git history, GitHub repository, auto-deploy on push | Used | `.git` |
| Blockchain (optional) | Ethereum, Hyperledger | Not used. The escrow timeline is already an append-only event log | Planned (anchor event hashes on a testnet) | n/a |
| Image processing | OpenCV, YOLO | **Pillow:** content-based image validation (real format sniffing, size limits), photo preparation; **Canvas / html-to-image:** JPEG frames of the page for the agent's vision | Equivalent; YOLO crop-quality grading: Planned | `app/storage.py`, `voice/screen.js` |
| Documents | n/a | **fpdf2 + uharfbuzz** PDF invoices with Noto fonts (₹, Kannada, Devanagari) | Used | `services/invoice.py` |
| Testing | n/a | **pytest** + FastAPI TestClient (55 tests); browser end-to-end checks (Playwright) during development | Used | `backend/tests` |

---

## 5. Architecture

### 5.1 System overview

```mermaid
flowchart LR
  subgraph Browser["Browser: React 18 SPA (Vite, Tailwind)"]
    UI["Pages: Auctions, Sell, Crop Price,<br/>AgriMart, Wallet, Payments, Admin"]
    I18N["i18n en / kn / hi"]
    VA["Voice agent client<br/>mic + screen frames + tool runner"]
  end
  subgraph Server["FastAPI server (Python 3.12, Uvicorn)"]
    REST["REST API /api/*"]
    WS["WebSocket rooms<br/>/api/ws/listings/{id}"]
    JOBS["Background workers<br/>auto-close, escrow release"]
    SVC["Services: listings, escrow, wallet,<br/>spam, mandi, invoice, shop, voice"]
  end
  DB[("SQLite / PostgreSQL<br/>SQLAlchemy ORM")]
  FILES[("Uploads<br/>photos, evidence")]
  GOV["data.gov.in<br/>Agmarknet API"]
  GEM["Google Gemini Live API<br/>audio + vision + function calling"]

  UI -- "HTTPS JSON, Bearer token" --> REST
  UI <-- "live bids, status" --> WS
  REST --> SVC --> DB
  SVC --> FILES
  JOBS --> SVC
  SVC -- "prices (cached 30 min)" --> GOV
  REST -- "mint single-use token" --> GEM
  VA <-- "WebSocket: audio, frames, tool calls" --> GEM
  VA -- "clicks / typing on the page" --> UI
```

**Key design choices**
- **One server process** serves the API, the WebSockets and the built React app (`frontend/dist`), so there is a single URL and no CORS.
- **The API key stays on the server.** The browser gets a **single-use, 30-minute Gemini token** locked to our model, system instructions and tool list, then talks to Gemini directly for low latency.
- **Every money and status change is an atomic conditional SQL `UPDATE`**, so two requests at once can never double-spend, double-release or race a dispute.
- **Graceful degradation:** WebSocket → polling; live mandi prices → clearly labelled sample prices; screen share → page snapshots on phones.

### 5.2 Request flow (a bid)

```mermaid
sequenceDiagram
  participant B as Buyer browser
  participant API as FastAPI
  participant L as Per-listing lock
  participant DB as Database
  participant R as WebSocket room
  participant F as Farmer + other viewers
  B->>API: POST /api/listings/1/bids {amount, quantity_kg} (Bearer token)
  API->>L: acquire lock(listing 1)
  API->>DB: validate (active, base price, qty, own total rises, not withdrawn)
  API->>DB: insert bid, then rank bidders by ₹/kg × kg
  API->>DB: notify previous leader "no longer top bidder"
  L-->>API: release
  API-->>B: 200 live payload
  API->>R: broadcast live payload
  R-->>F: {type: "update", bars, top_offer, history}
```

---

## 6. AI agent workflow (tool calling)

### 6.1 What the agent does
The farmer presses **Speak** and says, in any language, something like *"ಟೊಮೆಟೊ ಮೇಲೆ ಕೆಜಿಗೆ 22 ರೂಪಾಯಿ, 1200 ಕೆಜಿ ಬಿಡ್ ಮಾಡು"* (bid ₹22/kg for 1200 kg on the tomato). The agent opens the right page, finds the fields, types the values, reads the details back, asks "Shall I go ahead?", and only after a spoken *yes* presses **Bid**.

### 6.2 Agent loop

```mermaid
sequenceDiagram
  participant U as Farmer (voice)
  participant C as Browser agent client
  participant S as FastAPI /api/voice/token
  participant G as Gemini Live (LLM)
  participant P as Website (DOM)
  C->>S: POST /api/voice/token (signed in)
  S->>G: create single-use token (model + system prompt + 7 tools locked)
  S-->>C: token (30 min, uses = 1)
  C->>G: connect (WebSocket) with token
  loop every ~1 s
    C->>G: screen frame (JPEG) + mic audio (16 kHz PCM)
  end
  U->>G: "Bid 22 rupees per kilo for 1200 kilos on the tomato"
  G->>C: tool call go_to_page("all_auctions") / click(x, y, "Tomato card")
  C->>P: snap to the nearest real element, click it, show a ring
  C-->>G: tool result {status: "ok", clicked: "Tomato"}
  G->>C: type_text(x, y, "Your price", "22") and type_text(…, "kg", "1200")
  G-->>U: (speaks) "₹22 per kg × 1,200 kg = ₹26,400. Shall I go ahead?"
  U->>G: "Yes"
  G->>C: click(x, y, "Bid", user_confirmed = true)
  C->>P: guard passes (button has data-confirm) → click
  C-->>G: {status: "ok"}
  G-->>U: "Done, you are the top bidder."
```

**Perceive → plan → act → verify:** Gemini sees a frame of the tab about once a second (screen sharing on computers; a rendered page snapshot on phones). It plans the next step, calls a tool, and checks the next frame to confirm the action worked. If it didn't, it retries another way or asks the user.

### 6.3 Tools (function declarations)

| Tool | Arguments | What the client does |
|---|---|---|
| `click` | `x`, `y` (0–1000), `target`, `user_confirmed` | Snaps to the nearest clickable element, preferring one whose name matches `target`; refuses buttons marked `data-confirm` unless `user_confirmed` is true; refuses points outside the picture ("scroll first") |
| `type_text` | `x`, `y`, `target`, `text`, `press_enter`, `user_confirmed` | Finds the nearest field; types, or chooses a dropdown option by fuzzy match; fires React input events |
| `scroll` | `direction`, `amount` | Scrolls the page |
| `go_to_page` | `page` (home, all_auctions, sell, crop_prices, agrimart, rewards, my_listings, my_bids, my_orders, chats, wallet, payments, admin) | Client-side navigation |
| `go_back` | none | Browser back |
| `press_key` | `key`, `user_confirmed` | Escape / Tab / Enter (Enter can be guarded) |
| `stop_assistant` | none | Ends the session |

**Guardrails**
- **Confirmation:** these actions need a spoken yes, enforced in code by the `data-confirm` attribute plus `user_confirmed`: placing or withdrawing a bid, cancelling a listing, Start Bidding, choosing a buyer, Accept current deal, Deal fell through, Pay, Confirm delivery, Submit complaint, wallet withdrawal, orders and admin actions (ban, settle dispute, products).
- **Truthfulness rule** in the system prompt: only state prices, bids, stock and names visible on screen.
- **Locked token:** the browser cannot change the model, prompt or tools; one use; 30 minutes; rate limited (6 per minute).
- **Privacy:** the prompt includes the user's name and location, never the phone number.

### 6.4 Agents and automated workers in the system

KrishiNexa is a **hybrid agentic system**: one LLM agent for people, plus rule-based autonomous workers that keep the marketplace moving without anyone pressing a button. They cooperate through shared state (the database) and events (WebSocket broadcasts and notifications).

| Agent / worker | Type | Trigger | Responsibility | Code |
|---|---|---|---|---|
| **Voice Task Agent** | LLM (Gemini Live) with tool calling | User speaks | Understands any language, navigates, fills forms, confirms important actions | `services/voice.py`, `voice/tools.js` |
| **Auction Closer** | Autonomous background worker | Every 15 s | Closes expired auctions, notifies farmers, reminds them to choose a buyer | `main.py`, `services/listings.py` |
| **Escrow Release Worker** | Autonomous background worker | Every 15 s | Releases held payments when the complaint window ends | `services/escrow.py: auto_release_due` |
| **Notifier / Outbid Watcher** | Event-driven | On each bid / deal change | "No longer top bidder", selected / backup, payment and dispute updates; WebSocket broadcast | `routers/listings.py`, `services/escrow.py` |
| **Remainder Re-lister** | Event-driven | When a part sale is paid | Creates a new auction for the unsold kg and tells earlier bidders | `services/listings.py: open_remainder` |
| **Trust Scorer** | Rule-based model | On every read | Spam rates for bidders and farmers | `services/spam.py` |
| **Price Advisor** | Statistical model | Sell form | Suggested base price from today's Agmarknet data | `services/mandi.py: suggest_price` |

**Planned LangGraph multi-agent version** (design; not in the code yet):

```mermaid
flowchart TD
  U["User voice / text"] --> R{"Router agent<br/>(intent + language)"}
  R -->|"sell / bid / pay"| T["Website Task agent<br/>(current Gemini tools)"]
  R -->|"what price?"| P["Price Analyst agent<br/>Agmarknet + XGBoost forecast"]
  R -->|"is this buyer safe?"| S["Trust agent<br/>spam rate, history"]
  R -->|"crop problem"| A["Agronomy agent<br/>photo → YOLO disease / grade"]
  P --> T
  S --> T
  T --> H{"Human-in-the-loop<br/>confirmation node"}
  H -->|"yes"| X["Execute tool"]
  H -->|"no"| R
```

---

## 7. Real-time bidding over WebSockets

- **Endpoint:** `ws(s)://<host>/api/ws/listings/{listing_id}`. There is one **room** per listing; everyone viewing that listing (farmer and bidders) joins it.
- **On connect**, the server sends the current state. **After every change** (new bid, withdrawal, close, accept-now, buyer chosen, payment held / released, dispute settled) it **broadcasts** the new state to the room.
- **Thread-safe broadcast:** synchronous endpoints run in worker threads and hand messages to the event loop with `run_coroutine_threadsafe`.
- **Keep-alive:** the client pings; dead sockets are dropped.
- **Fallback:** if the WebSocket cannot connect (for example behind a proxy that blocks upgrades), the page **polls every 4 s** and shows "auto-refresh" instead of "LIVE".
- **Concurrency:** a per-listing lock processes bids on one listing one at a time, so the ranking and outbid notices are always consistent.

Message format:
```json
{
  "type": "update",
  "listing_id": 1,
  "status": "active",
  "closes_at": "2026-12-02T05:06:00Z",
  "base_price": 18.0,
  "quantity_kg": 1200.0,
  "top_bid": 22.0,
  "top_offer": {"amount": 22.0, "quantity_kg": 1200.0, "total": 26400.0},
  "bidder_count": 5,
  "bars": [{"bidder_id": 5, "name": "Ravi Kumar", "label": "Ravi Kumar", "amount": 22.0, "quantity_kg": 1200.0,
            "total": 26400.0, "rank": 1, "is_top": true, "first_bid_at": "…", "last_bid_at": "…"}],
  "history": [{"id": 41, "bidder_id": 5, "name": "Ravi Kumar", "amount": 22.0, "quantity_kg": 1200.0,
               "total": 26400.0, "withdrawn": false, "created_at": "…"}]
}
```

The **voice agent** uses a second WebSocket, browser ↔ Gemini Live (audio, frames and tool calls in both directions).

---

## 8. AI / ML and data logic

| Component | Method | Details |
|---|---|---|
| **Voice task agent** | Large multimodal LLM with function calling (Gemini Live) | System prompt with page map, rules and safety; 7 tools; sliding-window context compression for long sessions; audio in/out transcription shown as captions |
| **Suggested base price** | Statistical estimator | For crop *c* in state *s* today: mean of Agmarknet **modal** prices over all reporting mandis, ÷ 100 (quintal → kg); also min/max and the number of markets; India-wide mean if the state has no report; crop-name mapping (e.g. Rice → Paddy, Chilli → Green Chilli, so expensive dry chillies don't distort the mean) |
| **Ranking** | Deterministic | Score = ₹/kg × kg; tie → earliest bid |
| **Spam / trust score** | Rule-based model | Bidder = auctions withdrawn ÷ auctions bid on × 100; Farmer = listings cancelled ÷ listings posted × 100; "New" with no history; colour bands < 10 %, < 30 %, ≥ 30 % |
| **Multilingual NLP** | LLM + i18n + text shaping | Gemini handles speech in Indian languages; the UI has 633 translated strings; HarfBuzz shapes Kannada/Devanagari in invoices |
| **Image validation** | Pillow | Real format detection (JPG/PNG/WEBP), not by file name; size limits; uploads renamed |

There is **no trained ML model in this version**; the planned XGBoost price forecaster and the YOLO quality grader are described in the [roadmap](#19-limitations-and-roadmap), with the data they would use.

---

## 9. Escrow payments and disputes

```mermaid
stateDiagram-v2
  [*] --> AWAITING_PAYMENT: farmer chooses buyer / accepts deal
  AWAITING_PAYMENT --> CANCELLED: farmer "deal fell through" (next backup gets a new payment)
  AWAITING_PAYMENT --> PAYMENT_HELD: buyer pays from wallet
  PAYMENT_HELD --> COMPLETED: buyer confirms delivery (DELIVERED event)
  PAYMENT_HELD --> COMPLETED: no complaint within 48 h (auto-release)
  PAYMENT_HELD --> DISPUTED: buyer raises a problem (money frozen)
  DISPUTED --> COMPLETED: admin releases full amount
  DISPUTED --> REFUNDED: admin refunds full amount (next backup gets the deal)
  DISPUTED --> PARTIALLY_SETTLED: admin splits (e.g. ₹500 back, ₹4,500 released)
  COMPLETED --> [*]
  REFUNDED --> [*]
  PARTIALLY_SETTLED --> [*]
```

- **Buyer screens:** Pay now, "₹X HELD IN ESCROW", Confirm delivery, Raise a problem (reason, explanation, photos), View transaction.
- **Farmer screens:** escrow status, "Receive shortly", dispute notification and a reply form (text and photos), "Payment received".
- **Admin panel:** review disputes (both sides' evidence, contacts, timeline), then Release payment, Full refund or Partial settlement.
- **When money is released** (fully or partly), the sale is finalised: listing sold, 10% reward coupon, leftover kg re-auctioned, invoice available.
- **Money handling:** integer **paise**; every movement is a `WalletTxn` with the balance after it; debits use `UPDATE … WHERE balance >= amount`; status changes use `UPDATE … WHERE status IN (…)`.

Demo example (in the seed data): 100 kg onions for ₹5,000. The buyer reports 10 kg damaged, and the admin refunds ₹500 and releases ₹4,500, leaving the payment **PARTIALLY_SETTLED**.

---

## 10. Database schema and sample data

- **Models:** `backend/app/models.py` (SQLAlchemy 2).
- **PostgreSQL DDL:** `backend/schema.sql` (generated from the models).
- **Sample data:** `python seed.py` (or `AUTO_SEED=true` on first start).

```mermaid
erDiagram
  USERS ||--o{ LISTINGS : sells
  USERS ||--o{ BIDS : places
  LISTINGS ||--o{ BIDS : receives
  LISTINGS ||--o{ SELECTIONS : "buyer + backups"
  SELECTIONS ||--o| PAYMENTS : "escrow for"
  PAYMENTS ||--o{ PAYMENT_EVENTS : timeline
  PAYMENTS ||--o| DISPUTES : may_have
  USERS ||--o{ WALLET_TXNS : wallet
  LISTINGS ||--o{ MESSAGES : deal_chat
  USERS ||--o{ NOTIFICATIONS : receives
  USERS ||--o{ COUPONS : earns
  USERS ||--o{ ORDERS : buys
  PRODUCTS ||--o{ ORDERS : in
  LISTINGS ||--o| LISTINGS : "remainder of"
  USERS ||--o{ AUTH_SESSIONS : signed_in

  USERS {
    int id PK
    string name
    string email UK
    string phone
    string password_hash
    bool is_admin
    int wallet_paise
    bool is_banned
  }
  LISTINGS {
    int id PK
    int farmer_id FK
    string crop_name
    float quantity_kg
    float base_price
    datetime closes_at
    string status
    int parent_id FK
  }
  BIDS {
    int id PK
    int listing_id FK
    int bidder_id FK
    float amount
    float quantity_kg
    bool withdrawn
  }
  SELECTIONS {
    int id PK
    int listing_id FK
    int bidder_id FK
    string rank
    string status
    float price_per_kg
    float quantity_kg
  }
  PAYMENTS {
    int id PK
    int selection_id FK
    int buyer_id FK
    int farmer_id FK
    int amount_paise
    string status
    datetime release_at
    int released_paise
    int refunded_paise
  }
  DISPUTES {
    int id PK
    int payment_id FK
    string reason
    string description
    string farmer_response
    string outcome
  }
  WALLET_TXNS {
    int id PK
    int user_id FK
    string kind
    int amount_paise
    int balance_after_paise
  }
```

**Sample data** (all fake; emails are demo-only and nothing is sent to them):
- **10 demo accounts plus an admin**, each with their own selling, bidding, spam and wallet history.
- **35 listings** in every state: live, closed, deal in progress, sold, part-sold with a re-listed remainder, cancelled.
- **Escrow** in every state: awaiting payment, held, disputed, partially settled, completed.
- **43 AgriMart products**, coupons, orders and deal chats.

| Account | Email | Password | Shows |
|---|---|---|---|
| Ramesh Gowda (farmer) | `ramesh.kndemo@gmail.com` | `Ramesh@123` | Closed tomato to choose a buyer; ₹5,000 onion deal **disputed** by Priya |
| Lakshmi Devi (farmer) | `lakshmi.kndemo@gmail.com` | `Lakshmi@123` | Live tomato with 5 bidders and their spam rates; **₹43,200 held** (Receive shortly) |
| Suresh Patil (farmer) | `suresh.kndemo@gmail.com` | `Suresh@123` | Sold banana, coupon `KN10-DEMO7Q`, invoice; potato **awaiting payment** |
| Anil Sharma (trader) | `anil.kndemo@gmail.com` | `Anil@1234` | Paid into escrow: Confirm delivery / Raise a problem |
| Ravi Kumar (trader) | `ravikumar.kndemo@gmail.com` | `RaviK@123` | Many bids, invoice in My Bids |
| Ravi Shankar | `ravishankar.kndemo@gmail.com` | `RaviS@123` | High spam rate (42.9 % bidder, 50 % farmer) |
| Priya Nair (trader) | `priya.kndemo@gmail.com` | `Priya@123` | Her ₹5,000 frozen in the dispute |
| Mohan Das (farmer) | `mohan.kndemo@gmail.com` | `Mohan@123` | 66.7 % farmer spam rate, a good ban demo |
| Kavya Reddy (farmer) | `kavya.kndemo@gmail.com` | `Kavya@123` | Part sale + re-listed remainder; live onion for **Accept current deal** |
| Imran Khan (trader) | `imran.kndemo@gmail.com` | `Imran@123` | Chosen buyer: **Pay ₹10,200 now** |
| Admin | `admin.kndemo@gmail.com` | `Admin@2026` (`ADMIN_PASSWORD` overrides) | Disputes, bans, stats, AgriMart |

---

## 11. Repository structure

```
krishinexa/
├── README.md
├── render.yaml / render-permanent.yaml   # Render Blueprints (free demo / paid with disk)
├── docs/
│   ├── screenshots/                      # images used in this README
│   ├── diagrams/                         # the Mermaid diagrams below as PNG (for slides)
│   └── demo/krishinexa-demo.mp4          # demonstration video
├── backend/
│   ├── requirements.txt                  # Python dependencies (pinned)
│   ├── .env.example                      # all settings, documented
│   ├── schema.sql                        # PostgreSQL DDL generated from the models
│   ├── seed.py                           # demo data (accounts, auctions, escrow, products)
│   ├── seed_assets/                      # crop & product photos + CREDITS.md
│   ├── tests/test_api.py                 # 55 API tests
│   └── app/
│       ├── main.py                       # app, routers, background workers, serves the built frontend
│       ├── config.py  database.py  models.py  auth.py  realtime.py  ratelimit.py  storage.py
│       ├── routers/                      # users, listings & bids, selections, payments, wallet, invoices,
│       │                                 # notifications, prices, shop, rewards, chats, voice, admin
│       ├── services/                     # listings, escrow, wallet, spam, mandi, invoice, voice, shop, rewards, labels
│       └── assets/fonts/                 # Noto Sans (+ Kannada, Devanagari), OFL licence
└── frontend/
    ├── package.json                      # JavaScript dependencies
    ├── public/voice-capture-worklet.js   # microphone AudioWorklet (16 kHz PCM)
    ├── dist/                             # built site (committed so the server needs no Node)
    └── src/
        ├── pages/                        # Home, ListingPage, SellCrop, CropPrice, AgriMart, Wallet, Payments, Admin, …
        ├── components/                   # BidGraph, BidPanel, EscrowPanel, SelectionPanel, VoiceAgent, …
        ├── voice/                        # audio.js, screen.js, tools.js (agent client)
        ├── hooks/                        # useLiveListing (WebSocket + fallback), useFetch (+ prefetch cache)
        ├── context/IdentityContext.jsx   # sign-in state
        └── i18n/                         # en.js, kn.js, hi.js
```

---

## 12. Run it locally

**You need:** Python 3.11+ ([python.org](https://www.python.org/downloads/), tick "Add python.exe to PATH" on Windows), Node.js LTS ([nodejs.org](https://nodejs.org)), and Git. Chrome or Edge is recommended for the voice agent.

```bash
git clone https://github.com/<you>/<repo>.git
cd <repo>

# 1) Backend
cd backend
python -m pip install -r requirements.txt
cp .env.example .env          # then edit .env: GEMINI_API_KEY (voice), DATA_GOV_API_KEY (live prices), both optional
python seed.py                # demo data; run again any time to reset
python -m uvicorn app.main:app --port 8000
```

```bash
# 2) Frontend (second terminal). The built site is already in frontend/dist; rebuild after changes:
cd frontend
npm install
npm run build                 # the backend serves frontend/dist at http://localhost:8000
# or, for hot reload while developing: npm run dev  ->  http://localhost:5173 (calls the API on :8000)
```

Open **http://localhost:8000**, sign in with a demo account (section 10), and try the walkthrough:
1. 🌐 → ಕನ್ನಡ / हिन्दी: the whole site switches instantly.
2. As **Ravi Kumar**, open Lakshmi's Tomato and bid a price and kg; watch the graph update in another tab (WebSocket).
3. As **Lakshmi**, open the same listing: the bidders' spam rates show, and **Accept current deal** is available.
4. As the buyer, **Pay now** → "HELD IN ESCROW" → **Confirm delivery** → the farmer's **Wallet** shows the payment.
5. As **Admin**, go to Admin → **Disputes** → Priya vs Ramesh → **Partial settlement** ₹500.
6. Press **Speak** (needs `GEMINI_API_KEY`, a microphone, and screen sharing of "This tab").

**Upgrading from an older version:** run `python seed.py` again. The server stops with a clear message if the database is from an older schema.

---

## 13. Environment configuration

All settings live in `backend/.env`; see `backend/.env.example`, which documents every key. Never commit `.env` (it is in `.gitignore`).

```ini
# Database (SQLite by default; PostgreSQL: postgresql+psycopg://user:pass@host:5432/krishinexa)
DATABASE_URL=sqlite:///./krishinexa.db
UPLOAD_DIR=./uploads

# Live mandi prices (data.gov.in -> My Account -> API key). Empty = labelled sample prices.
DATA_GOV_API_KEY=
MANDI_STATE=Karnataka

# Voice agent (Google AI Studio key). Server-side only; browsers receive a single-use token.
GEMINI_API_KEY=
GEMINI_LIVE_MODEL=gemini-3.8-live
VOICE_SESSION_MINUTES=30

# Auth and admin
SESSION_DAYS=30
ADMIN_EMAIL=admin.kndemo@gmail.com
ADMIN_PASSWORD=Admin@2026        # change before seeding a public site

# Marketplace rules
MIN_AUCTION_MINUTES=1
MAX_AUCTION_DAYS=7
ESCROW_RELEASE_HOURS=48          # 0.05 = 3 minutes for demos
BID_RATE_LIMIT_COUNT=5
BID_RATE_LIMIT_SECONDS=10

# Hosting
AUTO_SEED=                       # true = load demo data on first start (Render)
SESSION_IN_URL=                  # only behind proxies that strip the Authorization header
CORS_ORIGINS=http://localhost:5173
```

---

## 14. API documentation

Interactive docs are at **`/docs`** (Swagger UI) and **`/redoc`**, with the OpenAPI JSON at `/openapi.json`. Authentication is `Authorization: Bearer <token>`, where the token comes from `/api/auth/login` or `/api/auth/signup`. Errors are `{"detail": "message"}` or `{"detail": {"message", "field" | "code"}}`.

| Group | Method & path | Purpose |
|---|---|---|
| **Auth** | `POST /api/auth/signup` · `POST /api/auth/login` · `POST /api/auth/logout` · `GET /api/auth/me` | Gmail-only accounts, sessions, the current user (with wallet and spam rates) |
| **Config** | `GET /api/config` · `GET /api/health` | Public settings for the UI; health check |
| **Listings** | `GET /api/listings` · `POST /api/listings` (multipart) · `GET /api/listings/mine` · `GET /api/listings/{id}` · `POST /api/listings/{id}/cancel` · `GET /api/listings/{id}/bidder-spam` | Browse, create (photo), my listings, detail with live data, cancel, bidders' spam rates (owner only) |
| **Bids** | `POST /api/listings/{id}/bids` `{amount, quantity_kg}` · `POST /api/listings/{id}/bids/withdraw` · `GET /api/bids/mine` | Place, withdraw, my bids with deal and payment status |
| **Deal selection** | `GET/POST /api/listings/{id}/selection` · `POST …/selection/accept-now` · `POST …/selection/decline` | Choose buyer and backups, accept the top offer early, deal fell through |
| **Escrow** | `GET /api/listings/{id}/payment` · `POST …/payment/pay` · `POST …/payment/confirm` · `POST …/payment/dispute` (multipart: reason, description, photos) · `POST …/payment/dispute/response` · `GET /api/payments/mine` | Buyer and farmer escrow actions and dashboards |
| **Wallet** | `GET /api/wallet` · `POST /api/wallet/deposit` · `POST /api/wallet/withdraw` `{amount}` | Mock wallet |
| **Invoice** | `GET /api/listings/{id}/invoice` | PDF (farmer / buyer only) |
| **Crop prices** | `GET /api/prices?state=` · `GET /api/prices/commodities` · `GET /api/prices/search?q=` · `GET /api/prices/history` · `GET /api/prices/suggest?crop=&location=` | Agmarknet data, search, 7-day history, suggested price |
| **Chat** | `GET /api/chats` · `GET /api/chats/unread` · `GET/POST /api/chats/{listing}/{buyer}` | Deal chat |
| **Notifications** | `GET /api/notifications` · `POST /api/notifications/{id}/read` · `POST /api/notifications/read-all` | Bell |
| **AgriMart / Rewards** | `GET /api/shop/products` · `POST /api/shop/orders` · `GET /api/shop/orders/mine` · `GET /api/rewards` | Shop, orders, coupons |
| **Voice agent** | `GET /api/voice/status` · `POST /api/voice/token` | Is voice enabled; mint a single-use Gemini Live token |
| **Admin** (admin only) | `GET /api/admin/stats` · `GET /api/admin/users` · `POST /api/admin/users/{id}/ban` `{reason}` · `POST …/unban` · `GET /api/admin/disputes` · `POST /api/admin/disputes/{id}/resolve` `{outcome: release\|refund\|partial, refund_amount, note}` · `GET /api/admin/listings` · products CRUD · orders + status | Moderation, disputes, catalogue |
| **WebSocket** | `GET /api/ws/listings/{id}` (upgrade) | Live auction room (section 7) |

Example:
```bash
TOKEN=$(curl -s -X POST localhost:8000/api/auth/login -H 'Content-Type: application/json' \
  -d '{"email":"ravikumar.kndemo@gmail.com","password":"RaviK@123"}' | python -c "import sys,json;print(json.load(sys.stdin)['token'])")
curl -s -X POST localhost:8000/api/listings/1/bids -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' -d '{"amount": 22, "quantity_kg": 1200}'
```

---

## 15. Testing

```bash
cd backend
python -m pytest -q          # 55 tests
```

The tests cover:
- sign-up rules (Gmail only, password strength) and login, plus admin-only access;
- bidding rules, ranking by total, outbid notices, withdrawal and spam rates;
- accept-now, part sales and re-listing;
- the escrow flow: pay, insufficient funds, confirm, automatic release, the dispute flow with photos, partial and full refunds with backup promotion;
- bans and cleanup, the wallet, invoice PDF content, the AgriMart coupon and stock;
- chat permissions, the suggested price, and the voice token being locked.

During development the full website was also checked in a real browser (Playwright) through every workflow: about 136 checks plus 34 for the voice-agent tools.

---

## 16. Deployment

- **Render (free):** connect the GitHub repo, then **New → Blueprint** (uses `render.yaml`), and enter `GEMINI_API_KEY` and, optionally, `DATA_GOV_API_KEY`. Or create a **Web Service**:
  - Runtime: Python 3
  - Build: `pip install -r backend/requirements.txt`
  - Start: `cd backend && python -m uvicorn app.main:app --host 0.0.0.0 --port $PORT --proxy-headers --forwarded-allow-ips='*'`
  - Health check: `/api/health`
  - Environment: `PYTHON_VERSION=3.12.11`, `AUTO_SEED=true`, `ADMIN_PASSWORD=<yours>`
- The free plan wipes data on restart (the demo data reloads automatically). `render-permanent.yaml` adds a 1 GB persistent disk on a paid plan.
- After frontend changes, run `npm run build` and commit `frontend/dist`.
- Keep **one** server process: WebSocket rooms, locks and rate limits are in memory.

---

## 17. Datasets, sources and attribution

| Data / asset | Source | Licence / terms | Used for |
|---|---|---|---|
| **Current daily mandi prices** | data.gov.in: "Current Daily Price of Various Commodities from Various Markets (Mandi)", Agmarknet, Ministry of Agriculture & Farmers Welfare. Resource `9ef84268-d588-465a-a308-a864a43d0070` | [Government Open Data License – India](https://data.gov.in/government-open-data-license-india) | Crop Price page, suggested base price |
| **Variety-wise daily market prices** | data.gov.in, Agmarknet. Resource `35985678-0d79-46b4-9ed6-6f13308a1d24` | GODL-India | 7-day price history |
| **Crop photos** | [Fruits-360 "multiple fruits"](https://github.com/fruits-360/fruits-360-multi) by Mihai Oltean | CC BY-SA 4.0 (cropped and resized; same licence) | Demo listing photos, `backend/seed_assets/crops/CREDITS.md` |
| **AgriMart product photos** | Public GitHub projects (each listed with its link) and ImageNet samples | **No licence given: private demo only**; replace before public launch | `backend/seed_assets/products/CREDITS.md` |
| **Fonts** | Noto Sans, Noto Sans Kannada, Noto Sans Devanagari (Google / Noto project) | SIL Open Font License 1.1 (`app/assets/fonts/OFL.txt`) | PDF invoices |
| **LLM** | Google Gemini Live API | Google API terms | Voice agent |
| **Demo people, prices, products** | Made up for the demo | n/a | Seed data |

If live prices cannot be reached (no key, or no internet), the site shows **clearly labelled sample prices**.

---

## 18. Security and privacy

- **Passwords:** PBKDF2-SHA256 with a per-user salt. **Sessions:** random 256-bit tokens; only their SHA-256 is stored; they can be revoked (sign-out, ban).
- **Brute-force protection:** rate limits on login, sign-up, bids, orders, disputes and voice tokens, keyed by user or client IP (proxy-aware).
- **Authorization** is checked on the server for every action: owner-only endpoints, buyer-only payment actions, admin-only routes, and contact details shown only to the chosen buyer and the farmer.
- **Uploads:** validated by content, size-limited, renamed, and served with a restrictive Content-Security-Policy.
- **Money:** atomic, conditional updates; integer paise; a full audit trail (`wallet_txns`, `payment_events`).
- **Secrets:** API keys live only in `.env` or the host's environment; the Gemini key never reaches the browser.
- **Voice privacy:** audio and page frames go to Google only while the assistant is on (the panel says so); phone numbers are never sent.

---

## 19. Limitations and roadmap

**Current limitations (honest list)**
- The wallet and escrow are **simulated**: no real money, bank, UPI or KYC.
- SQLite by default (PostgreSQL-ready but not tested here); a single server process.
- The voice agent was built and tested against the website without the real Gemini service, because the development sandbox could not reach Google. It needs a real test with your API key.
- Server messages (notifications) are English only; the translations should be checked by native speakers.
- AgriMart photos are for the demo only. There is no email or SMS, and no "forgot password" yet.

**Roadmap (planned technologies)**

| Planned | Technology | Plan |
|---|---|---|
| Price forecasting | **XGBoost / scikit-learn** | Train on Agmarknet history (crop, state, mandi, date, arrivals, season) to predict next-week modal price; show "expected price in 7 days" beside the suggested price |
| Crop grading | **YOLOv8 + OpenCV** | Detect defects and size from the listing photo, then suggest the quality grade and flag mismatched photos in disputes |
| Multi-agent orchestration | **LangGraph** (or CrewAI) | Router → Task, Price Analyst, Trust and Agronomy agents, with a human-in-the-loop confirmation node (§6.4) |
| Indian speech services | **Bhashini ASR/TTS, AI4Bharat IndicTrans2, Whisper** | Fallback speech pipeline for low-bandwidth phones; translate notifications and chats into the user's language |
| Maps | **Leaflet + OpenStreetMap** | Map of listings and nearest mandis; distance-aware bidding |
| Payments | **Razorpay / Cashfree test mode** | Replace the mock wallet with a real payment-gateway sandbox and escrow-style settlement |
| Auth | **Firebase Auth / OTP** | Phone OTP sign-in for farmers without Gmail |
| Ledger | **Hyperledger / Ethereum testnet** | Anchor escrow event hashes for a tamper-evident trail |
| Scale | **PostgreSQL + Redis** | Shared WebSocket pub/sub and rate limits across several servers |

---

## 20. Presentation outline (for the PPT)

| # | Slide | Content (from this README) | Visual |
|---|---|---|---|
| 1 | **Title** | KrishiNexa: live crop auctions, escrow and a voice AI agent for Indian farmers | Logo, `01-home.png` |
| 2 | **Problem** | Middlemen, no price visibility, low digital literacy, trust gap, fake bids | Icons |
| 3 | **Solution** | The table in section 1 | Screenshot grid |
| 4 | **Demo** | 80 s video | `docs/demo/krishinexa-demo.mp4` |
| 5 | **Live bidding** | WebSockets, ₹/kg × kg ranking, outbid alerts, accept early | `02-live-bidding.png`, `docs/diagrams/02-bid-sequence.png` |
| 6 | **AI voice agent** | Any language, 7 tools, perceive → plan → act → verify, spoken confirmation | `docs/diagrams/03-voice-agent-loop.png`, tool table |
| 7 | **Agents and automation** | LLM agent + autonomous workers; planned LangGraph multi-agent | Table 6.4, `docs/diagrams/04-multi-agent-plan.png` |
| 8 | **Market intelligence** | Agmarknet prices, suggested price, spam / trust score | `05-crop-prices.png`, `04-sell-suggested-price.png` |
| 9 | **Trust: escrow and disputes** | State machine, ₹5,000 onion example | `docs/diagrams/05-escrow-states.png`, screenshots `08`, `09`, `10` |
| 10 | **Inclusion** | Kannada / Hindi UI, voice in any language, mobile-first | `14`, `15` screenshots |
| 11 | **Architecture** | React · FastAPI · WebSockets · DB · Gemini · data.gov.in | `docs/diagrams/01-architecture.png`, `06-database-er.png` |
| 12 | **Tech stack** | Section 4 table (Used / Equivalent / Planned) | Table |
| 13 | **Security and reliability** | Hashing, revocable tokens, atomic money moves, rate limits, 55 tests | Bullets |
| 14 | **Impact and business model** | Better prices for farmers, verified buyers, AgriMart margin and rewards | Numbers |
| 15 | **Roadmap** | XGBoost, YOLO, LangGraph, Bhashini, maps, real payments | Section 19 table |
| 16 | **Thank you / Q&A** | Repo link, demo accounts | QR code to the repo |

---

*KrishiNexa is a prototype built for a hackathon. Demo accounts and passwords are public on purpose; change `ADMIN_PASSWORD` and replace the demo product photos before any real use.*
