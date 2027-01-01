<p align="center">
  <img src="./frontend/public/icons/icon-192.png" alt="TRADEWISE App Icon" width="84" height="84" />
</p>

<h1 align="center">TRADEWISE</h1>

<p align="center">
  <strong>Multi-User Indian (NSE/BSE · INR) &amp; US (NYSE/NASDAQ · USD) Trading Education, Market Intelligence, Stock Research, Portfolio Analytics, Paper Trading &amp; Grounded AI Research Platform</strong>
</p>

<p align="center">
  <a href="https://github.com/sudeshjayakumar19-hub/TRADEWISE/releases/tag/v2.0.0-six-phase-complete"><strong>Release: v2.0.0-six-phase-complete</strong></a>
  &nbsp;·&nbsp;
  <a href="./PROJECT_STATUS.md"><strong>Project Status</strong></a>
  &nbsp;·&nbsp;
  <a href="./TRADEWISE_MASTER_ROADMAP.md"><strong>Master Roadmap</strong></a>
</p>

---

## Overview

**TRADEWISE** is a full-stack financial education, market analysis, and paper trading platform built for retail learners, self-directed investors, and developers studying **Indian (`IN` — `NSE` / `BSE` · `INR ₹`)** and **United States (`US` — `NYSE` / `NASDAQ` · `USD $`)** equity markets.

TRADEWISE explicitly separates four distinct workflows so users always know whether they are viewing historical demonstration data, simulated virtual trades, analytical estimates, or configured external feeds:

1. **Educational Curriculum:** Structured 3-level Trading Academy, embedded interactive chart labs, quizzes, learning streaks, and searchable financial glossary.
2. **Market & Stock Research:** Multi-market dashboards, interactive TradingView Lightweight Charts, fundamentals, annual/quarterly financial statements, stock screening, peer comparisons, market news/events, and a grounded AI Research Studio.
3. **Portfolio & Risk Analytics:** Strict single-currency (`INR` vs. `USD`) portfolio analytics, benchmark comparison (`NIFTY50` / `SPX`), HHI concentration risk, target allocation rebalancing, `Decimal` position sizing, Personal Trading Journal, historical strategy backtesting, and multi-scenario SIP/Goal planning.
4. **Simulated Paper Trading:** Deterministic, long-only virtual equity execution with `Decimal` financial accounting, configurable simulated brokerage/slippage, and immutable cash ledgers—with **zero real-money order execution**.

> **Default Operating Mode:** TRADEWISE defaults to `DATA_LICENSE_MODE=sample` so the full six-phase platform installs, migrates, seeds, and runs locally with **zero paid subscriptions or external API keys**, while clearly labeling all demonstration datasets as `SAMPLE`.

---

## Implemented Features (`6 Phases · 38 / 38 Milestones`)

### 1. Market Workstation, Charts & Technical Indicators
- **Dual-Market Dashboard (`/markets`):** Dedicated India (`NSE`/`BSE`, `NIFTY 50`, `SENSEX`, `INR ₹`) and US (`NYSE`/`NASDAQ`, `S&P 500`, `NASDAQ Composite`, `Dow Jones`, `USD $`) views with market-hours status (`Asia/Kolkata` & `America/New_York`), sector breadth, and a market-scoped **Stock Screener** (`P/E`, `ROE %`, sector, sort).
- **Interactive Charting:** TradingView Lightweight Charts (`v4.2`) supporting Candlestick & Line modes, Volume histogram, crosshair OHLCV readouts, timeframes (`1D`, `1W`, `1M`, plus provider-gated intraday `1m`, `5m`, `15m`, `1h`), and **7 backend-computed technical indicators**: `SMA (20)`, `EMA (20)`, `Bollinger Bands`, `VWAP`, `RSI (14)`, `MACD (12,26,9)`, and `ATR (14)`.
- **Stock Research Workstation (`/stocks/:symbol`):** Six-tab instrument workspace (`Overview & Chart`, `Fundamentals`, `Financial Statements`, `Research`, `News & Filings`, `My Activity`) with alternate-exchange switching (e.g., `NSE` ↔ `BSE`), six-state data provenance badges (`LIVE`, `DELAYED`, `CACHED`, `STALE`, `SAMPLE`, `UNAVAILABLE`), and deep links to Risk Calculator, Paper Trading, Smart Alerts, and AI Research Studio.
- **Company Profiles & Fundamentals:** Dedicated `FundamentalsProvider` architecture supporting Sample (`IND_AS` / `US_GAAP`), official US SEC EDGAR XBRL Company Facts (`10-K` / `10-Q` + amendments), and owner-only Upstox India adapters; exact `Decimal` ratio engine distinguishing `Reported` vs. `Derived` metrics and rendering missing/inapplicable values honestly as `N/A`.
- **Financial Statements & Historical Comparisons:** Annual (`FY2022`–`FY2025`) and Quarterly (`Q1`–`Q4`) Income Statement, Balance Sheet, and Cash Flow tables with Consolidated/Standalone selection, YoY/QoQ `%` deltas, amended filing badges (`10-K/A`, `10-Q/A`), multi-period summary ratios (CAGR, margins, D/E, FCF margin), and financial performance charts.
- **Cited Research & Peer Comparison:** Data-traceable strengths, risk watchpoints, valuation/technical context (every insight linked to source metric & timestamp), and same-market 2–4 stock peer comparisons without mixing currencies.

### 2. Market Data Engine & Provider Architecture
- **Resilient Engine (`MarketDataEngine`):** TTL `QuoteCache` (in-memory dev / Redis-ready protocol), per-provider token-bucket rate limiter, exponential backoff with jitter, circuit breaker, strict `Decimal` quote/candle validation, idempotent historical OHLCV sync jobs, and persistent provider health snapshots.
- **Streaming & Fallback:** Authenticated, Origin-validated WebSocket hub (`/api/v1/ws/markets`) paired with the frontend `useMarketStream` hook, automatic REST polling fallback, and a secret-free `ProviderHealthDrawer`.
- **Owner-Only Personal Mode:** Upstox India and Alpaca US personal adapters with session-bound hashed OAuth CSRF states, read-only Alpaca OAuth (`scope=data`), Fernet-encrypted token storage, verified ISO 6166 ISIN mappings, and an owner-only diagnostics panel inside `/settings`.

### 3. Watchlists, Paper Trading, Portfolio Analytics & SIP Planner
- **User-Isolated Watchlists:** Separate India (`INR`) and US (`USD`) watchlists persisted per user with live/sample provenance labels.
- **Multi-Currency Paper Trading (`/paper-trading`):** Isolated `INR` and `USD` virtual accounts, configurable starting capital, long-only Market & Limit Buy/Sell orders, two-step explicit confirmation, configurable simulated fees & slippage, stale/missing quote rejection, immutable cash ledger reconciliation, order book, execution history, and audited account reset.
- **Portfolio Analytics & Investment Planning (`/portfolio`):** Single-currency (`INR` or `USD`) dashboard with portfolio vs. benchmark (`NIFTY50` / `SPX`) equity curve, sector & holding allocation, Herfindahl-Hirschman Index (HHI) diversification rating, drawdown & fee attribution, **Target Allocation Rebalancer** drift calculator, visibly separated **Manual Tracked Holdings**, and a deterministic `Decimal` **SIP & Goal Planner** (Conservative/Moderate/Optimistic return bands, annual step-up, inflation-adjusted real values, required monthly SIP solver, and actual-vs-projected tracking).

### 4. Risk Management, Trading Journal & Historical Backtesting
- **Risk Management Calculator (`/risk-calculator`):** `Decimal` INR/USD position sizing, stop-loss/target validation, fee-adjusted maximum loss, risk/reward ratio, capital exposure %, worked examples, and prefill links from Stock Workstation & Paper Trading.
- **Personal Trading Journal (`/journal`):** Manual and paper-trade-linked entries (clearly distinguished), custom tags, emotional state, mistake tracking, lessons learned, currency-isolated statistics (excluding open trades from completed win rate), and performance curve.
- **Historical Strategy Backtesting (`/backtest`):** Deterministic causal simulation (`SMA Crossover`, `EMA Crossover`, `RSI Threshold`, `Bollinger Bands`) with zero look-ahead bias, next-bar-open fills, whole-share `Decimal` accounting, fees/slippage, `NIFTY50`/`SPX` benchmark comparison, equity & drawdown curves, entry/exit chart markers, saved runs, and side-by-side strategy comparison.

### 5. Market News & Events Intelligence (`/news`)
- **Attributed Financial Wire:** 3-column desktop / stacked mobile wire separating **`OFFICIAL FILING`** items from editorial market news, with market (`ALL`/`IN`/`US`/`GLOBAL`), category, keyword, symbol, and authenticated watchlist-only filters, trending symbol counters, and outbound source links.
- **Safe RSS/Atom Ingestion & Optional Auto-Refresh:** Safe stdlib XML RSS/Atom parser with SHA-256 deduplication, `news_refresh_logs` audit trail, owner-only manual refresh (`POST /api/v1/news/refresh`), and optional FastAPI lifespan background refresh (`NEWS_AUTO_REFRESH_ENABLED`).
- **Calendars & Stock Integration:** Structured **Earnings & Corporate Actions Calendar** (earnings, dividends, splits, bonuses, AGMs, board meetings) and **Macro Economic Calendar** (`RBI MPC`, `FOMC`, `CPI`, `GDP`, `NFP`), wired live into `/stocks/:symbol` `News & Filings`.

### 6. Smart Alerts & Installable Mobile PWA (`/alerts`)
- **Smart Alert Engine (12 Rule Types):** `PRICE_ABOVE`, `PRICE_BELOW`, `PCT_CHANGE`, `VOLUME_SPIKE`, `INDICATOR_RSI_ABOVE`, `INDICATOR_RSI_BELOW`, `INDICATOR_MA_CROSS`, `WATCHLIST_MOVE`, `PORTFOLIO_DRAWDOWN`, `EARNINGS_EVENT`, `MARKET_NEWS`, and owner-only `PROVIDER_TOKEN_EXPIRY`.
- **Reliability & Delivery Controls:** Cooldowns, deduplication, stale/unavailable price suppression, UTC quiet hours, hourly frequency caps, `/alerts` manager + delivery inbox, Top-Bar unread Bell badge, and Fernet-encrypted opt-in Web Push subscription storage.
- **Installable Mobile PWA & Responsive Shell:** Four-pillar collapsible desktop rail, 5-tab mobile bottom navigation + `More` drawer, global `⌘K` / `Ctrl+K` Command Palette, Light/Dark/System themes, `Comfortable`/`Compact` density, valid `manifest.webmanifest`, Navy/Teal standard & maskable PNG icons, offline status banner, `Install App` prompt support, and a security-hardened Service Worker (`frontend/public/sw.js`) enforcing strict `NetworkOnly` bypass for auth, live quotes, WebSockets, trading, portfolio, alerts, providers, and AI routes while caching public Trading Academy lessons offline.

### 7. Grounded AI Research Studio (`/research`) & Trading Academy (`/education`)
- **AI Research Studio & Global `Ask AI` Copilot Drawer:** Backend-only `LLMProvider` abstraction (`DeterministicGroundedProvider` zero-key default + optional `GeminiLLMProvider` and `OpenAICompatibleLLMProvider` with automatic deterministic fallback).
- **4-Tier Analytical Provenance:** Every stock deep-dive explicitly separates **(1) Verified Source Facts**, **(2) Calculated Platform Values**, **(3) Bullish/Neutral/Bearish Scenarios** (with entry/target/stop-loss & invalidation criteria), and **(4) Analytical Interpretations**, alongside a 6-dimension **Company Quality Radar**, 20-bar z-score **Price/Volume/Gap Anomaly Detector**, illustrative `Decimal` **Position Sizing Bridge**, same-market **Peer Comparison**, **Market Regime Intelligence**, saved **Backtest Strategy Comparison**, user-isolated **Personal Trading Coach** (Journal + Paper Trades + Academy recommendations), prompt-injection guardrails, daily per-user request quotas, and **One-Click Export to Trading Journal**.
- **Trading Academy & Glossary (`/education`, `/education/glossary`):** 3 levels (Beginner, Intermediate, Advanced), 9 modules, 36 structured lessons with interactive sample chart labs, server-graded quizzes & assessments, persistent progress & UTC learning streaks, and a 24-term searchable glossary.

---

## Technology Stack

Verified directly from [backend/pyproject.toml](./backend/pyproject.toml) and [frontend/package.json](./frontend/package.json):

| Layer | Technologies & Versions |
|---|---|
| **Frontend** | React `^19.0.0`, TypeScript `~5.7.2`, Vite `^6.1.0` (built with `6.4.6`), Tailwind CSS `^3.4.17`, React Router `^7.2.0`, TradingView Lightweight Charts `^4.2.3`, Lucide React `^0.475.0` |
| **Frontend Tooling & Tests** | Vitest `^3.0.5` (`3.2.7`), React Testing Library `^16.2.0`, `@testing-library/user-event ^14.6.1`, `jsdom ^26.0.0`, ESLint `^9.20.0`, `typescript-eslint ^8.24.0` |
| **Backend** | Python `>=3.11` (3.11–3.13 recommended), FastAPI `>=0.115.0`, Uvicorn `[standard] >=0.32.0`, Pydantic `>=2.10.0`, Pydantic Settings `>=2.6.0`, `httpx >=0.28.0` |
| **Database & Migrations** | SQLAlchemy `>=2.0.36` (async), Alembic `>=1.14.0` (`14` linear migrations, **`53` tables**), `aiosqlite >=0.20.0` (local dev), optional `asyncpg >=0.30.0` (PostgreSQL 16+) |
| **Security & Crypto** | `argon2-cffi >=23.1.0` (Argon2id password hashing), `cryptography >=44.0.0` (Fernet AES-128-CBC + HMAC secret encryption), `email-validator >=2.2.0`, `tzdata >=2024.1` |
| **Backend Tooling & Tests** | Pytest `>=8.3.0`, `pytest-asyncio >=0.24.0`, Ruff `>=0.8.0` |

---

## Architecture

```text
TRADEWISE/
├── backend/
│   ├── alembic/versions/         # 14 linear migrations (77dbf814f05a -> e5f6a7b8c9d0; 53 tables)
│   ├── app/
│   │   ├── api/v1/               # 17 modular routers aggregated by router.py (/api/v1/*)
│   │   ├── brokers/              # Broker-ready ExecutionBrokerAdapter interface (sim-only)
│   │   ├── core/                 # Settings, async DB, Fernet encryption, Argon2id/CSRF, market hours
│   │   ├── education_content/    # Structured 3-level Trading Academy & Glossary seed content
│   │   ├── integrations/         # Forward-compatible domain integration contracts
│   │   ├── models/               # SQLAlchemy 2.0 ORM models (53 normalized tables)
│   │   ├── providers/            # Market data, Fundamentals (SEC/Upstox/Sample), News RSS, AI LLMs
│   │   ├── repositories/         # Tenant-scoped data access repositories
│   │   ├── schemas/              # Strict Pydantic v2 request/response schemas
│   │   └── services/             # Paper execution, analytics, indicators, alerts, news, AI studio
│   ├── scripts/seed_sample_data.py
│   ├── tests/                    # 26 Pytest modules (89 automated tests)
│   ├── .env.example
│   └── pyproject.toml
├── frontend/
│   ├── public/                   # manifest.webmanifest, sw.js, favicon.svg, icons/*.png
│   ├── src/
│   │   ├── components/           # Charts, 4-pillar shell, Command Palette, Stocks, AI Copilot
│   │   ├── config/               # IN/US markets, 22 named routes, desktop/mobile navigation
│   │   ├── context/              # AuthContext, ThemeContext, WorkspaceContext
│   │   ├── hooks/                # useMarketStream (WebSocket + automatic REST polling fallback)
│   │   ├── lib/                  # Typed API client (CSRF cookie/header handling), formatters
│   │   ├── pages/                # Route-level React.lazy pages across all 6 phases
│   │   └── types/                # TypeScript domain contracts
│   ├── .env.example
│   └── package.json
├── docker-compose.yml            # Optional local PostgreSQL 16 service
├── TRADEWISE_MASTER_ROADMAP.md   # Definitive 6-phase, 38-milestone technical roadmap
├── PROJECT_STATUS.md             # Live verified status, tests, migrations & readiness ledger
└── README.md
```

### Architectural Pillars
- **Frontend Architecture:** Single-page React 19 + TypeScript application using route-level `React.lazy` code splitting (`22` named routes + fallback), centralized `apiRequest` client sending `credentials: "include"` and double-submit `X-CSRF-Token` headers, `ThemeContext` (zero-flash Light/Dark/System), and `WorkspaceContext` (`IN`/`US` market, density, sidebar, Command Palette).
- **Backend Architecture:** Layered FastAPI design (`api/v1` → `services` → `repositories` / `providers` → `models`), with dependency injection via `app/api/deps.py`, strict Pydantic v2 validation (`extra="forbid"` on write schemas), and Python `Decimal` throughout monetary, ratio, SIP, risk-sizing, and backtest math.
- **Database & Migrations:** Async SQLAlchemy 2.0 supporting SQLite (`aiosqlite`) locally and PostgreSQL 16+ (`asyncpg`) in production, managed exclusively through `14` linear Alembic revisions (`53` tables with `CHECK`, `UNIQUE`, `FK`, and composite tenant indexes).
- **Authentication & Authorization:** Argon2id password hashing, server-side `user_sessions` referenced by `HttpOnly` + `SameSite` cookies, SHA-256 hashed verification/reset/session/CSRF tokens, `Origin`/`Referer` + double-submit CSRF enforcement on state-changing routes and WebSockets, per-endpoint rate limiting, and server-side `(id, user_id)` isolation on every user-owned record.
- **Market Data & Provider Integrations:** Fail-closed `DATA_LICENSE_MODE` gating (`sample` | `personal_single_user` | `commercial_licensed`) across separate registries for Quotes/Candles, Fundamentals, News RSS, and AI LLMs.
- **Background Processing:** Optional FastAPI lifespan background task for scheduled RSS news refreshes (`NEWS_AUTO_REFRESH_ENABLED=true` outside `sample` mode) plus async `WebSocketStreamHub` upstream pump management. Multi-worker production deployments should offload alert evaluation, syncs, and push dispatch to a dedicated worker process.
- **Security Headers & Transport:** HTTP middleware sets `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, and `Referrer-Policy: strict-origin-when-cross-origin`; explicit `CORS_ORIGINS` allowlist with credentials; backend-only credentials never shipped to `frontend/`.

---

## Installation & Quick Start

### Prerequisites
- **Python 3.11 – 3.13**
- **Node.js 20+** and `npm`
- **Docker** *(optional — only needed when using local PostgreSQL via `docker-compose.yml`)*

### 1. Clone the Repository
```bash
git clone https://github.com/sudeshjayakumar19-hub/TRADEWISE.git
cd TRADEWISE
```

### 2. Backend Setup (FastAPI + Alembic + Sample Data)

#### Windows (PowerShell)
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
Copy-Item .env.example .env
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\python.exe -m scripts.seed_sample_data
.\.venv\Scripts\uvicorn.exe app.main:app --reload --host 127.0.0.1 --port 8000
```

#### macOS & Linux
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
cp .env.example .env
alembic upgrade head
python -m scripts.seed_sample_data
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Verify backend startup:
- Liveness: `http://127.0.0.1:8000/api/v1/health`
- Readiness (verifies DB): `http://127.0.0.1:8000/api/v1/ready`
- Swagger OpenAPI docs: `http://127.0.0.1:8000/docs`

### 3. Frontend Setup (React + Vite)

#### Windows (PowerShell)
*(Use `npm.cmd` if PowerShell script execution policy blocks `npm.ps1`.)*
```powershell
cd frontend
Copy-Item .env.example .env
npm.cmd install
npm.cmd run dev
```

#### macOS & Linux
```bash
cd frontend
cp .env.example .env
npm install
npm run dev
```

Open `http://localhost:5173` in your browser (Vite proxies `/api` requests to `http://127.0.0.1:8000`).

### 4. Running the Verification Suites

#### Backend (Windows PowerShell / macOS & Linux)
```bash
cd backend
# Windows: use .\.venv\Scripts\alembic.exe, ruff.exe, pytest.exe
alembic heads
alembic check
ruff check app tests
pytest -q
```

#### Frontend (Windows PowerShell / macOS & Linux)
```bash
cd frontend
# Windows PowerShell: use npm.cmd / npx.cmd if script execution is restricted
npm run typecheck
npm run lint
npx vitest run --no-file-parallelism
npm run build
```

---

## Configuration & External Integrations

All sensitive configuration lives strictly in `backend/.env` (template: [backend/.env.example](./backend/.env.example)). Frontend configuration ([frontend/.env.example](./frontend/.env.example)) contains **only** public non-secret `VITE_*` variables (`VITE_APP_NAME`, `VITE_API_BASE_URL`).

| Capability | Works Locally Out of the Box? | External Credentials / Licensing / Infra Required |
|---|---|---|
| **Sample Market Data & Fundamentals (`DATA_LICENSE_MODE=sample`)** | **Yes** (default; offline seeded IN & US equities, indices, OHLCV, fundamentals & statements) | None. Explicitly labeled `SAMPLE` everywhere. |
| **Upstox India Personal Mode (`IN_MARKET_PROVIDER=upstox_personal`)** | Adapter, OAuth CSRF flow, Fernet vault & diagnostics implemented and mock-tested | Requires `DATA_LICENSE_MODE=personal_single_user`, `PERSONAL_DATA_OWNER_EMAIL`, `UPSTOX_API_KEY`, `UPSTOX_API_SECRET`, `UPSTOX_REDIRECT_URI` (owner-only; blocked in `ENVIRONMENT=production`; daily token expiry). |
| **Alpaca US Personal Mode (`US_MARKET_PROVIDER=alpaca_personal`)** | Adapter, read-only OAuth (`scope=data`) / API key auth & WS hub implemented and mock-tested | Requires `DATA_LICENSE_MODE=personal_single_user`, `PERSONAL_DATA_OWNER_EMAIL`, and `ALPACA_API_KEY_ID` + `ALPACA_API_SECRET_KEY` (or `ALPACA_OAUTH_*`) + verified Alpaca data plan (`iex`/`sip`/`delayed_sip`). |
| **SEC EDGAR US Fundamentals (`US_FUNDAMENTALS_PROVIDER=sec_edgar`)** | XBRL Company Facts (`10-K`/`10-Q` + amendments) adapter implemented and mock-tested | Requires descriptive `SEC_EDGAR_USER_AGENT` (e.g., `TRADEWISE/1.0 (contact@yourdomain.com)`) per SEC Fair Access policy. |
| **Commercial Multi-User Market Data (`DATA_LICENSE_MODE=commercial_licensed`)** | Fail-closed licensing guardrails & template interface implemented | Requires signed exchange/vendor commercial display agreements (`COMMERCIAL_IN_LICENSE_CONFIRMED=true` / `COMMERCIAL_US_LICENSE_CONFIRMED=true`) and concrete commercial vendor adapter credentials. |
| **News RSS Auto-Refresh (`NEWS_AUTO_REFRESH_ENABLED`)** | Sample news/corporate/macro catalog works offline; XML RSS/Atom parser & lifespan scheduler implemented and mock-tested | Set `NEWS_AUTO_REFRESH_ENABLED=true`, `NEWS_REFRESH_INTERVAL_MINUTES`, and `NEWS_RSS_FEEDS_JSON` outside `sample` mode. |
| **AI Research Studio (`AI_PROVIDER`)** | **Yes** (`AI_PROVIDER=deterministic` zero-key grounded analytical engine works out of the box) | Optional generative prose requires `AI_PROVIDER=gemini` or `openai_compatible` + backend `AI_API_KEY` (+ `AI_MODEL` / `AI_BASE_URL`). |
| **Smart Alerts & Opt-In Web Push (`VAPID_*`)** | In-app alerts, evaluator, quiet hours, rate caps & encrypted push subscription storage work locally | Live browser/mobile push delivery requires `VAPID_PUBLIC_KEY`, `VAPID_PRIVATE_KEY`, `VAPID_SUBJECT`, HTTPS/TLS, and a production push-dispatch worker. |
| **PostgreSQL 16+ & Redis 7+** | SQLite (`aiosqlite`) and in-memory TTL `QuoteCache` work locally; `docker-compose.yml` provides local PostgreSQL 16 | Production multi-worker deployments require PostgreSQL 16+ (`pip install -e ".[dev,postgres]"` + `DATABASE_URL=postgresql+asyncpg://...`), Redis 7+ for shared caching/WS pub-sub, HTTPS (`COOKIE_SECURE=true`), strong `APP_SECRET_KEY`, and `EMAIL_MODE=smtp`. |

---

## Visual Assets & Screenshots

- The verified TRADEWISE Navy/Teal PWA app icon suite is stored in `frontend/public/icons/` (`icon-192.png`, `icon-512.png`, `icon-maskable-512.png`, `apple-touch-icon-180.png`) alongside `frontend/public/favicon.svg`.
- No static UI screenshots are committed to this repository. Desktop (`1440×900`, Dark & Light themes) and mobile (`390×844`) views across all six phases were verified live during release QA; run the Quick Start steps above to inspect the live interactive UI locally.

---

## Security Measures & Current Release Limitations

### Implemented Security Controls
- **Authentication & Sessions:** Argon2id hashing, `HttpOnly` + `SameSite` cookies, server-side session revocation, email verification, password reset with expiring hashed tokens, and endpoint rate limiting.
- **CSRF & Origin Defense:** Session-bound double-submit CSRF token (`X-CSRF-Token`) plus `Origin`/`Referer` allowlist verification on state-changing HTTP routes and WebSockets.
- **Tenant Isolation:** Server-side `(id, user_id)` ownership checks enforced across watchlists, paper accounts/orders/ledger, portfolio plans/targets/tracked holdings, journal entries, backtests, alerts/notifications/push subscriptions, and AI sessions/briefs/quotas.
- **Secret Protection:** Fernet (`AES-128-CBC + HMAC`) encryption at rest for OAuth tokens and Web Push auth secrets; zero backend secrets exposed in frontend code or API payloads.
- **AI Safety:** Untrusted user prompts are sanitized and bounded; prompt-injection attempts are blocked before external LLM dispatch; per-user UTC daily quotas enforce HTTP `429` caps.

### Explicit Limitations of Release `v2.0.0-six-phase-complete`
1. **No Real-Money Order Execution:** Paper trading is strictly virtual, long-only equity simulation. Live brokerage routing (`backend/app/brokers/base.py`) is intentionally unimplemented and disabled.
2. **Sample Data Is Not Live Market Data:** Default `SAMPLE` datasets are historical educational fixtures and must never be used to make real trading decisions.
3. **External Integrations Require Credentials & Approvals:** Upstox, Alpaca, SEC EDGAR, live RSS feeds, external LLMs, SMTP email, and VAPID Web Push are verified via deterministic offline mocks and require real user/operator credentials, permissions, and applicable commercial data licenses to operate live.
4. **Production Infrastructure Required Before Public Launch:** Multi-user production deployment requires PostgreSQL 16+, Redis 7+, dedicated background worker processes (for continuous alert evaluation, push dispatch, and sync jobs), HTTPS/TLS, and CI/CD pipelines.

---

## Project Links

- **GitHub Repository:** https://github.com/sudeshjayakumar19-hub/TRADEWISE
- **Release Tag (`v2.0.0-six-phase-complete`):** https://github.com/sudeshjayakumar19-hub/TRADEWISE/releases/tag/v2.0.0-six-phase-complete
- **Project Status & Verification Ledger:** [PROJECT_STATUS.md](./PROJECT_STATUS.md)
- **Definitive Six-Phase Master Roadmap:** [TRADEWISE_MASTER_ROADMAP.md](./TRADEWISE_MASTER_ROADMAP.md)
- **Backend Environment Template:** [backend/.env.example](./backend/.env.example)
- **Frontend Environment Template:** [frontend/.env.example](./frontend/.env.example)

---

## Educational & Regulatory Disclaimer

**TRADEWISE is provided strictly for educational, analytical, and paper-trading simulation purposes.** Nothing in this platform—including charts, technical indicators, fundamental ratios, financial statements, screeners, SIP projections, alerts, market news summaries, or AI Research Studio outputs—constitutes personalized investment advice, SEBI-registered research, SEC-registered investment advice, a solicitation to buy or sell any security, or a guarantee of future returns. Markets involve risk of capital loss; always verify data against official exchange/regulatory filings and consult a qualified licensed financial advisor before making real investment decisions.
