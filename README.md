# TRADEWISE

**TRADEWISE** is a multi-user trading education, market intelligence, stock research, portfolio analytics, smart alerts, paper trading, and grounded AI research platform built for **Indian (`NSE` / `BSE` · `INR ₹`)** and **United States (`NYSE` / `NASDAQ` · `USD $`)** equity markets.

> **Important Disclosure & Data Transparency:**  
> - TRADEWISE defaults to `DATA_LICENSE_MODE=sample` so the entire platform runs cleanly offline with explicitly labelled historical sample datasets and **never** presents sample data as live market prices.  
> - **No real-money brokerage order execution** is enabled. Paper trading uses deterministic virtual-money simulation with `Decimal` accounting and immutable ledgers.  
> - All research, screeners, SIP projections, alerts, and AI Studio outputs are strictly educational and analytical—never personalized investment advice or guaranteed return forecasts.

---

## Platform Architecture & Completed Six-Phase Modules (`38 / 38` Milestones)

| Phase | Module Suite | Key Capabilities |
|---|---|---|
| **Phase 1** | **Core Trading Platform** (`v1.0.0-phase1`) | Argon2id + HttpOnly Cookie Auth, CSRF/Origin protection, Email Verification & Password Reset, Session Revocation, IN/US Market Dashboard, TradingView Lightweight Charts (Candlestick, Line, Volume, 7 indicators incl. SMA/EMA/RSI/MACD/Bollinger/VWAP/ATR), User-Isolated Watchlists, Multi-Currency Paper Trading Engine (`INR` / `USD` isolated, Market & Limit long-only orders, `Decimal` ledger), 3-Level Trading Academy (9 modules, 36 lessons, chart labs, quizzes, streaks, 24-term glossary), `Decimal` Risk Management Calculator, Personal Trading Journal, and Historical Strategy Backtesting (SMA, EMA, RSI, Bollinger). |
| **Phase 2** | **Real Market Data, Stock Workstation & Fundamentals** | Resilient `MarketDataEngine` (TTL `QuoteCache`, per-provider token-bucket rate limiter, exponential backoff, circuit breaker, strict OHLCV validator, idempotent historical sync, provider health snapshots), personal-mode Upstox India & Alpaca US adapters with Fernet-encrypted token vault, authenticated WebSocket hub (`/api/v1/ws/markets`) with REST polling fallback & intraday timeframe gating, 4-pillar desktop rail + 5-tab mobile bottom nav + `⌘K` Command Palette, `/stocks/:symbol` Stock Workstation, separate `FundamentalsProvider` (SEC EDGAR US + Upstox Personal + Sample), Annual/Quarterly & Consolidated/Standalone Financial Statements (`M2.3`), Cited Research, Peer Comparison, and `/markets` Stock Screener & Sector Breadth (`M2.4`). |
| **Phase 3** | **Portfolio Analytics & Investment Planning** | Currency-isolated `/portfolio` dashboard (`INR` vs. `USD`), portfolio vs. benchmark (`NIFTY50` / `SPX`) equity curve, sector & holding allocation, Herfindahl-Hirschman Index (HHI) diversification rating, drawdown & simulated fee/slippage attribution, Target Allocation Rebalancer drift table, multi-scenario `Decimal` SIP & Goal Planner (Conservative/Moderate/Optimistic, step-up, inflation adjustment, required monthly SIP solver, actual vs. projected progress), and visibly separated Manual Tracked Holdings. |
| **Phase 4** | **Market News & Events Intelligence** | Attributed `/news` 3-column financial wire separating official exchange/central-bank filings from editorial news, symbol/market/category/watchlist filtering, safe XML RSS/Atom parser with deduplication & optional FastAPI lifespan auto-refresh scheduler, Earnings & Corporate Actions calendar, India/US/Global Macro Economic calendar (`RBI MPC`, `FOMC`, `CPI`, `GDP`, `NFP`), and live company news & events inside `/stocks/:symbol` `News & Filings`. |
| **Phase 5** | **Smart Alerts & Installable Mobile PWA** | User-isolated `/alerts` engine supporting 12 rule types (Price Above/Below, % Move, Volume Spike, RSI Above/Below, EMA/SMA Crossover, Watchlist Move, Portfolio Drawdown, Earnings Event, Market News, and owner-only Provider Token Expiry), cooldowns, deduplication, stale-price suppression, UTC quiet hours, hourly frequency cap, Top-Bar unread Bell inbox, Fernet-encrypted opt-in VAPID Web Push subscriptions, and installable Mobile PWA (`manifest.webmanifest`, Navy/Teal PNG icons, offline banner, and `NetworkOnly` live-quote/auth Service Worker with offline Trading Academy caching). |
| **Phase 6** | **AI Research Studio & Intelligent Trading Companion** | Dedicated `/research` Studio + global `Ask AI` slide-over Copilot drawer, backend-only `LLMProvider` abstraction (`DeterministicGroundedProvider` zero-key default + `GeminiLLMProvider` + `OpenAICompatibleLLMProvider`), strict 4-tier provenance separation (Verified Source Facts → Calculated Values → Bullish/Neutral/Bearish Scenarios with invalidation levels → Analytical Interpretations), 6-dimension Company Quality Radar, 20-bar z-score Price/Volume/Gap Anomaly Detector, Illustrative `Decimal` Position Sizing Bridge, Peer & Backtest Strategy Comparisons, Market Regime Intelligence, Personal Trading Coach (Journal + Paper Trades + Academy recommendations), prompt-injection guardrails, daily per-user quotas, and one-click export of saved briefs to Trading Journal. |

---

## Technology Stack

- **Frontend:** React 19, TypeScript, Vite 6, Tailwind CSS, React Router, TradingView Lightweight Charts, Lucide Icons, Vitest + React Testing Library.
- **Backend:** Python 3.11–3.13, FastAPI, Pydantic v2, async SQLAlchemy 2.0, Alembic (14 linear migrations, **53 normalized tables**), `httpx`, `argon2-cffi`, `cryptography` (Fernet), Pytest + Ruff.
- **Database:** SQLite (`aiosqlite`) out of the box for zero-friction local development; PostgreSQL 16+ (`asyncpg`) ready via `DATABASE_URL` and `docker-compose.yml`.

---

## Repository Structure

```text
TRADEWISE/
├── backend/
│   ├── alembic/versions/         # 14 linear Alembic migrations (53 tables, head: e5f6a7b8c9d0)
│   ├── app/
│   │   ├── api/v1/               # 18 modular FastAPI routers (/api/v1/*)
│   │   ├── brokers/              # Broker-ready ExecutionBrokerAdapter interface (sim-only)
│   │   ├── core/                 # Config, DB, encryption, security, market hours
│   │   ├── integrations/         # Forward-compatible domain contracts
│   │   ├── models/               # SQLAlchemy 2.0 ORM models (53 tables)
│   │   ├── providers/            # Market data, fundamentals, news RSS, and AI LLM providers
│   │   ├── repositories/         # Tenant-scoped database repositories
│   │   ├── schemas/              # Pydantic v2 request/response contracts
│   │   └── services/             # Business logic, execution engine, analytics & AI services
│   ├── scripts/seed_sample_data.py
│   ├── tests/                    # 25 Pytest modules (89 tests)
│   ├── .env.example
│   └── pyproject.toml
├── frontend/
│   ├── public/                   # PWA manifest.webmanifest, sw.js, Navy/Teal PNG icons
│   ├── src/
│   │   ├── components/           # Charts, layout shell, Command Palette, Stocks, AI Copilot
│   │   ├── config/               # Markets, routes (22), 4-pillar desktop & 5-tab mobile nav
│   │   ├── context/              # Auth, Theme (Light/Dark/System), Workspace state
│   │   ├── hooks/                # useMarketStream (WS + REST polling fallback)
│   │   ├── lib/                  # Typed API client, currency/date formatters
│   │   ├── pages/                # Lazy-loaded pages across all 6 phases
│   │   └── types/                # TypeScript API contracts
│   ├── .env.example
│   └── package.json
├── docker-compose.yml            # Optional PostgreSQL 16 service
├── TRADEWISE_MASTER_ROADMAP.md   # Authoritative 6-phase, 38-milestone blueprint
├── PROJECT_STATUS.md             # Live status & verification ledger
└── README.md
```

---

## Quick Start (Local Development)

### Prerequisites
- **Python 3.11 – 3.13**
- **Node.js 20+** (`npm`)
- **Docker** *(optional — only needed when running local PostgreSQL 16)*

### 1. Backend Setup (FastAPI + Alembic)

```powershell
cd backend

# Create virtual environment
python -m venv .venv
# Windows PowerShell activation: .\.venv\Scripts\Activate.ps1
# macOS / Linux activation:      source .venv/bin/activate

# Install dependencies (pip + pyproject.toml)
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"

# Create local .env from template (never commit .env)
Copy-Item .env.example .env

# Apply all 14 Alembic migrations (53 tables)
.\.venv\Scripts\alembic.exe upgrade head

# Seed explicitly labelled historical sample datasets (IN & US markets, fundamentals, Academy)
.\.venv\Scripts\python.exe -m scripts.seed_sample_data

# Start FastAPI server
.\.venv\Scripts\uvicorn.exe app.main:app --reload --host 127.0.0.1 --port 8000
```

Backend endpoints:
- Health liveness / readiness: `http://127.0.0.1:8000/api/v1/health` and `http://127.0.0.1:8000/api/v1/ready`
- OpenAPI Swagger docs: `http://127.0.0.1:8000/docs`

### 2. Frontend Setup (React + Vite)

```powershell
cd frontend
Copy-Item .env.example .env
npm install
npm run dev
```

*(On Windows PowerShell with restricted script execution policy, use `npm.cmd` and `npx.cmd`.)*  
Open `http://localhost:5173` (or your configured Vite port) in your browser.

---

## Database Setup & Switching to PostgreSQL

Local development uses SQLite (`sqlite+aiosqlite:///./tradewise_dev.db`). To run against PostgreSQL 16+:

1. Install the PostgreSQL extra: `pip install -e ".[dev,postgres]"`
2. Start PostgreSQL: `docker compose up -d db`
3. Update `DATABASE_URL` in `backend/.env`:
   ```env
   DATABASE_URL=postgresql+asyncpg://tradewise:CHANGE_ME@localhost:5432/tradewise
   ```
4. Run migrations: `alembic upgrade head`

---

## Environment, Provider, News, Push & AI Configuration

All secrets stay strictly inside `backend/.env` (never place keys in `frontend/`). Copy from [backend/.env.example](./backend/.env.example).

### Market Data & Licensing Modes (`DATA_LICENSE_MODE`)
| Mode | Behavior & Licensing Requirements |
|---|---|
| `sample` *(default)* | Offline, explicitly labelled historical demonstration datasets (`IN` INR + `US` USD). Safe for public deployments with zero external credentials or redistribution risk. |
| `personal_single_user` | Owner-only private testing for Upstox India (`UPSTOX_API_KEY`, `UPSTOX_API_SECRET`, `UPSTOX_REDIRECT_URI`) and Alpaca US (`ALPACA_API_KEY_ID`, `ALPACA_API_SECRET_KEY`, optional read-only OAuth `scope=data`). Strictly gated to `PERSONAL_DATA_OWNER_EMAIL` and blocked in `ENVIRONMENT=production`. Never leaks personal feeds to other users. |
| `commercial_licensed` | Multi-user live/delayed display gated by explicit legal confirmation flags (`COMMERCIAL_IN_LICENSE_CONFIRMED=true`, `COMMERCIAL_US_LICENSE_CONFIRMED=true`) after obtaining approved exchange/vendor redistribution licenses. |

### Fundamentals Providers (`IN_FUNDAMENTALS_PROVIDER`, `US_FUNDAMENTALS_PROVIDER`)
- Default: `sample` (complete FY2022–FY2025 annual & quarterly Ind-AS/US-GAAP sample datasets).
- **US SEC EDGAR (`sec_edgar`):** Official public-domain XBRL Company Facts adapter; requires a descriptive `SEC_EDGAR_USER_AGENT` (e.g., `TRADEWISE/1.0 (contact@yourdomain.com)`) per SEC Fair Access guidelines.
- **India Fundamentals:** Owner-only personal access (`upstox_personal_fundamentals`) or approved commercial vendor (`commercial_in_fundamentals`); TRADEWISE never fabricates unaudited ratios or coerces `NULL` to `0`.

### News & Events Auto-Refresh
- `NEWS_AUTO_REFRESH_ENABLED=false` (default in sample mode; set `true` with `DATA_LICENSE_MODE != "sample"` to activate periodic FastAPI lifespan background refresh).
- `NEWS_REFRESH_INTERVAL_MINUTES=30`
- `NEWS_RSS_FEEDS_JSON=[{"market":"IN","url":"https://..."},{"market":"US","url":"https://..."}]` — safe XML RSS/Atom parser with SHA-256 deduplication and audit logging (`news_refresh_logs`). Manual `POST /api/v1/news/refresh` is restricted to `PERSONAL_DATA_OWNER_EMAIL`.

### Smart Alerts & Opt-In Web Push (VAPID)
- In-app alerts, quiet hours, cooldowns, stale-price suppression, and hourly frequency caps work out of the box with zero external keys.
- Browser/mobile Web Push delivery activates when `VAPID_PUBLIC_KEY`, `VAPID_PRIVATE_KEY`, and `VAPID_SUBJECT` are set in `backend/.env` over **HTTPS** (`auth_secret` is encrypted at rest via Fernet).

### AI Research Studio (`AI_PROVIDER`)
- `AI_PROVIDER=deterministic` *(default)*: Zero-key grounded analytical engine powered strictly by verified platform quotes, fundamentals, technicals, news, journal, and paper-trade records.
- Optional generative prose: set `AI_PROVIDER=gemini` or `AI_PROVIDER=openai_compatible` alongside `AI_MODEL`, `AI_API_KEY`, and optional `AI_BASE_URL` in `backend/.env`. External failures fall back cleanly to the deterministic grounded engine.
- `AI_DAILY_USER_REQUEST_LIMIT=60`: Enforces per-user UTC daily request quotas with prompt-injection guardrails.

---

## PWA & Production Deployment Requirements

- **Installable Mobile PWA:** Served via `frontend/public/manifest.webmanifest`, Navy/Teal standard & maskable PNG icons (`frontend/public/icons/`), and `frontend/public/sw.js` (strictly `NetworkOnly` for auth, live quotes, WebSocket, paper trading, portfolio, alerts, provider diagnostics, and AI routes; `StaleWhileRevalidate` for public Trading Academy & Glossary offline reading).
- **Production Infrastructure Prerequisites:**
  - **HTTPS / TLS** (required for `COOKIE_SECURE=true`, Service Worker installation, and Web Push).
  - **PostgreSQL 16+** for multi-user transactional concurrency (`SELECT ... FOR UPDATE` row locking).
  - **Redis 7+** (recommended for multi-worker shared quote cache & WebSocket fan-out).
  - **Strong `APP_SECRET_KEY`** (`>= 32` random characters; enforced at startup in `ENVIRONMENT=production`).
  - **SMTP email provider** (`EMAIL_MODE=smtp`) for production verification & password-reset emails.

---

## Running Tests & Quality Checks

### Backend (`backend/`)
```powershell
.\.venv\Scripts\alembic.exe heads
.\.venv\Scripts\alembic.exe check
.\.venv\Scripts\ruff.exe check app tests
.\.venv\Scripts\pytest.exe -q
```

### Frontend (`frontend/`)
```powershell
npm run typecheck
npm run lint
npx vitest run --no-file-parallelism
npm run build
```

---

## Security & Privacy Highlights

- **Passwords & Sessions:** Argon2id hashing, server-side `HttpOnly` + `SameSite` session cookies, double-submit CSRF token + `Origin` validation on all state-changing routes and WebSockets, and auth rate limiting.
- **Strict Tenant Isolation:** Every user-owned resource (watchlists, paper accounts/orders/ledger, portfolio targets/plans/tracked holdings, journal entries, backtests, alerts/notifications/push subscriptions, AI sessions/briefs/quotas) enforces server-side `(id, user_id)` ownership checks.
- **Encrypted Secrets at Rest:** OAuth tokens and Web Push subscription auth secrets are encrypted using Fernet (`AES-128-CBC + HMAC`) derived from `APP_SECRET_KEY`.
- **Financial & Analytical Integrity:** Python `Decimal` arithmetic throughout money/ratio/SIP/sizing calculations, stale-quote execution & alert suppression, explicit 6-state data provenance (`LIVE`, `DELAYED`, `CACHED`, `STALE`, `SAMPLE`, `UNAVAILABLE`), and mandatory non-advisory disclosures.

---

## Documentation Companions

- [TRADEWISE_MASTER_ROADMAP.md](./TRADEWISE_MASTER_ROADMAP.md) — Definitive 6-phase, 38-milestone product & technical blueprint
- [PROJECT_STATUS.md](./PROJECT_STATUS.md) — Verified milestone status, migration history, test results, and launch checklist
