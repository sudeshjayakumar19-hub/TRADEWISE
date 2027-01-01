# TRADEWISE — Definitive Six-Phase Master Product Blueprint & Technical Roadmap

**Document Status:** Permanent Authoritative Blueprint (All Six Phases Implemented, Verified & Published)  
**Last Updated:** 2027-01-01  
**Baseline Prior Tag:** `v1.2.0-phase2-m1.5` (`ffdb559efb75e73b764cfdc68746df121e013cd0`)  
**Six-Phase Release Tag:** `v2.0.0-six-phase-complete` (`b5a111a798198451eaa6426be177683f2a372c81`; Alembic head `e5f6a7b8c9d0`; `53` normalized tables; `89/89` backend tests across `26` modules & `50/50` frontend tests across `21` files)  
**Live Status Companion:** [PROJECT_STATUS.md](./PROJECT_STATUS.md)  
**Project Overview:** [README.md](./README.md)

---

## Executive Product Vision

**TRADEWISE** is a long-term, multi-user, AI-powered trading, investment research, and financial education platform for **Indian (NSE/BSE · INR)** and **United States (NYSE/NASDAQ · USD)** markets—designed to serve users from their very first stock-market lesson through structured chart analysis, fundamentals & financial statement evaluation, multi-currency portfolio & SIP planning, real-time news & event tracking, smart alerts on an installable daily-use mobile PWA, and grounded AI-assisted research.

This document is the permanent single source of truth combining:
1. The definitive **Six-Phase, 38-Milestone Product Structure** (`Phase 1` through `Phase 6`).
2. Every previously approved architecture decision, database design, provider/licensing guardrail, UI/UX design system specification, pre-staged backend contract (`backend/app/integrations/contracts.py`, `backend/app/brokers/base.py`), and acceptance criterion from:
   - Phase 1 Technical Architecture & Milestone Reports (`M1`–`M7`, `v1.0.0-phase1`)
   - Phase 2 Milestone 1 Real Market Data Foundation Plan & Reports (`M1.1`–`M1.4`, `v1.1.0-phase2-m1`)
   - Phase 2 Complete UI/UX Direction & Design System Blueprint
   - Phase 2 M1.5 Planning & Completion Reports (`M1.5a`–`M1.5b`, `v1.2.0-phase2-m1.5`)
   - Phase 2 M2 Architecture Report, Implementation Plan & Reports (`M2.1`–`M2.2`)

> **Reconciliation Principle:** Zero previously approved features, security safeguards, or architectural requirements are dropped. Every discrepancy between earlier Phase 2 drafts and the definitive six-phase architecture is explicitly documented and resolved in **Section 5 (Roadmap Reconciliation Ledger)**.

---

## 1. Global Architecture, Product & Compliance Requirements (All Six Phases)

These **17 non-negotiable platform invariants** apply across every phase, endpoint, database table, UI surface, background worker, and AI workflow:

1. **Dual-Market Support & Strict Currency Separation:** Full support for **India (`IN` — `NSE`/`BSE`, `INR ₹`, `Asia/Kolkata`, `IND_AS`)** and **United States (`US` — `NYSE`/`NASDAQ`, `USD $`, `America/New_York`, `US_GAAP`)**. Never mix INR and USD balances, holdings, P&L, fundamentals, SIP plans, or screener results, and never silently auto-convert currencies.
2. **Genuine Market-Data Priority:** Prioritize real, verified market, fundamental, and news integrations through provider-independent interfaces while keeping `DATA_LICENSE_MODE=sample` as the zero-cost public default.
3. **Zero Fabrication / Honest Provenance:** Never misrepresent sample data as live data. Never fabricate prices, financial statement figures, ratios, news articles, events, or live connectivity status. Never coerce missing financial values to `0` (`NULL` → `N/A` / `—`).
4. **Explicit Six-State Data Transparency:** Every displayed quote, chart, fundamental metric, financial statement, news item, alert, and AI citation must clearly identify **`LIVE` (`REALTIME`)**, **`DELAYED`**, **`CACHED`**, **`STALE`**, **`SAMPLE`**, or **`UNAVAILABLE`** (plus `EOD` / `OFFICIAL_FILING` where applicable), alongside provider/source name, exchange, currency, market open/closed status, and exact timestamp.
5. **Licensing & Entitlement Enforcement (`DATA_LICENSE_MODE`):**
   - `sample` *(public default)*: Offline, explicitly labelled educational datasets only; zero external network calls.
   - `personal_single_user`: Authorized personal broker adapters (`upstox_personal`, `alpaca_personal`, `upstox_personal_fundamentals`) strictly restricted to `PERSONAL_DATA_OWNER_EMAIL`, blocked in `ENVIRONMENT=production`, never cached into shared multi-user responses, never triggering non-owner alerts, and never injected into non-owner AI prompts.
   - `commercial_licensed`: Public multi-user real/delayed feeds enabled **only** with verified commercial display agreements (`COMMERCIAL_IN_LICENSE_CONFIRMED=true` / `COMMERCIAL_US_LICENSE_CONFIRMED=true`), plus U.S. federal public-domain SEC EDGAR filings with Fair Access rate compliance.
   - Zero paywall scraping, anti-bot bypassing, or unauthorized redistribution.
6. **Backend-Only Credentials & Zero Secret Exposure:** API keys, OAuth client secrets, Fernet-encrypted tokens, `SEC_EDGAR_USER_AGENT`, VAPID private keys, and LLM API keys live strictly in backend env vars or encrypted DB storage (`provider_oauth_tokens`). Never expose secrets in `frontend/`, API payloads, logs, or GitHub.
7. **Strict Multi-User Tenant Isolation:** Every user-owned table enforces server-side `(id, user_id)` ownership checks in repositories and services (plus composite foreign keys where applicable). Never trust a client-supplied `user_id`. Cross-user access attempts must return `403`/`404` without leaking existence or private data.
8. **Hardened Authentication & Session Security:** Argon2id password hashing, `HttpOnly`/`SameSite`/`Secure` cookies, double-submit CSRF + `Origin` validation on all state-changing routes and WebSockets, rate limiting on auth/sensitive endpoints, email verification, password reset, and session revocation.
9. **Paper Trading & Financial Integrity Controls:** Python `Decimal` for all monetary, share, fee, slippage, ratio, SIP, and P&L calculations (zero float money math), ACID transactions, PostgreSQL `SELECT ... FOR UPDATE` row locking, SQLite-safe concurrency, immutable cash ledgers, deterministic order execution, explicit virtual-money confirmations, and stale/missing price order rejection.
10. **No Unauthorized Real-Money Execution:** Preserve the broker-ready `ExecutionBrokerAdapter` interface (`backend/app/brokers/base.py`) for future authorized broker integrations, but **never** activate live brokerage order routing, real-money execution, leverage, short selling, or F&O execution without a separate, explicitly authorized regulated phase.
11. **Consistent Navy/Teal Fintech Design System:** Deep Midnight Navy (`#070D19` / `#0E1729` dark; `#F6F8FB` / `#FFFFFF` light) and Luminous Teal (`#0F766E` / `#14B8A6`) identity; `Inter` UI typography paired with `JetBrains Mono` (`tabular-nums`) for all financial numbers; `Comfortable` & `Compact` density modes; WCAG AA contrast and signed directional indicators (`▲`/`▼`).
12. **Dark & Light Theme Parity:** Instant, zero-flash Light, Dark, and System theme switching across every screen, chart canvas, modal, drawer, and PWA surface.
13. **Desktop, Tablet & Mobile Responsiveness:** Four-pillar collapsible desktop rail (`256px` / `72px`), global `⌘K` / `Ctrl+K` Command Palette, 5-tab mobile bottom bar (`Home`, `Markets`, `Research`, `Portfolio`, `More` bottom sheet), and zero page-level horizontal overflow at `390×844`.
14. **Installable Daily-Use Mobile PWA:** Valid `manifest.webmanifest`, Navy/Teal standard & maskable icon suite, Service Worker (`frontend/public/sw.js`) with strict `NetworkOnly` safety for live quotes/auth/paper-trading/portfolio/alerts/AI, safe offline mode (offline Academy & explicit offline banner), responsive mobile charts, and opt-in Web Push subscription support.
15. **Accessible Loading, Error, Stale & Empty States:** ARIA-compliant navigation/tablists/dialogs, keyboard focus management, skeleton loaders, explicit error/retry states, and honest empty/unavailable states everywhere.
16. **100% Preservation of Completed Functionality:** Every new milestone must preserve all existing routes, database migrations, authentication flows, paper trading rules, Academy content, risk calculator, journal, backtesting, real market-data engine, and stock workstation features.
17. **Production-Quality Testing, Security & Documentation Gate:** Every milestone must pass:
    - **Backend:** `ruff check app tests` (`0` errors), `alembic heads`/`current`/`check` (`1` linear head, `0` drift) + upgrade/downgrade round-trip, full `pytest` suite (including mocked offline provider tests, `Decimal` precision checks, license-mode tests, and cross-user isolation tests).
    - **Frontend:** `tsc -b --noEmit` (`0` errors), `eslint .` (`0` errors/warnings), full `vitest` suite, clean `vite build` with `React.lazy` route splitting.
    - **Browser QA:** Live desktop (`1440×900` Light/Dark) & mobile (`390×844`) verification with zero console/network errors and zero horizontal overflow.
    - **SEBI / SEC Non-Advisory Rule:** All research, screeners, SIP projections, alerts, and AI studio outputs are strictly educational, data-cited analytical synthesis—never guaranteed returns or personalized investment advice.

---

## 2. Six-Phase Master Dependency Graph & Overview

```mermaid
flowchart TD
    P1["PHASE 1 — Core Trading Platform<br/>(P1-M1 to P1-M7 · 28 Tables)<br/>STATUS: COMPLETED (v1.0.0-phase1)"]
    P2A["PHASE 2 — M1 Real Market Data & Shell<br/>(M1.1–M1.4, M1.5a–M1.5b · +6 → 34 Tables)<br/>STATUS: COMPLETED (v1.2.0-phase2-m1.5)"]
    P2B["PHASE 2 — M2.1 & M2.2 Workstation & Fundamentals<br/>(M2.1–M2.2 · +4 → 38 Tables)<br/>STATUS: COMPLETED & VERIFIED"]
    P2C["PHASE 2 — M2.3 & M2.4 Statements, Research & Screener<br/>(M2.3–M2.4 · ATR, Screener, Prefs Sync)<br/>STATUS: COMPLETED & VERIFIED"]
    P3["PHASE 3 — Portfolio Analytics & Investment Planning<br/>(M3.1–M3.5 · +3 → 41 Tables)<br/>STATUS: COMPLETED & VERIFIED"]
    P4["PHASE 4 — Market News & Events Intelligence<br/>(M4.1–M4.5 · +4 → 45 Tables)<br/>STATUS: COMPLETED & VERIFIED"]
    P5["PHASE 5 — Smart Alerts & Mobile PWA<br/>(M5.1–M5.5 · +4 → 49 Tables)<br/>STATUS: COMPLETED & VERIFIED"]
    P6["PHASE 6 — AI Research Studio & Trading Companion<br/>(M6.1–M6.6 · +4 → 53 Tables)<br/>STATUS: COMPLETED & VERIFIED"]
    PROD["PRE-PUBLIC PRODUCTION LAUNCH GATE<br/>(PostgreSQL 16+, Redis 7+, Workers, Commercial Licenses, CI/CD, HTTPS)"]

    P1 --> P2A --> P2B --> P2C
    P2C --> P3
    P2C --> P4
    P2C --> P5
    P3 --> P5
    P4 --> P5
    P2C --> P6
    P3 --> P6
    P4 --> P6
    P5 --> P6
    P5 -.-> PROD
    P6 -.-> PROD
```

| Phase | Title | Milestones | Completed | Status | Git Checkpoints |
|---|---|---|---:|---|---|
| **Phase 1** | Core Trading Platform | `P1-M1`–`P1-M7` | **7 / 7** | **Completed & Tagged** | `v1.0.0-phase1` (`091d202`) |
| **Phase 2** | Real Market Data, Stock Workstation & Fundamentals | `M1.1`–`M1.4`, `M1.5a`–`M1.5b`, `M2.1`–`M2.4` | **10 / 10** | **Completed & Verified** | `v1.1.0-phase2-m1`, `v1.2.0-phase2-m1.5`, `v2.0.0-six-phase-complete` |
| **Phase 3** | Portfolio Analytics & Investment Planning | `M3.1`–`M3.5` | **5 / 5** | **Completed & Verified** | `v2.0.0-six-phase-complete` |
| **Phase 4** | Market News & Events Intelligence | `M4.1`–`M4.5` | **5 / 5** | **Completed & Verified** | `v2.0.0-six-phase-complete` |
| **Phase 5** | Smart Alerts & Mobile Application | `M5.1`–`M5.5` | **5 / 5** | **Completed & Verified** | `v2.0.0-six-phase-complete` |
| **Phase 6** | AI Research Studio & Intelligent Trading Companion | `M6.1`–`M6.6` | **6 / 6** | **Completed & Verified** | `v2.0.0-six-phase-complete` |
| **Total** | **Full Six-Phase Platform** | **38 Milestones** | **38 / 38** | **100% Completed & Verified** | `v2.0.0-six-phase-complete` |

---

## 3. Detailed Phase-by-Phase & Milestone-by-Milestone Blueprint

---

### PHASE 1 — CORE TRADING PLATFORM
**Status:** **Completed (`v1.0.0-phase1`, commit `091d202`)**  
**Database Footprint:** `28` normalized tables across `6` linear Alembic migrations (`77dbf814f05a` → `3458b7ecd5e6`).

#### Completed Milestones (Preserve 100%)
1. **`P1-M1` — Project Setup & Architecture Foundation:** React + TypeScript + Vite + Tailwind CSS SPA; Python FastAPI + `pyproject.toml` + async SQLAlchemy 2.0 + Alembic PostgreSQL-ready/SQLite-dev backend; Light/Dark/System theme switcher; `/api/v1/health` & `/api/v1/ready`; Pytest & Vitest harnesses.
2. **`P1-M2` — Authentication Lifecycle & User Isolation:** Argon2id hashing, `HttpOnly`/`SameSite` session cookies, double-submit CSRF + `Origin` validation, rate-limited auth routes, registration, email verification, forgot/reset password, change password, session revocation, and strict `(id, user_id)` isolation (`users`, `user_preferences`, `user_sessions`, `email_verification_tokens`, `password_reset_tokens`).
3. **`P1-M3` — India & US Market Dashboard, Historical Sample Data, Interactive Charts & Watchlists:** NSE/BSE (`NIFTY 50`, `SENSEX`, `INR`) and NYSE/NASDAQ (`S&P 500`, `NASDAQ Composite`, `Dow Jones`, `USD`) dashboards; explicitly labelled sample OHLCV provider; TradingView Lightweight Charts (Candlestick, Line, Volume, Crosshair, Timeframes); 6 technical indicators (`SMA`, `EMA`, `RSI`, `MACD`, `Bollinger Bands`, `VWAP`); user-isolated IN/US watchlists (`instruments`, `market_candles`, `watchlists`, `watchlist_items`).
4. **`P1-M4` — Multi-User, Multi-Currency Paper Trading Engine:** Separate `INR` and `USD` virtual accounts with configurable starting capital; long-only Market & Limit Buy/Sell orders; deterministic `PaperExecutionEngine` implementing `ExecutionBrokerAdapter` (`backend/app/brokers/base.py`); configurable brokerage & slippage; stale/missing price rejection; `Decimal` math + immutable cash ledger reconciliation; portfolio holdings, order book, execution history, and audited account reset (`paper_trading_accounts`, `paper_positions`, `paper_orders`, `paper_trade_executions`, `paper_cash_ledger_entries`, `paper_account_reset_audits`).
5. **`P1-M5` — Interactive Trading Academy & Educational Glossary:** 3 levels (Beginner, Intermediate, Advanced), 9 modules, 36 structured lessons with embedded Lightweight Chart labs, server-graded quizzes & assessments (no pre-submit answer leakage), persistent progress & UTC streaks, searchable 24-term glossary, educational Paper Trading links, and `React.lazy` splitting (`education_courses`, `education_modules`, `education_lessons`, `education_quiz_questions`, `user_lesson_progress`, `user_quiz_attempts`, `user_learning_streaks`, `glossary_entries`).
6. **`P1-M6` — Risk Management Calculator & Personal Trading Journal:** `Decimal` INR/USD position-sizing & R:R calculator with fee impact, worked examples, and Paper Trading prefill bridge; Personal Trading Journal supporting manual & paper-linked records, tags, mistakes, currency-isolated statistics (excluding open trades from completed win rate), and equity curve (`journal_tags`, `journal_entries`, `journal_entry_tags`).
7. **`P1-M7` — Historical Strategy Backtesting & Performance Evaluation:** Deterministic causal backtester (`SMA Crossover`, `EMA Crossover`, `RSI Threshold`, `Bollinger Bands`) with zero look-ahead bias, next-candle-open fills, whole-share `Decimal` accounting, fees/slippage, explicit dataset window checks, `NIFTY50`/`SPX` benchmarks, entry/exit marker charts, equity/drawdown curves, saved history, and multi-strategy comparison (`backtest_runs`, `backtest_trades`).

**Phase 1 Preservation Acceptance Criteria:**
- All Phase 1 routes, APIs, database tables, security controls, and tests must continue passing without regression across Phases 2–6.

---

### PHASE 2 — REAL MARKET DATA, STOCK WORKSTATION AND FUNDAMENTALS
**Status:** **Implemented & Tested (`10 / 10` milestones complete; published in `v1.1.0-phase2-m1`, `v1.2.0-phase2-m1.5`, and `v2.0.0-six-phase-complete`)**  
**Database Footprint:** `38` cumulative normalized tables through Phase 2 (`7f4a2e9c1b08` → `a1b2c3d4e5f6`).  
**External Activation Note:** Sample mode works offline out of the box; Upstox India, Alpaca US, and SEC EDGAR live calls require external credentials/`SEC_EDGAR_USER_AGENT` or commercial licenses.

#### M1 — Real Market Data Foundation & Core Shell (`Implemented & Tagged`)
- **`M1.1` — Market Routing Fix, Transparency Contract & Schema (`v1.1.0-phase2-m1`):** Fixed `MarketService` IN/US provider routing; added `market_hours.py` (`Asia/Kolkata` & `America/New_York`); upgraded `DataProvenance`; enforced fail-closed `DATA_LICENSE_MODE`; staged `backend/app/integrations/contracts.py`; migration `7f4a2e9c1b08` (`instruments.isin`, intraday intervals `1m`–`1h`, `instrument_provider_mappings`, `market_quotes_cache`, `provider_health_snapshots`, `provider_oauth_tokens`).
- **`M1.2` — Resilient Real-Market Data Engine (`v1.1.0-phase2-m1`):** App-lifespan `MarketDataEngine`, pluggable `QuoteCache` (in-memory TTL dev / Redis-ready protocol), token-bucket rate limiter + backoff with jitter + circuit breaker, strict `Decimal` quote/candle validator, idempotent `HistoricalSyncService`, `ProviderHealthService`, and shared quote resolution for Watchlists & Paper Trading.
- **`M1.3` — Upstox India & Alpaca US Adapters + Streaming Hub (`v1.1.0-phase2-m1`):** Personal-mode `UpstoxMarketDataProvider` (IN) and `AlpacaMarketDataProvider` (US), Fernet-encrypted token vault, `CommercialVendorTemplate`, `WebSocketStreamHub` (reconnect/heartbeat), and authenticated Origin-checked `/api/v1/ws/markets`. *(Implemented & mock-tested; live streaming awaits owner credentials.)*
- **`M1.4` — Frontend Market Stream & Provider Health UI (`v1.1.0-phase2-m1`):** `useMarketStream` hook with exponential backoff & automatic REST polling fallback, honest intraday interval gating, and secret-free `ProviderHealthDrawer`.
- **`M1.5a` — Real Data Activation Readiness & Owner Diagnostics (`v1.2.0-phase2-m1.5`):** Verified ISO 6166 ISINs & provider mappings for all 18 seeded instruments; session-bound hashed OAuth CSRF states (`provider_oauth_states`) & read-only Alpaca OAuth (`scope=data`); persistent `historical_sync_jobs` (migration `9c3b1a7e4d20`); `DynamicUpstreamStreamManager` with graceful `POLLING_FALLBACK` when Upstox V3 `.proto` decoder is absent; owner-only `OwnerProvidersPanel` and dynamic provenance chrome.
- **`M1.5b` — Phase 2 Core Navigation Shell (`v1.2.0-phase2-m1.5`):** Four-pillar collapsible desktop rail, 5-tab mobile bottom bar + `More` sheet, global `⌘K`/`Ctrl+K` Command Palette, customizable Bento Dashboard foundation (`HomePage`), and Navy/Teal `Comfortable`/`Compact` density tokens.

#### M2 — Stock Workstation and Fundamentals (`Implemented & Tested — v2.0.0-six-phase-complete`)

##### `M2.1` — Stock Workstation Foundation (`Implemented & Tested`)
- Delivered: `/stocks/:symbol` lazy workstation, symbol/exchange disambiguation & alternate listing switcher, sticky `StockHeroHeader`, integrated `InteractiveChart` + indicators + intraday gating, `GET /api/v1/stocks/{symbol}`, tenant-isolated `GET /api/v1/stocks/{symbol}/my-activity` (`StockMyActivityTab`), deep links from `/markets`, `/`, and `⌘K`, and verified Command Palette `Enter`/focus restoration UX fix.

##### `M2.2` — Fundamentals and Company Profiles (`Implemented & Tested; Live SEC/Upstox Awaiting External Config`)
- Delivered: Separate `FundamentalsProvider` & fail-closed `FundamentalsProviderRegistry`; Alembic migration `4e8b2c9a1f30` creating 4 normalized tables (`company_profiles`, `financial_reporting_periods`, `financial_statement_lines`, `fundamental_metric_snapshots`); SEC EDGAR US (`PUBLIC_DOMAIN`, `<= 8 req/s`, verified CIKs), Upstox India (`PERSONAL_ONLY`), and Sample providers; exact `Decimal` ratio engine (`ratios.py`) distinguishing Reported vs. Derived metrics and banking/negative-EPS `N/A` disclosures; `GET /api/v1/stocks/{symbol}/fundamentals`, `/providers/fundamentals/health`, owner-only `/providers/fundamentals/{key}/sync`; `StockFundamentalsTab`, hero `Mkt Cap` pill, and overview `Company Snapshot`.

##### `M2.3` — Financial Statements and Historical Comparisons (`Implemented & Tested`)
- **Dependencies:** `M2.1`, `M2.2` (reuses `financial_reporting_periods` & `financial_statement_lines`).
- **Delivered Scope:**
  1. **Income Statement, Balance Sheet & Cash Flow Canonical Lines:** Full Income (`revenue`, `cost_of_revenue`, `gross_profit`, `operating_expenses`, `operating_income`, `interest_expense`, `pretax_income`, `net_income`, `eps_basic`, `eps_diluted`), Balance Sheet (`total_assets`, `current_assets`, `non_current_assets`, `total_liabilities`, `current_liabilities`, `non_current_liabilities`, `total_equity`, `cash_and_equivalents`, `total_debt`), and Cash Flow (`operating_cash_flow`, `investing_cash_flow`, `financing_cash_flow`, `capital_expenditures`, `free_cash_flow`, `dividends_paid`).
  2. **Quarterly, Annual & Consolidation Support:** Extended `SampleFundamentalsProvider` (`FY2022`–`FY2025` Annual + `8` Quarterly periods + Ind-AS Standalone for India) and `SecEdgarFundamentalsProvider` (`10-Q`/`10-Q/A` quarterly extraction alongside `10-K`/`10-K/A` with amendment/restatement tracking).
  3. **Historical Comparisons & Financial Analysis Engine:** Deterministic `Decimal` YoY/QoQ `%`, CAGR, margins, current ratio, D/E, net debt, FCF margin, OCF/NI, profitability consistency, and `chart_series`.
  4. **API & UI:** `GET /api/v1/stocks/{symbol}/financials` (`statement`, `period_type`, `consolidation`, `limit`), `StockFinancialsTab.tsx`, and `FinancialMetricChart.tsx` verified by `test_m2_3_financial_statements.py` and `StockFinancialsTab.test.tsx`.

##### `M2.4` — Research Integration, Screener & Stock Workstation Polish (`Implemented & Tested`)
- **Dependencies:** `M2.1`, `M2.2`, `M2.3`.
- **Delivered Scope:**
  - `StockResearchService` (`GET /api/v1/stocks/{symbol}/research`): Business overview, cited strengths/risks, valuation context, technical context (SMA/EMA/RSI/MACD/BB/ATR), synced filing references, and Phase 4 news feed wiring (`news_feed_status="ACTIVE"`).
  - Same-Market Stock Comparison (`GET /api/v1/stocks/compare`): Compare 2–4 equities strictly within `IN` (`INR`) or `US` (`USD`).
  - Market-Scoped Stock Screener & Sector Breadth (`GET /api/v1/markets/{market}/screener` + `MarketScreenerPanel.tsx` on `/markets`).
  - Wilder 14-period `ATR (14)` indicator in `indicator_service.py` & `InteractiveChart.tsx`.
  - Additive Alembic migration `a1b2c3d4e5f6` adding `density_mode` and `dashboard_config_json` to `user_preferences`.
  - Verified by `test_m2_4_research_and_screener.py`, `StockWorkstationPage.test.tsx`, and live desktop/mobile QA.
  - *Future Enhancement Note:* Optional chart extras (52-week range gauge, fullscreen chart modal, symbol compare overlay on chart, collapsible ticker strip, watchlist sparklines) are preserved as post-`v2.0.0` UI polish enhancements.

---

### PHASE 3 — PORTFOLIO ANALYTICS AND INVESTMENT PLANNING
**Status:** **Implemented & Tested (`5 / 5` milestones complete; published in `v2.0.0-six-phase-complete`)**  
**Database Footprint:** `+3` tables → `41` cumulative tables (Alembic revision `b2c3d4e5f6a7`: `portfolio_tracked_holdings`, `portfolio_allocation_targets`, `investment_plans`).  
**Dependencies:** Phase 1 Paper Trading & Risk Calculator + Phase 2 Market Data, Fundamentals & Stock Workstation.

- **`M3.1` — Portfolio Dashboard (`/portfolio`) (`Implemented & Tested`):** `PortfolioAnalyticsService` + `GET /api/v1/portfolio/analytics` strictly isolated by `(user_id, market)` (`IN` INR vs. `US` USD), plus visibly separated `portfolio_tracked_holdings` CRUD (`/api/v1/portfolio/tracked-holdings`).
- **`M3.2` — Holdings & Performance Analytics (`Implemented & Tested`):** Cost basis, validated reference valuation with provenance, realised/unrealised P&L, portfolio vs. benchmark (`NIFTY50`/`SPX`) equity curve, sector & holding allocation slices, HHI diversification rating, and simulated fee/slippage attribution.
- **`M3.3` — Risk & Capital Management (`Implemented & Tested`):** Invested exposure %, cash reserve %, single-stock & sector concentration risk notes, drawdown tracking, user-isolated **Target Allocation Rebalancer** (`/api/v1/portfolio/targets`), and Risk Calculator deep links.
- **`M3.4` — SIP & Long-Term Investment Planner (`Implemented & Tested`):** Deterministic `Decimal` monthly compounding engine (`POST /api/v1/portfolio/sip/calculate` + saved plans CRUD `/api/v1/portfolio/plans`) supporting lump-sum + monthly SIP, annual step-up %, Conservative/Moderate/Optimistic scenarios, inflation-adjusted real purchasing power, required monthly SIP goal solver, actual-vs-projected tracking, and explicit non-guaranteed disclaimers.
- **`M3.5` — Portfolio Integration & Polish (`Implemented & Tested`):** Integrated `/portfolio` into desktop `Portfolio & Execution` pillar and mobile `Portfolio` bottom tab (preserving `/paper-trading`), verified by `test_phase3_portfolio_and_sip.py`, `PortfolioPage.test.tsx`, and live desktop/mobile QA.

---

### PHASE 4 — MARKET NEWS AND EVENTS INTELLIGENCE
**Status:** **Implemented & Tested (`5 / 5` milestones complete; published in `v2.0.0-six-phase-complete`)**  
**Database Footprint:** `+4` tables → `45` cumulative tables (Alembic revision `c3d4e5f6a7b8`: `news_articles`, `corporate_events`, `macro_economic_events`, `news_refresh_logs`).  
**External Activation Note:** Curated sample news, corporate events, and macro calendars operate offline out of the box; live RSS auto-refresh activates when `NEWS_AUTO_REFRESH_ENABLED=true` and `NEWS_RSS_FEEDS_JSON` are configured outside `sample` mode.

- **`M4.1` — Financial News Infrastructure (`Implemented & Tested; Live RSS Awaiting External Config`):** Deduplicated `NewsArticle`, `CorporateEvent`, `MacroEconomicEvent`, and `NewsRefreshLog` tables; safe stdlib XML RSS/Atom feed parser (`catalog_and_providers.py`) with SHA-256 deduplication; fail-closed `DATA_LICENSE_MODE` filtering; owner-only `POST /api/v1/news/refresh` and optional FastAPI lifespan background refresh loop (`main.py`).
- **`M4.2` — News Feed (`/news`) (`Implemented & Tested`):** `GET /api/v1/news` (market, category, symbol, `official_only`, authenticated `watchlist_only`, keyword search, trending symbols) + `GET /api/v1/news/status`; responsive 3-column `MarketNewsPage.tsx` with `OFFICIAL FILING` badges, publisher attribution, and outbound links.
- **`M4.3` — Earnings & Corporate Events (`Implemented & Tested`):** `GET /api/v1/events/corporate` (`EARNINGS`, `DIVIDEND`, `SPLIT`, `BONUS`, `AGM`, `BOARD_MEETING`) + dedicated calendar tab on `/news`.
- **`M4.4` — Economic Calendar (`Implemented & Tested`):** `GET /api/v1/events/macro` (`IN`, `US`, `GLOBAL`; `HIGH`/`MEDIUM`/`LOW` importance; `previous`/`consensus`/`actual` columns for `RBI MPC`, `FOMC`, `CPI`, `GDP`, `NFP`) + dedicated calendar tab on `/news`.
- **`M4.5` — News Research Integration (`Implemented & Tested`):** Upgraded `/stocks/:symbol` `StockNewsFilingsTab.tsx` to display live attributed company news and corporate events alongside synced financial filings, and wired news/events into Phase 6 AI context; verified by `test_phase4_news_and_events.py`, `MarketNewsPage.test.tsx`, and live QA. *(Optional HomePage Breaking News / Upcoming Earnings widgets remain available as future dashboard enhancements.)*

---

### PHASE 5 — SMART ALERTS AND MOBILE APPLICATION
**Status:** **Implemented & Tested (`5 / 5` milestones complete; published in `v2.0.0-six-phase-complete`)**  
**Database Footprint:** `+4` tables → `49` cumulative tables (Alembic revision `d4e5f6a7b8c9`: `user_alert_rules`, `user_notifications`, `user_notification_preferences`, `user_push_subscriptions`).  
**External Activation Note:** In-app alerts, deterministic evaluator, quiet hours, rate caps, and PWA manifest/icons/Service Worker work locally; live browser/mobile Web Push delivery requires `VAPID_*` keys, HTTPS/TLS, and a production background push-dispatch worker.

- **`M5.1` — Alert Infrastructure (`Implemented & Tested`):** Strictly user-isolated alert, notification, preference, and Fernet-encrypted push subscription models (`models/alerts.py`) plus deterministic `AlertsAndNotificationsService` enforcing cooldowns, deduplication, stale-price suppression, UTC quiet hours, hourly rate caps, and license-mode owner isolation.
- **`M5.2` — Price & Technical Alerts (`Implemented & Tested`):** `PRICE_ABOVE`, `PRICE_BELOW`, `PCT_CHANGE`, `VOLUME_SPIKE`, `INDICATOR_RSI_ABOVE`, `INDICATOR_RSI_BELOW`, and `INDICATOR_MA_CROSS` (`EMA(20)` vs `SMA(20)`).
- **`M5.3` — Portfolio & Market Alerts (`Implemented & Tested`):** `WATCHLIST_MOVE`, `PORTFOLIO_DRAWDOWN`, `EARNINGS_EVENT`, `MARKET_NEWS`, and owner-only `PROVIDER_TOKEN_EXPIRY`.
- **`M5.4` — Notification Delivery & Management (`/alerts`) (`Implemented & Tested; Push Dispatch Requires Production Worker + VAPID`):** Full REST API (`/api/v1/alerts*`, `/api/v1/notifications*`, `/api/v1/push/*`), `AlertsPage.tsx` (rule builder, pause/resume/delete, `Evaluate Active Rules Now`, notification inbox, quiet hours & hourly cap preferences), Top-Bar unread Bell badge in `AppLayout.tsx`, and `Set Alert` deep link in `StockHeroHeader.tsx`.
- **`M5.5` — Installable PWA & Daily-Use Mobile Experience (`Implemented & Tested`):** Valid `frontend/public/manifest.webmanifest` (with shortcuts), Navy/Teal PNG icon suite (`icon-192.png`, `icon-512.png`, `icon-maskable-512.png`, `apple-touch-icon-180.png`), `frontend/public/sw.js` enforcing strict `NetworkOnly` bypass on auth/quotes/trading/portfolio/alerts/providers/AI and `StaleWhileRevalidate` on `/api/v1/education/` for offline Trading Academy reading, offline status banner, `beforeinstallprompt` install button, and verified zero horizontal overflow at `390×844`; verified by `test_phase5_alerts_and_notifications.py`, `AlertsPage.test.tsx`, and live QA.

---

### PHASE 6 — AI RESEARCH STUDIO AND INTELLIGENT TRADING COMPANION
**Status:** **Implemented & Tested (`6 / 6` milestones complete; published in `v2.0.0-six-phase-complete`)**  
**Database Footprint:** `+4` tables → `53` cumulative tables (Alembic revision `e5f6a7b8c9d0`: `ai_research_sessions`, `ai_research_messages`, `ai_saved_briefs`, `ai_usage_quotas`).  
**External Activation Note:** Zero-key `DeterministicGroundedProvider` runs out of the box with verified platform data; optional Gemini or OpenAI-compatible generative prose activates when `AI_PROVIDER` + backend `AI_API_KEY` are configured in `backend/.env`.

#### Core AI Grounding & Regulatory Contract (Enforced Across `M6.1`–`M6.6`)
- **Zero Fabrication:** Every quantitative value originates from verified backend `Decimal` computations and platform records.
- **4-Tier Separation:** Every stock analysis explicitly separates **(1) Verified Source Facts**, **(2) Calculated Platform Values**, **(3) Bullish/Neutral/Bearish Scenarios** (with invalidation conditions & uncertainty notes), and **(4) Analytical Interpretations**.
- **Non-Advisory Guarantee (SEBI/SEC Safe):** Mandatory educational non-advisory disclosure across all responses; never emits guaranteed buy/sell signals.
- **Security & Isolation:** Backend-only LLM keys, prompt-injection sanitization/refusal (`sanitize_user_prompt`), per-user UTC daily request quotas (`HTTP 429`), and strict `(id, user_id)` isolation.

- **`M6.1` — AI Infrastructure (`Implemented & Tested; External LLM Optional`):** Provider-independent `LLMProvider` protocol (`DeterministicGroundedProvider`, `GeminiLLMProvider`, `OpenAICompatibleLLMProvider` with automatic fallback), `AIResearchStudioService`, 4 user-isolated AI tables (`e5f6a7b8c9d0`), prompt sanitization, and daily quota tracking.
- **`M6.2` — AI Stock Research (`Implemented & Tested`):** `GET /api/v1/ai/stocks/{symbol}/analysis` (profile, fundamentals, statements, technicals, 6-dimension Company Quality Radar, anomalies, scenarios, sizing bridge) and `GET /api/v1/ai/stocks/compare` (same-market 2–4 peer comparison).
- **`M6.3` — AI Market Intelligence (`Implemented & Tested`):** `GET /api/v1/ai/markets/{market}/intelligence` delivering India (`NIFTY50`) / US (`SPX`) market regime classification (`TRENDING_UP`, `TRENDING_DOWN`, `RANGE_BOUND`, `HIGH_VOLATILITY`), sector leaders/laggards, 20-bar z-score Price/Volume/Gap Anomaly Detection, news highlights, and transparent quantitative watchlist matches.
- **`M6.4` — Trading Scenario Assistant (`Implemented & Tested`):** Structured Bullish/Neutral/Bearish scenarios with ATR-based reference zones, explicit invalidation conditions, illustrative `Decimal` Position Sizing Bridge linking to `/risk-calculator`, and `POST /api/v1/ai/strategies/compare` for comparing user's saved Backtest runs.
- **`M6.5` — Personal Trading Companion (`Implemented & Tested`):** `GET /api/v1/ai/coach/review` (strictly user-isolated review of Trading Journal entries & Paper Trading executions, recurring mistake detection, discipline checklist, and Trading Academy lesson links) + persisted grounded Q&A (`POST /api/v1/ai/chat`, `GET /api/v1/ai/sessions*`).
- **`M6.6` — Complete AI Integration (`/research` Studio & Global Copilot) (`Implemented & Tested`):** Dedicated `/research` Studio (`AIResearchStudioPage.tsx`), global `Ask AI` slide-over drawer (`AICopilotDrawer.tsx`) in `AppLayout.tsx`, deep link from `StockResearchTab.tsx`, and Saved Briefs library with one-click export to Trading Journal (`POST /api/v1/ai/briefs/{id}/export-journal` creating a transparent `MANUAL` research entry); verified by `test_phase6_ai_research.py`, `AIResearchStudioPage.test.tsx`, and live desktop/mobile QA.

---

## 4. Cross-Cutting Production Deployment & Commercial Licensing Track

To transition TRADEWISE from local/personal verification into a public multi-user production deployment:

1. **Database & Caching Infrastructure:** PostgreSQL 16+ (`postgresql+asyncpg`) with row-level locking and automated backups; Redis 7+ implementing `QuoteCache`, distributed rate-limiting, and multi-worker `WebSocketStreamHub` Pub/Sub fan-out.
2. **Background Worker Architecture:** Dedicated async worker/scheduler process for historical OHLCV syncs, news/event ingestion, and smart alert evaluation (decoupled from FastAPI request workers).
3. **Commercial Market Data & Fundamentals Licensing (`DATA_LICENSE_MODE=commercial_licensed`):**
   - India Market Data: Authorized NSE/BSE commercial web-display vendor (e.g., NSE Data & Analytics / TrueData / Global Datafeeds) + `COMMERCIAL_IN_LICENSE_CONFIRMED=true`.
   - India Fundamentals: Licensed Ind-AS commercial provider (e.g., Accord Fintech / CMOTS).
   - US Market Data: Commercial US display vendor (e.g., Twelve Data Business/Enterprise, Massive Commercial, Finnhub Commercial, or Alpaca Broker + CTA/UTP agreements) + `COMMERCIAL_US_LICENSE_CONFIRMED=true`.
   - US Fundamentals: Official SEC EDGAR (`PUBLIC_DOMAIN`, Fair Access compliant) or commercial vendor.
   - Commercial News: Licensed multi-user news wire beyond official filings/RSS attribution.
4. **CI/CD & Containerization (Recovered from Phase 1 Architecture Plan):** GitHub Actions pipelines (`ci-backend.yml`, `ci-frontend.yml`, `ci-e2e.yml`), production Dockerfiles (`docker/backend.Dockerfile`, `docker/frontend.Dockerfile`), HTTPS/TLS termination (required for `Secure` cookies, PWA Service Worker & Web Push), secret manager integration, monitoring/alerting, and static egress IP if required by Indian exchange/vendor whitelisting.
5. **Optional Personal Streaming Extras:** Optional Upstox V3 compiled `.proto` binary decoder & `websockets` package (graceful REST `POLLING_FALLBACK` already operates reliably).
6. **Future Authorized Broker Execution (Post-Phase 6 Separate Regulated Track):** Only via `backend/app/brokers/base.py` (`ExecutionBrokerAdapter`) if separately authorized with full regulatory and broker partner approval.

---

## 5. Roadmap Reconciliation Ledger

All conflicts, promotions, and recovered features across prior plans, reports, and code are explicitly tracked below so zero approved scope is lost:

| Source Plan / Artifact | Original Scope / Placement | Reconciled Placement | Resolution Notes |
|---|---|---|---|
| `phase_2_m1_5_planning_report.md` | Phase 2 `M3` (Portfolio Analytics & SIP) | **Phase 3 (`M3.1`–`M3.5`)** | Promoted to standalone phase and expanded into 5 milestones (adding dedicated Risk/Capital `M3.3`, Actual-vs-Projected SIP tracking `M3.4`, and cross-module polish `M3.5`). |
| `phase_2_m1_5_planning_report.md` | Phase 2 `M4` (Market News & Events) | **Phase 4 (`M4.1`–`M4.5`)** | Promoted to standalone phase and expanded into 5 milestones (separating News Infra, Feed, Earnings/Corporate Events, Macro Economic Calendar, and Stock Research Integration). |
| `phase_2_m1_5_planning_report.md` | Phase 2 `M5` (Smart Alerts & PWA) | **Phase 5 (`M5.1`–`M5.5`)** | Promoted to standalone phase and expanded into 5 milestones (separating Infra, Price/Tech + Volume Alerts, Portfolio/Event Alerts, Delivery + Quiet Hours/Frequency Controls, and Daily-Use Installable PWA). |
| `phase_2_m1_5_planning_report.md` | Phase 2 `M6` (AI Research Studio) | **Phase 6 (`M6.1`–`M6.6`)** | Promoted to standalone phase and expanded into 6 milestones (Infra, Stock Research, Market Intelligence + Regime/Anomalies, Trading Scenario Assistant, Personal Trading Companion + Journal/Paper Review, Complete Integration + Facts/Calculations/Estimates separation). |
| `phase_2_ui_ux_blueprint.md` §1.2, §2.1 & `contracts.py` | **Stock Screener (`ScreenerFilterSpec`) & Sector Heatmap** | **Phase 2 (`M2.4`)** | Recovered from UI/UX Blueprint & `contracts.py`; wired into `/markets` in `M2.4` and reused by Phase 6 Opportunity Discovery. |
| `phase_2_ui_ux_blueprint.md` §3.3 & `phase_2_m2_plan.md` | **3×3 Financial Charts Grid, Consolidated/Standalone & Quarterly `10-Q` Statements** | **Phase 2 (`M2.3`)** | Preserved intact and augmented with explicit restatement/amendment handling (`10-K/A`, `10-Q/A`). |
| `phase_2_ui_ux_blueprint.md` §3.3 & `phase_2_m1_5b_report.md` | **52W Range Tracker, ATR, Symbol Compare, Fullscreen Chart, Server-Side `user_preferences` Sync, Ticker Strip & Watchlist Sparklines** | **Phase 2 (`M2.4`)** | Recovered from UI/UX Blueprint & M1.5b deferred items so cross-device layout/density preferences and chart polish complete cleanly in Phase 2. |
| `phase_2_ui_ux_blueprint.md` §5.1 | **Optional Manual Tracked Personal Holdings separated from Paper Trading** | **Phase 3 (`M3.1`)** | Preserved with strict visual & database separation from simulated accounts. |
| `phase_2_m1_5_planning_report.md` | **Owner-Only Daily Upstox Token Expiry Alert & Service Worker `NetworkOnly` Live-Quote/Auth Safety Rule** | **Phase 5 (`M5.3`, `M5.5`)** | Implemented & verified in `alerts_service.py` and `frontend/public/sw.js`. |
| `phase_2_ui_ux_blueprint.md` §3.3 & §6.2 | **Company Quality Radar, Global Copilot Drawer, Export Brief to Journal** | **Phase 6 (`M6.2`, `M6.6`)** | Implemented & verified; mobile sticky stock dual-CTA bar tracked as future polish. |
| `architecture_plan.md` & `milestone_7_report.md` §8 | **GitHub Actions CI/CD, Dockerfiles, Multi-Year Backtest Depth & Optional Portfolio/Bracket Backtests** | **Section 4 (Production Gate) & Section 6 (Release Completion)** | Preserved in Production Launch Track; backtesting automatically gains multi-year depth from Phase 2 synced history. |

---

## 6. Final Release Completion Summary (`v2.0.0-six-phase-complete`)

- **Published Commit:** `b5a111a798198451eaa6426be177683f2a372c81` on `main` (`https://github.com/sudeshjayakumar19-hub/TRADEWISE`)
- **Annotated Release Tag:** `v2.0.0-six-phase-complete` (`3703a168b18223debc9afeac109a13c90a10f45d`)
- **Milestones Completed:** **`38 / 38`** across all six phases
- **Verified Engineering Gate:** `14` linear Alembic migrations (`53` tables, `0` drift), `Ruff` (`0` errors), `89/89` Pytest tests (`26` modules), `TypeScript` (`0` errors), `ESLint` (`0` errors), `50/50` Vitest tests (`21` files), clean `Vite` production build (`6.17s`), and live desktop (`1440×900`) & mobile (`390×844`) QA (`0` console errors, `0` horizontal overflow).

### Post-Implementation Classification Matrix

| Category | Items |
|---|---|
| **Implemented & Tested (Active Locally Out of the Box)** | Auth & user isolation, IN/US Sample Markets & Screener, 7 Technical Indicators, Watchlists, Paper Trading (`INR`/`USD`), Trading Academy & Glossary, Risk Calculator, Trading Journal, Backtesting, Stock Workstation (all 6 tabs + Financial Statements + Research), Portfolio Analytics & SIP Planner, Sample News/Corporate/Macro Calendars, In-App Smart Alerts & Quiet Hours, Installable PWA (`manifest.webmanifest`, icons, `sw.js`), and Zero-Key Deterministic AI Research Studio + Copilot Drawer. |
| **Implemented — Awaiting External Credentials / Config** | Live Upstox India (`UPSTOX_*`), Live Alpaca US (`ALPACA_*`), Live SEC EDGAR (`SEC_EDGAR_USER_AGENT`), Live RSS News Auto-Refresh (`NEWS_AUTO_REFRESH_ENABLED` + `NEWS_RSS_FEEDS_JSON`), External Generative LLM (`AI_PROVIDER=gemini\|openai_compatible` + `AI_API_KEY`), SMTP Email (`EMAIL_MODE=smtp`), and VAPID Web Push keys (`VAPID_*`). |
| **Optional Production Infrastructure** | PostgreSQL 16+, Redis 7+ (`QuoteCache` / WS Pub-Sub), Dedicated Background Worker (continuous alert evaluator & push dispatcher), HTTPS/TLS termination, GitHub Actions CI/CD, production Dockerfiles, and Commercial Multi-User Market Data Licenses (`COMMERCIAL_*_LICENSE_CONFIRMED`). |
| **Future Enhancements (Post-`v2.0.0`)** | Fullscreen chart modal, chart symbol overlay, 52-week range gauge, watchlist sparklines, collapsible ticker strip, Breaking News/Earnings HomePage widgets, optional Upstox V3 binary `.proto` decoder, and any separately authorized regulated live-broker execution track. |
