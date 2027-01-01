# TRADEWISE — Project Status & Verification Ledger

**Last Updated:** 2027-01-01  
**Master Blueprint:** [TRADEWISE_MASTER_ROADMAP.md](./TRADEWISE_MASTER_ROADMAP.md)  
**Repository Documentation:** [README.md](./README.md)

---

## 1. Project Overview

**TRADEWISE** is a multi-user trading education, market intelligence, stock research, portfolio analytics, smart alerts, paper trading, and grounded AI research platform covering **Indian (`IN` — `NSE` / `BSE` · `INR ₹`)** and **United States (`US` — `NYSE` / `NASDAQ` · `USD $`)** equity markets.

All **six planned phases (`38 / 38` milestones)** have been implemented, verified through automated backend/frontend test suites, built for production, checked in live desktop and mobile browsers, and published to GitHub under release tag `v2.0.0-six-phase-complete`.

> **Implementation vs. Activation Distinction:** Codebase implementation and offline/mocked verification are **100% complete** across all six phases. Live external provider feeds (Upstox, Alpaca, SEC EDGAR, live RSS feeds, external LLMs, VAPID Web Push, SMTP) and public multi-user production infrastructure (PostgreSQL 16+, Redis 7+, HTTPS, dedicated workers, commercial market-data licenses) are tracked separately in Sections 9 and 10 below.

---

## 2. Current Release

| Field | Verified Value |
|---|---|
| **Release Tag** | `v2.0.0-six-phase-complete` (annotated tag `3703a168b18223debc9afeac109a13c90a10f45d`) |
| **Release Commit SHA** | `b5a111a798198451eaa6426be177683f2a372c81` (`b5a111a`) |
| **Release Commit Message** | `Complete TRADEWISE Six-Phase Platform: Stock Workstation, Portfolio, News, Smart Alerts PWA & AI Research Studio` |
| **Active Branch** | `main` (tracking `origin/main`) |
| **Default Licensing Mode** | `DATA_LICENSE_MODE=sample` (safe offline educational default; zero external keys required) |
| **Alembic Schema Head** | `e5f6a7b8c9d0` (`14` linear revisions, `53` normalized tables, `0` schema drift) |

---

## 3. GitHub Publication

- **Repository URL:** https://github.com/sudeshjayakumar19-hub/TRADEWISE
- **Preserved Historical Release Checkpoints:**

| Release Tag | Tag Object | Target Commit | Scope |
|---|---|---|---|
| `v1.0.0-phase1` | `9bd1fa4` | `091d202af1896702c22941274e265ccfc5c6b379` | Phase 1 — Core Trading Platform (`P1-M1`–`P1-M7`, `28` tables) |
| `v1.1.0-phase2-m1` | `7c75719` | `b483725fbd5d47b7541f503aef8fcc7fde0c8595` | Phase 2 Milestone 1 — Real Market Data Foundation (`M1.1`–`M1.4`, `32` tables) |
| `v1.2.0-phase2-m1.5` | `90f13f3` | `ffdb559efb75e73b764cfdc68746df121e013cd0` | Phase 2 Milestone 1.5 — Data Activation Readiness & Core Navigation Shell (`M1.5a`–`M1.5b`, `34` tables) |
| `v2.0.0-six-phase-complete` | `3703a16` | `b5a111a798198451eaa6426be177683f2a372c81` | All Six Phases Complete (`M2.1`–`M2.4`, Phases 3–6; `38/38` milestones, `53` tables) |

---

## 4. Six-Phase Completion Status

| Phase | Name | Milestones | Implementation Status | External / Live Activation State | Release Tag(s) |
|---|---|---:|---|---|---|
| **Phase 1** | Core Trading Platform | **7 / 7** (`P1-M1`–`P1-M7`) | **Implemented & Tested** | Self-contained locally (`SMTP` optional for production emails) | `v1.0.0-phase1` |
| **Phase 2** | Real Market Data, Stock Workstation & Fundamentals | **10 / 10** (`M1.1`–`M1.5b`, `M2.1`–`M2.4`) | **Implemented & Tested** | Sample mode active; Upstox/Alpaca/SEC EDGAR await credentials or commercial license | `v1.1.0-phase2-m1`, `v1.2.0-phase2-m1.5`, `v2.0.0-six-phase-complete` |
| **Phase 3** | Portfolio Analytics & Investment Planning | **5 / 5** (`M3.1`–`M3.5`) | **Implemented & Tested** | Self-contained locally (uses shared quote/benchmark provider) | `v2.0.0-six-phase-complete` |
| **Phase 4** | Market News & Events Intelligence | **5 / 5** (`M4.1`–`M4.5`) | **Implemented & Tested** | Sample wire/calendars active; live RSS auto-refresh awaits `NEWS_RSS_FEEDS_JSON` | `v2.0.0-six-phase-complete` |
| **Phase 5** | Smart Alerts & Mobile Application (PWA) | **5 / 5** (`M5.1`–`M5.5`) | **Implemented & Tested** | In-app alerts & PWA active; browser push awaits `VAPID_*` keys + HTTPS + push worker | `v2.0.0-six-phase-complete` |
| **Phase 6** | AI Research Studio & Intelligent Trading Companion | **6 / 6** (`M6.1`–`M6.6`) | **Implemented & Tested** | Zero-key deterministic grounded engine active; Gemini/OpenAI-compatible prose awaits `AI_API_KEY` | `v2.0.0-six-phase-complete` |
| **TOTAL** | **Complete Platform** | **38 / 38 (100%)** | **Implemented, Tested & Published** | See Section 9 for optional external integrations | **`v2.0.0-six-phase-complete`** |

### Detailed Milestone Verification Registry

| Phase | Milestone IDs | Verified Repository Implementation | Alembic Revision(s) |
|---|---|---|---|
| **Phase 1** | `P1-M1`–`P1-M7` | Auth lifecycle (`Argon2id`, HttpOnly sessions, CSRF/Origin, verify/reset), IN/US Market Dashboard, Lightweight Charts + indicators, Watchlists, Multi-currency `Decimal` Paper Trading + immutable ledger, 3-level Trading Academy (`9` modules, `36` lessons, quizzes, streaks, `24`-term glossary), Risk Calculator, Personal Trading Journal, Causal Historical Backtesting | `77dbf814f05a` → `3458b7ecd5e6` (`28` tables) |
| **Phase 2 (`M1`)** | `M1.1`–`M1.5b` | IN/US routing, market hours (`IST`/`ET`), `DataProvenance`, `DATA_LICENSE_MODE`, `MarketDataEngine` (TTL cache, rate limiter, backoff, circuit breaker, OHLCV validator, historical sync, health), Upstox & Alpaca adapters + Fernet token vault, `/api/v1/ws/markets` + `useMarketStream` polling fallback, intraday gating, `ProviderHealthDrawer`, ISINs/mappings, hashed OAuth CSRF states, owner diagnostics, 4-pillar desktop rail, 5-tab mobile bottom nav + `More` drawer, `⌘K` Command Palette | `7f4a2e9c1b08`, `9c3b1a7e4d20` (`34` tables) |
| **Phase 2 (`M2`)** | `M2.1`–`M2.4` | `/stocks/:symbol` 6-tab Stock Workstation, separate `FundamentalsProvider` (SEC EDGAR + Upstox Personal + Sample), `Decimal` ratio engine, Annual/Quarterly & Consolidated/Standalone Financial Statements with YoY/QoQ % & restatement tracking, Cited Research synthesis, same-market Peer Comparison, `/markets` Stock Screener & Sector Breadth, Wilder `ATR (14)`, `user_preferences` density/dashboard sync | `4e8b2c9a1f30`, `a1b2c3d4e5f6` (`38` tables) |
| **Phase 3** | `M3.1`–`M3.5` | `/portfolio` INR/USD isolated dashboard, portfolio vs. `NIFTY50`/`SPX` equity curve, sector/holding allocation, HHI diversification, drawdown & fee attribution, Target Allocation Rebalancer, multi-scenario `Decimal` SIP & Goal Planner (step-up, inflation, actual vs. projected), visibly separated Manual Tracked Holdings | `b2c3d4e5f6a7` (`41` tables) |
| **Phase 4** | `M4.1`–`M4.5` | Attributed `/news` 3-column wire (official filings vs. editorial news), safe XML RSS/Atom parser + deduplication + `news_refresh_logs`, optional FastAPI lifespan auto-refresh, Earnings & Corporate Actions Calendar, India/US/Global Macro Economic Calendar, live company news & events in `/stocks/:symbol` `News & Filings` | `c3d4e5f6a7b8` (`45` tables) |
| **Phase 5** | `M5.1`–`M5.5` | `/alerts` workspace + Top-Bar Bell inbox, 12 rule types (price, %, volume, RSI, MA cross, watchlist, portfolio drawdown, earnings, news, owner token expiry), deterministic evaluator (cooldowns, dedup, stale suppression, quiet hours, hourly rate caps), Fernet-encrypted push subscriptions, installable PWA (`manifest.webmanifest`, Navy/Teal PNG icons, offline banner, `sw.js` `NetworkOnly` financial bypass + offline Academy) | `d4e5f6a7b8c9` (`49` tables) |
| **Phase 6** | `M6.1`–`M6.6` | `/research` AI Research Studio + global `Ask AI` Copilot drawer, backend-only `LLMProvider` (`Deterministic` + `Gemini` + `OpenAI-Compatible`), 4-tier Facts/Calculations/Scenarios/Interpretations, 6-dimension Quality Radar, 20-bar z-score Anomaly Detector, illustrative `Decimal` Position Sizing Bridge, Peer & Backtest Strategy Comparisons, Market Regime Intelligence, user-isolated Personal Trading Coach (Journal + Paper Trades + Academy), prompt-injection guardrails, daily quotas, Export to Trading Journal | `e5f6a7b8c9d0` (`53` tables) |

---

## 5. Backend Verification

Verified on commit `b5a111a798198451eaa6426be177683f2a372c81`:

| Check | Scope / Command | Verified Result |
|---|---|---|
| **API Architecture** | `backend/app/api/v1/` | **`17` feature routers** aggregated in `router.py` under `/api/v1` (including WebSocket `/api/v1/ws/markets`) |
| **Linter** | `ruff check app tests` | **`0` errors** (`All checks passed!`) |
| **Test Suite** | `pytest -q` across **`26` test modules** | **`89 passed, 0 failed`** (`189.69s`; `1` upstream Starlette `TestClient` deprecation warning) |
| **Coverage Areas Tested** | Auth lifecycle, cross-user isolation, markets & indicators, watchlists, paper execution & ledger, Trading Academy, risk calculator, journal, backtesting, M1.1–M1.5a providers/WS/OAuth/diagnostics, M2.1–M2.4 workstation/fundamentals/statements/screener, Phase 3 portfolio/SIP, Phase 4 news/RSS/events, Phase 5 alerts/quiet hours/push, Phase 6 AI studio/guardrails/quotas/mocked Gemini LLM, and 53-table Alembic round-trip | All **`89`** tests passing |

---

## 6. Frontend Verification

Verified on commit `b5a111a798198451eaa6426be177683f2a372c81`:

| Check | Scope / Command | Verified Result |
|---|---|---|
| **Routing** | `frontend/src/routes/AppRouter.tsx` | **`22` named routes** + `*` fallback, route-level `React.lazy` code splitting |
| **TypeScript** | `npm run typecheck` (`tsc -b --noEmit`) | **`0` errors** |
| **ESLint** | `npm run lint` (`eslint .`) | **`0` errors, `0` warnings** |
| **Unit & Integration Tests** | `npx vitest run --no-file-parallelism` across **`21` test files** | **`50 passed, 0 failed`** (`103.19s`) |
| **Production Build** | `npm run build` (`tsc -b && vite build`) | **PASS** (`6.17s`, `1,680` modules, clean lazy chunks) |
| **Live Browser QA** | Local desktop (`1440×900`, Dark & Light themes) & mobile (`390×844`) across `/`, `/register`, `/login`, `/markets`, `/stocks/RELIANCE` (all tabs), `/portfolio`, `/paper-trading`, `/news`, `/alerts`, `/research` + Copilot Drawer, `manifest.webmanifest` & `icon-192.png` | **PASS** — `0` console/runtime errors, `0` mobile horizontal overflow |

---

## 7. Database Status

- **ORM Footprint:** **`53` normalized SQLAlchemy 2.0 tables** registered in `app.models` / `Base.metadata`.
- **Alembic Linear Chain (`14` revisions, zero forks, single head):**
  `77dbf814f05a` → `1343bccbf3cc` → `1cc0a0352b3f` → `bc2c5ff84977` → `b66d3b030840` → `3458b7ecd5e6` → `7f4a2e9c1b08` → `9c3b1a7e4d20` → `4e8b2c9a1f30` → `a1b2c3d4e5f6` → `b2c3d4e5f6a7` → `c3d4e5f6a7b8` → `d4e5f6a7b8c9` → **`e5f6a7b8c9d0 (head)`**
- **Drift Check:** `alembic check` → `No new upgrade operations detected.` (`0` drift).
- **Reproducibility:** `backend/tests/test_migrations.py` passes full `alembic upgrade head → downgrade base → upgrade head` round-trip asserting all `53` tables.

---

## 8. Security Status

- **Credentials & Repository Hygiene:** Audited across all `118` committed files and all tracked files — `0` `.env` files, `0` SQLite `.db` files, `0` private keys/API tokens, `0` frontend secret references, `0` hardcoded local machine paths.
- **Authentication & CSRF:** Argon2id password hashing, `HttpOnly` + `SameSite` session cookies, SHA-256 token hashing, session-bound double-submit CSRF + `Origin` validation, and auth rate limiting.
- **Encryption at Rest:** Provider OAuth tokens (`provider_oauth_tokens`) and Web Push subscription `auth_secret` values (`user_push_subscriptions`) are encrypted with Fernet (`AES-128-CBC + HMAC`).
- **Tenant & License Isolation:** Server-side `(id, user_id)` ownership enforcement verified by cross-user negative tests (`401`/`403`/`404`). Personal provider mode (`personal_single_user`) is restricted to `PERSONAL_DATA_OWNER_EMAIL` and blocked in `ENVIRONMENT=production`.
- **Financial & AI Safeguards:** `Decimal` money/ratio/SIP math, stale-price execution and alert suppression, zero real-money brokerage execution, prompt-injection delimitation/refusal, daily AI usage caps (`HTTP 429`), and `NetworkOnly` Service Worker bypass for sensitive/live APIs.

---

## 9. External Integration Requirements

| Integration | Status in Codebase | Required to Activate Live |
|---|---|---|
| **Upstox India Market Data & Personal Fundamentals** | Implemented & mock-tested | Owner credentials (`UPSTOX_API_KEY`, `UPSTOX_API_SECRET`, `UPSTOX_REDIRECT_URI`), `DATA_LICENSE_MODE=personal_single_user`, `PERSONAL_DATA_OWNER_EMAIL`; daily OAuth re-authentication (`03:30 IST` expiry). |
| **Alpaca US Market Data** | Implemented & mock-tested | Owner credentials (`ALPACA_API_KEY_ID`/`ALPACA_API_SECRET_KEY` or read-only `ALPACA_OAUTH_*` with `scope=data`), `DATA_LICENSE_MODE=personal_single_user`, verified feed plan (`iex`/`sip`/`delayed_sip`). |
| **Commercial Multi-User Data Feeds** | Interface & license gates implemented | Signed commercial display licenses for NSE/BSE & US equities/fundamentals + `COMMERCIAL_IN_LICENSE_CONFIRMED=true` / `COMMERCIAL_US_LICENSE_CONFIRMED=true` + concrete commercial adapter credentials. |
| **SEC EDGAR US Fundamentals (`10-K`/`10-Q`)** | Implemented & mock-tested | Descriptive `SEC_EDGAR_USER_AGENT` in `backend/.env` + `US_FUNDAMENTALS_PROVIDER=sec_edgar`. |
| **Live News RSS Auto-Refresh** | Implemented & mock-tested | `NEWS_AUTO_REFRESH_ENABLED=true`, `NEWS_RSS_FEEDS_JSON`, and `DATA_LICENSE_MODE != "sample"`. |
| **External Generative LLM (`Gemini` / `OpenAI-Compatible`)** | Implemented & mock-tested | `AI_PROVIDER=gemini` or `openai_compatible` + backend `AI_API_KEY` (+ `AI_MODEL` / `AI_BASE_URL`). |
| **Opt-In Browser/Mobile Web Push** | Subscription storage, encryption & VAPID endpoint implemented | `VAPID_PUBLIC_KEY`, `VAPID_PRIVATE_KEY`, `VAPID_SUBJECT`, HTTPS/TLS, and a production push-delivery worker. |
| **Transactional Email (Verification / Reset)** | `local_outbox` & `smtp` transport implemented | `EMAIL_MODE=smtp` with `SMTP_*` credentials for real outbound email delivery. |

---

## 10. Production Deployment Readiness

Before serving public multi-user traffic in `ENVIRONMENT=production`, operators must provision:
1. **PostgreSQL 16+** (`DATABASE_URL=postgresql+asyncpg://...` with automated backups and `SELECT ... FOR UPDATE` row locking).
2. **Redis 7+** (shared multi-worker `QuoteCache`, distributed rate limiting, and `WebSocketStreamHub` Pub/Sub fan-out).
3. **Dedicated Background Worker Process** (decoupled alert evaluation loop, historical OHLCV syncs, news refresh, and VAPID push dispatch).
4. **HTTPS / TLS Termination** (required for `COOKIE_SECURE=true`, PWA Service Worker installation, and Web Push).
5. **Production Secrets & Observability** (strong random `APP_SECRET_KEY >= 32` chars, secret manager, structured log aggregation, and CI/CD pipelines).

---

## 11. Known Limitations

1. **No Live Broker Order Execution:** Long-only virtual paper trading only; no short selling, margin/leverage, or F&O.
2. **No Committed UI Screenshots:** Repository contains verified PWA PNG/SVG icon assets only; no static UI screenshots are checked in.
3. **Upstox V3 Binary Protobuf Streaming Optional:** When optional `.proto` binary decoding / `websockets` extras are absent, Upstox streaming gracefully uses verified REST `POLLING_FALLBACK`.
4. **On-Demand Alert Evaluation Locally:** Alerts evaluate deterministically via `POST /api/v1/alerts/evaluate`; continuous server-side alert polling and outbound VAPID Web Push dispatch require a dedicated production worker process.
5. **Theme Reload Persistence Note:** Live QA confirmed instant Dark/Light switching across SPA navigation; full browser page reload initializes from the authenticated user's persisted theme preference in `/settings` (or `localStorage` for guests).

---

## 12. Future Improvements

- **CI/CD & Production Containerization:** GitHub Actions workflows (`ci-backend.yml`, `ci-frontend.yml`, Playwright E2E) and production `Dockerfile` targets for backend, worker, and frontend.
- **Redis Cache & Distributed Stream Adapter:** Concrete Redis 7+ implementation of the existing `QuoteCache` and WebSocket fan-out protocols.
- **Dedicated Background Worker & Push Dispatcher:** Continuous alert rule evaluator, scheduled historical sync runner, and outbound VAPID Web Push delivery worker.
- **Dashboard & Chart Polish Extras:** Fullscreen chart modal, multi-symbol chart overlay, 52-week range gauge, watchlist sparklines, ticker strip, and Breaking News / Upcoming Earnings HomePage widgets.
- **Commercial Multi-User Data Adapters:** Concrete India (NSE/BSE + Ind-AS) and US commercial vendor adapters once licensing agreements are executed.
- **Future Regulated Broker Execution Track:** Optional live execution via `backend/app/brokers/base.py` (`ExecutionBrokerAdapter`) only if separately authorized under applicable regulatory approvals.
