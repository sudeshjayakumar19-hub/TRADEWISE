# TRADEWISE — Definitive Six-Phase Master Product Blueprint & Technical Roadmap

**Document Status:** Permanent Authoritative Blueprint (All Six Phases Implemented, Verified & Released)  
**Last Updated:** 2026-12-31  
**Baseline Prior Tag:** `v1.2.0-phase2-m1.5` (`ffdb559efb75e73b764cfdc68746df121e013cd0`)  
**Six-Phase Release Tag:** `v2.0.0-six-phase-complete` (`Alembic head e5f6a7b8c9d0`; `53` normalized tables; `89/89` backend tests & `50/50` frontend tests passing)  
**Live Status Companion:** [PROJECT_STATUS.md](./PROJECT_STATUS.md)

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
14. **Installable Daily-Use Mobile PWA:** Valid `manifest.webmanifest`, Navy/Teal standard & maskable icon suite, Workbox Service Worker with strict `NetworkOnly` safety for live quotes/auth/paper-trading, safe offline mode (offline Academy & explicit offline banner), touch-friendly mobile charts, and opt-in Web Push notifications.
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
**Status:** **In Progress (`8 / 10` milestones complete; `M2.3` is next; do NOT restart `M1.1`–`M2.2`)**  
**Current Database Footprint:** `38` normalized tables (Alembic head `4e8b2c9a1f30`).

#### M1 — Real Market Data Foundation & Core Shell (`Completed & Tagged`)
- **`M1.1` — Market Routing Fix, Transparency Contract & Schema (`v1.1.0-phase2-m1`):** Fixed `MarketService` IN/US provider routing; added `market_hours.py` (`Asia/Kolkata` & `America/New_York`); upgraded `DataProvenance`; enforced fail-closed `DATA_LICENSE_MODE`; staged `backend/app/integrations/contracts.py`; migration `7f4a2e9c1b08` (`instruments.isin`, intraday intervals `1m`–`1h`, `instrument_provider_mappings`, `market_quotes_cache`, `provider_health_snapshots`, `provider_oauth_tokens`).
- **`M1.2` — Resilient Real-Market Data Engine (`v1.1.0-phase2-m1`):** App-lifespan `MarketDataEngine`, pluggable `QuoteCache` (in-memory TTL dev / Redis-ready protocol), token-bucket rate limiter + backoff with jitter + circuit breaker, strict `Decimal` quote/candle validator, idempotent `HistoricalSyncService`, `ProviderHealthService`, and shared quote resolution for Watchlists & Paper Trading.
- **`M1.3` — Upstox India & Alpaca US Adapters + Streaming Hub (`v1.1.0-phase2-m1`):** Personal-mode `UpstoxMarketDataProvider` (IN) and `AlpacaMarketDataProvider` (US), Fernet-encrypted token vault, `CommercialVendorTemplate`, `WebSocketStreamHub` (reconnect/heartbeat), and authenticated Origin-checked `/api/v1/ws/markets`.
- **`M1.4` — Frontend Market Stream & Provider Health UI (`v1.1.0-phase2-m1`):** `useMarketStream` hook with exponential backoff & automatic REST polling fallback, honest intraday interval gating, and secret-free `ProviderHealthDrawer`.
- **`M1.5a` — Real Data Activation Readiness & Owner Diagnostics (`v1.2.0-phase2-m1.5`):** Verified ISO 6166 ISINs & provider mappings for all 18 seeded instruments; session-bound hashed OAuth CSRF states (`provider_oauth_states`) & read-only Alpaca OAuth (`scope=data`); persistent `historical_sync_jobs` (migration `9c3b1a7e4d20`); `DynamicUpstreamStreamManager` with graceful `POLLING_FALLBACK` when Upstox V3 `.proto` decoder is absent; owner-only `OwnerProvidersPanel` and dynamic provenance chrome.
- **`M1.5b` — Phase 2 Core Navigation Shell (`v1.2.0-phase2-m1.5`):** Four-pillar collapsible desktop rail, 5-tab mobile bottom bar + `More` sheet, global `⌘K`/`Ctrl+K` Command Palette, customizable Bento Dashboard foundation (`HomePage`), and Navy/Teal `Comfortable`/`Compact` density tokens.

#### M2 — Stock Workstation and Fundamentals

##### `M2.1` — Stock Workstation Foundation (`Completed & Approved — Uncommitted`)
- Preserve: `/stocks/:symbol` lazy workstation, symbol/exchange disambiguation & alternate listing switcher, sticky `StockHeroHeader`, integrated `InteractiveChart` + indicators + intraday gating, `GET /api/v1/stocks/{symbol}`, tenant-isolated `GET /api/v1/stocks/{symbol}/my-activity` (`StockMyActivityTab`), deep links from `/markets`, `/`, and `⌘K`, and verified Command Palette `Enter`/focus restoration UX fix.

##### `M2.2` — Fundamentals and Company Profiles (`Implemented, Tested & Approved — Pending Git Checkpoint Verification`)
- Preserve: Separate `FundamentalsProvider` & fail-closed `FundamentalsProviderRegistry`; Alembic migration `4e8b2c9a1f30` creating 4 normalized tables (`company_profiles`, `financial_reporting_periods`, `financial_statement_lines`, `fundamental_metric_snapshots`); SEC EDGAR US (`PUBLIC_DOMAIN`, `<= 8 req/s`, verified CIKs), Upstox India (`PERSONAL_ONLY`), and Sample providers; exact `Decimal` ratio engine (`ratios.py`) distinguishing Reported vs. Derived metrics and banking/negative-EPS `N/A` disclosures; `GET /api/v1/stocks/{symbol}/fundamentals`, `/providers/fundamentals/health`, owner-only `/providers/fundamentals/{key}/sync`; `StockFundamentalsTab`, hero `Mkt Cap` pill, and overview `Company Snapshot`.

##### `M2.3` — Financial Statements and Historical Comparisons *(NEXT IMPLEMENTATION MILESTONE — Not Started)*
- **Dependencies:** `M2.1`, `M2.2` (reuses `financial_reporting_periods` & `financial_statement_lines` tables; add additive columns/indexes only if needed for restatement/amendment metadata).
- **Backend & Data Integrity Scope:**
  1. **Income Statement Canonical Lines:** `revenue`, `cost_of_revenue`, `gross_profit`, `operating_expenses`, `operating_income`, `interest_expense`, `pretax_income`, `net_income`, `eps_basic`, `eps_diluted` (where available).
  2. **Balance Sheet Canonical Lines:** `total_assets`, `current_assets`, `non_current_assets`, `total_liabilities`, `current_liabilities`, `non_current_liabilities`, `total_equity` (shareholders' equity), `cash_and_equivalents`, `total_debt` (short + long-term debt where available).
  3. **Cash Flow Statement Canonical Lines:** `operating_cash_flow`, `investing_cash_flow`, `financing_cash_flow`, `capital_expenditures`, `free_cash_flow` (explicitly marked `Derived` when computed as `OCF - CapEx`, or `Reported` when supplied directly), `dividends_paid`.
  4. **Quarterly, Annual & Consolidation Support:**
     - Extend `SampleFundamentalsProvider`, `SecEdgarFundamentalsProvider` (`10-Q` ~90-day duration filtering alongside `10-K` annual filings), and `UpstoxPersonalFundamentalsProvider` (`yearly`/`quarterly` + `consolidated`/`standalone`) to deliver **5Y–10Y Annual** and **8Q–12Q Quarterly** histories.
  5. **Historical Comparisons & Financial Analysis Engine:**
     - Deterministic `Decimal` computation of **YoY growth (%)**, **Sequential QoQ growth (%)** (for quarterly views), multi-year CAGR/trends, profitability margin trends (Gross/Operating/Net %), debt & liquidity ratios (Current Ratio, Debt-to-Equity, Net Debt where available), cash conversion (`OCF / Net Income`, FCF margin), earnings consistency metrics, and financial health summary comparisons.
  6. **Strict Data Integrity & Restatement Handling:**
     - Fiscal-period alignment (`fiscal_year`, `fiscal_quarter`, `period_start_date`, `period_end_date`, `fiscal_year_end_month`), strict currency & base-unit normalization (`Numeric(22, 4)`), explicit display unit scale (`INR in Crores` / `USD in Millions`), exact `filing_date` vs. `period_end_date`, **restatement & amendment tracking** (e.g., `10-K/A`, `10-Q/A`, `is_restated` / `amended_from_accession_id` / superseding filing date priority so latest authoritative filing wins without silent duplication), full source provenance, `Reported` vs. `Derived` badges, and `NULL` → `—` / `N/A` for missing lines (never fabricated `0`).
  7. **API Endpoint:** `GET /api/v1/stocks/{symbol}/financials` (`statement=income|balance_sheet|cash_flow|all`, `period_type=annual|quarterly`, `consolidation=consolidated|standalone`, `limit`), optional-auth owner-aware with full `DataProvenance`.
- **Frontend UI Scope (`/stocks/:symbol` `Financial Statements` Tab):**
  - Dedicated sub-tabs / views for **Income Statement**, **Balance Sheet**, and **Cash Flow Statement**.
  - Period controls: **Annual | Quarterly**, **Consolidated | Standalone** (with honest unavailable state when a source supplies only one), **5Y | 10Y / 8Q | 12Q** selector, and **YoY / QoQ % delta toggle**.
  - Sticky-first-column responsive comparison table (`tabular-nums`), explicit currency/unit/accounting-standard/filing-date header, restatement indicator badge where applicable, and `Reported` / `Derived` / `—` indicators.
  - **Historical Comparison & Financial Performance Charts** (`FinancialMetricChart.tsx` delivering the approved 3×3 visual grid: Revenue & Operating Income, Net Income, Free Cash Flow, Gross Profit & OpEx, EPS, Total Assets vs. Liabilities, Cash vs. Debt, Profitability Margins %, and Debt/Liquidity & Valuation trends).
- **Acceptance Criteria:**
  - All 3 statements render exact `Decimal` figures and verified YoY/QoQ % changes for India (`IND-AS · ₹ Cr`) and US (`US-GAAP · $M/$B`); banking/non-applicable lines show `—`/`N/A`.
  - Restatement/amendment tests confirm amended filings supersede cleanly without duplicate rows or fabricated zeros.
  - SEC EDGAR `10-Q` & `10-K` and Upstox annual/quarterly mocked-HTTP tests pass 100%; mobile `390×844` confines horizontal scrolling inside the statement table (`0` page overflow).

##### `M2.4` — Research Integration, Screener & Stock Workstation Polish *(Not Started)*
- **Dependencies:** `M2.1`, `M2.2`, `M2.3`.
- **Backend Scope:**
  - **`StockResearchService` (`GET /api/v1/stocks/{symbol}/research`):** Integrates company profile, fundamentals, financial statements, and technical indicators into a unified data-traceable research payload: Business Overview, Fundamental Strengths & Risk Watchpoints (**every statement backed by a structured `citation` object** with `source_label`, `period_label`, `metric_key`, `metric_value`, `as_of`, `is_sample`), Valuation Context (multiples vs. historical snapshots), Technical Indicators Context (descriptive non-advisory readings from SMA/EMA/RSI/MACD/Bollinger/VWAP/ATR), typed `AIResearchContextPacket` ready for Phase 6, and Phase 4 `News & Filings` hook payload (exposing synced filing accession references + explicit `news_feed_status: "PLANNED_PHASE_4"`).
  - **Stock Comparison API (`GET /api/v1/stocks/compare`):** Compare 2–4 instruments within the **same market & currency** (`IN` INR or `US` USD) across price performance, valuation multiples, growth, margins, leverage, and cash generation—never mixing currencies.
  - **Recovered Approved Feature — Market-Scoped Stock Screener & Sector Breadth (`GET /api/v1/markets/screener`):** Implements `ScreenerFilterSpec` from `contracts.py` (strictly `IN` or `US` scoped; filters by exchange, sector, price, volume, % change, and available fundamental metrics backed by DB cache—zero per-keystroke external calls) plus Sector Performance summary.
  - **Recovered Approved Feature — Server-Side Workspace Preference Sync:** Additive Alembic migration adding `density_mode` (`comfortable` | `compact`) and `dashboard_config_json` to `user_preferences` for cross-device persistence.
- **Frontend Scope:**
  - Build `StockResearchTab.tsx` (integrated profile/fundamentals/statements/technicals synthesis with clickable citations, reserved Phase 6 AI slot, non-advisory disclosure) and `StockNewsFilingsTab.tsx` (synced filings + clean Phase 4 hook).
  - Seamless cross-tab jump links across `Overview & Chart`, `Fundamentals`, `Financial Statements`, `Research`, `News & Filings`, and `My Activity`, plus an inline **Compare Stocks** workflow (same-market side-by-side comparison).
  - **Recovered Chart & Dashboard Enhancements (UI/UX Blueprint §2.1 & §3.3):** 52-Week Range Tracker, ATR indicator toggle, symbol compare overlay, fullscreen chart mode on `/stocks/:symbol`; Stock Screener & Sector Performance panel on `/markets`; collapsible Market Ticker Strip & inline Watchlist Sparklines on `/`.
  - End-to-end loading/error/stale/unavailable/empty state audit, WCAG keyboard & contrast audit, Light/Dark & `Comfortable`/`Compact` density audit, security & tenant-isolation audit, and full desktop + mobile QA.
- **Phase 2 Completion Criteria:**
  - Phase 2 is complete **only** when `M2.3` and `M2.4` pass the full Standard Milestone Quality Gate, all `M2.1`–`M2.4` changes are audited, and the Phase 2 checkpoint (`v2.0.0-phase2`) is verified.

---

### PHASE 3 — PORTFOLIO ANALYTICS AND INVESTMENT PLANNING
**Status:** **Not Started (`0 / 5` milestones)**  
**Dependencies:** Phase 1 Paper Trading & Risk Calculator + Phase 2 Market Data, Fundamentals & Stock Workstation.

#### `M3.1` — Portfolio Dashboard (`/portfolio`)
- **Backend:** `PortfolioAnalyticsService` + `GET /api/v1/portfolio/summary` strictly scoped by `(user_id, market)` (`IN` INR or `US` USD): total portfolio value, available capital/cash, invested amount, holdings overview, investment distribution, realised & unrealised P&L, daily & overall return % (reconciled deterministically from `paper_trading_accounts`, `paper_positions`, `paper_trade_executions`, and `paper_cash_ledger_entries` in `Decimal`).
- **Recovered Optional Tracked Personal Holdings Separation:** Support optional manual user-tracked holdings (`portfolio_tracked_holdings`, additive migration) visibly isolated from `SIMULATED_PAPER` accounts—never silently merged or auto-FX-converted.
- **Frontend:** Unified `/portfolio` lazy route with prominent `🇮🇳 India Portfolio (INR ₹)` | `🇺🇸 US Portfolio (USD $)` switcher, explicit `SIMULATED VIRTUAL PORTFOLIO` banner, Hero KPI summary card, holdings overview cards, and investment distribution summary.

#### `M3.2` — Holdings and Performance Analytics
- **Backend:** `GET /api/v1/portfolio/holdings`, `GET /api/v1/portfolio/performance`, `GET /api/v1/portfolio/allocation`:
  - Per-holding quantity, average purchase price, cost basis, current validated reference valuation (with provenance), realised & unrealised returns, portfolio weight %.
  - Historical **Portfolio Equity Curve** (`1D`, `1W`, `1M`, `3M`, `1Y`, `ALL`) reconstructed from immutable ledger + historical candles, normalized against the matching market benchmark (`NIFTY 50` for `IN`, `S&P 500` for `US`).
  - **Sector & Instrument Allocation** and **Diversification Analytics** (sector breakdown via `instruments.sector` / `company_profiles.industry`, cash weight, effective holdings count / HHI concentration metric, top contributors/detractors, and cumulative brokerage/slippage friction attribution).
- **Frontend:** Interactive Equity Curve vs. Benchmark chart, Allocation Donut Ring, Performance Attribution card, and searchable/filterable Positions, Open Orders, Order History, Trade Executions & Cash Ledger tabs.

#### `M3.3` — Risk and Capital Management
- **Backend:** `GET /api/v1/portfolio/risk` + CRUD for user-owned `portfolio_allocation_targets` (additive migration, `(id, user_id)` isolated):
  - Portfolio exposure (% invested vs. cash), largest single-stock & sector concentration risk flags, aggregate capital at risk (linked with Risk Calculator / Journal stop-loss levels where present), risk/reward summary across open positions, rolling & maximum drawdown monitoring, and **Target Allocation Rebalancer** (exact `Decimal` drift vs. user targets and illustrative rebalance amounts—strictly non-advisory).
- **Frontend:** Portfolio Risk & Exposure Meter, Drawdown Monitor card, Target Allocation Rebalancer view, and one-click position-sizing launch to Phase 1's Risk Management Calculator (`/risk-calculator`).

#### `M3.4` — SIP and Long-Term Investment Planner
- **Backend:** Additive Alembic migration for user-owned `investment_plans` & `investment_plan_contributions` (strictly `(user_id, market, currency)` isolated):
  - Deterministic `Decimal` SIP & Goal Compounding Engine supporting lump-sum + monthly SIP contributions, optional annual step-up %, configurable horizon, multi-scenario return bands (`Conservative` / `Moderate` / `Optimistic`), optional inflation adjustment (nominal vs. real value), monthly/annual contribution schedules, goal-based required monthly SIP solver, and **Actual vs. Projected Performance Tracking** (comparing recorded contributions/portfolio value against the illustrative plan trajectory).
  - Mandatory explicit disclosure on every API response and UI view: *"Illustrative mathematical estimate only — not a guaranteed return."*
- **Frontend:** `/portfolio?tab=planner` interactive SIP & Goal Planner with separate `INR (₹)` and `USD ($)` modes, stacked area chart (`Total Invested` vs. `Illustrative Projected Value` vs. `Actual Progress` + inflation line), scenario comparison cards, and downloadable/viewable contribution schedule.

#### `M3.5` — Portfolio Integration and Polish
- Deep-link integration connecting **Watchlists**, **Paper Trading**, **Stock Workstation (`/stocks/:symbol`)**, **Risk Calculator**, and **Trading Journal** (row actions: `Analyze Chart`, `Size Risk`, `Log in Journal`, `Paper Trade`).
- Upgrade desktop `Portfolio & Execution` pillar & mobile `Portfolio` bottom tab cleanly (preserving `/paper-trading` route 100%).
- Comprehensive backend/frontend tests (`Decimal` reconciliation, strict `INR`/`USD` isolation, cross-user isolation, non-guaranteed disclaimers), security audit, and desktop/mobile QA.

---

### PHASE 4 — MARKET NEWS AND EVENTS INTELLIGENCE
**Status:** **Not Started (`0 / 5` milestones)** *(Core contracts already pre-staged in `backend/app/integrations/contracts.py`)*  
**Dependencies:** Phase 2 Market Data, Instrument Catalog (ISINs/CIKs) & Stock Workstation.

#### `M4.1` — Financial News Infrastructure
- **Database (Additive Alembic Migration):** `news_articles` (unique `(provider_key, external_id)` for deduplication, `is_official_filing`, `is_sample`, `redistribution_scope`, `provenance_source`, `published_at`, `fetched_at`), `news_article_instruments` (instrument tagging & relevance metadata), `corporate_events`, and `macro_economic_events`.
- **Provider Architecture:** Implement `NewsFeedProvider` and `CorporateEventsProvider` registries under fail-closed `DATA_LICENSE_MODE`:
  - `sample` *(public default)*: Explicitly labelled curated India/US demonstration news, filings, earnings, and macro fixtures.
  - Official / Public-Domain / Permitted Feeds: SEC EDGAR `8-K`/`10-K`/`10-Q` filing announcements + attributed official/permitted RSS feeds (headline + concise factual summary + outbound source URL only — **zero paywall scraping**).
  - `personal_single_user`: Owner-only Alpaca News adapter (and permitted personal feeds) strictly isolated from non-owners.
  - `commercial_licensed`: Pluggable commercial multi-user news wire adapter interface.
- Idempotent ingestion, caching, rate limiting, duplicate suppression, and provider health reporting.

#### `M4.2` — News Feed (`/news`)
- **Backend API:** `GET /api/v1/news` supporting `market=ALL|IN|US|GLOBAL`, `category` (`TOP_STORIES`, `EARNINGS`, `EXCHANGE_FILING`, `MACRO`, `SECTOR`, `CORPORATE_ACTION`), `symbol`, `official_only`, `watchlist_only` (authenticated, user-isolated), keyword search, and pagination; plus `GET /api/v1/news/trending`.
- **Frontend (`/news` lazy route):** Responsive 3-column desktop / stacked mobile wire with filter bar, clear visual distinction between **`Official Exchange Filing`** and **`Market News`** badges, exact relative + localized (`IST`/`ET`/`UTC`) timestamps, publisher attribution, clickable ticker chips linking to `/stocks/:symbol`, article detail preview drawer, and outbound source link (`rel="noopener noreferrer"`).

#### `M4.3` — Earnings and Corporate Events
- **Backend API:** `GET /api/v1/events/corporate` filtering by `market`, `symbol`, `event_type` (`EARNINGS`, `DIVIDEND`, `SPLIT`, `BONUS`, `AGM`, `BOARD_MEETING`), date range (`upcoming` vs. `historical`), and `watchlist_only`.
- **Frontend:** Dedicated **Earnings & Corporate Actions Calendar** panel/tab on `/news` tracking upcoming quarterly results, dividend ex-dates, splits, bonuses, board meetings, and historical event records with clear source attribution.

#### `M4.4` — Economic Calendar
- **Backend API:** `GET /api/v1/events/macro` supporting country/market filters (`IN`, `US`, `GLOBAL`), importance filters (`HIGH`, `MEDIUM`, `LOW`), and date ranges covering central bank decisions (`RBI MPC`, `US FOMC`), inflation (`India CPI`, `US CPI/PCE`), employment (`US Non-Farm Payrolls`, unemployment), and GDP releases with `previous`, `consensus`, and `actual` columns + exact timezone-aware timestamps.
- **Frontend:** Interactive **Macro Economic Calendar** view & right-rail strip on `/news` with importance badges and timezone clarity.

#### `M4.5` — News Research Integration
- Replace the Phase 2 placeholder in `/stocks/:symbol` **`News & Filings`** tab with live/attributed stock-linked news, official exchange filings, and upcoming/historical company events—alongside factual relevance tags (e.g., *Earnings*, *Regulatory*, *Capital Action*) and quick links to related fundamentals & charts.
- Add **Breaking News** and **Upcoming Earnings** widgets to the customizable `/` Dashboard widget registry.
- Wire attributed news & events into `AIResearchContextPacket` for Phase 6.
- Complete full regression, attribution/licensing audit, cross-user watchlist-filter isolation tests, and desktop/mobile QA.

---

### PHASE 5 — SMART ALERTS AND MOBILE APPLICATION
**Status:** **Not Started (`0 / 5` milestones)** *(Core notification contracts pre-staged in `backend/app/integrations/contracts.py`)*  
**Dependencies:** Phase 2 Market Data/Indicators, Phase 3 Portfolio Analytics, Phase 4 News & Events.

#### `M5.1` — Alert Infrastructure
- **Database (Additive Alembic Migration):**
  - `user_alert_rules` (`user_id` FK, `instrument_id` nullable, `market`, `alert_type`, validated `condition_json`, `is_active`, `cooldown_minutes`, `expires_at`, `last_triggered_at`, `trigger_count`, `delivery_channels_json`).
  - `user_notifications` (`user_id`, `alert_rule_id`, `category`, `title`, `body`, `deep_link`, `provenance_json`, `is_read`, `read_at`, `delivery_status`, `created_at`).
  - `user_notification_preferences` (`user_id` unique, `in_app_enabled`, `web_push_enabled`, `quiet_hours_start`, `quiet_hours_end`, `timezone`, `max_notifications_per_hour`).
  - `user_push_subscriptions` (`user_id`, `endpoint`, `p256dh_key`, encrypted `auth_secret`, `user_agent`, `is_active`).
- **License-Isolated Alert Evaluation Engine:** Background/stream evaluator enforcing deduplication, cooldowns, **stale/unavailable price suppression** (never fires price alerts on stale ticks), and **strict owner/tenant isolation** (personal Upstox/Alpaca feeds evaluate owner rules only—never triggering non-owner alerts).

#### `M5.2` — Price and Technical Alerts
- Implement deterministic evaluators and creation forms (`Decimal`-validated thresholds) for:
  - Price Above / Price Below target.
  - Intraday / Period Percentage Move (`+/- %`).
  - **Volume Conditions** (e.g., volume spike `>= N×` 20-day average volume or absolute volume threshold).
  - Technical Indicator Thresholds: **RSI** overbought/oversold cross, **Moving Average Crossovers** (SMA/EMA fast vs. slow or price vs. SMA/EMA), and extensible validated custom conditions.

#### `M5.3` — Portfolio and Market Alerts
- Implement evaluators for:
  - **Watchlist Alerts** (aggregate threshold moves across a user's watchlist).
  - **Portfolio Movement & Risk Threshold Alerts** (portfolio drawdown threshold, single-stock concentration breach, daily P&L move — strictly per isolated `IN`/`US` account).
  - **Earnings Reminders & Corporate Event Alerts** (upcoming results, ex-dividend dates for watched/held stocks).
  - **Important Market News & Macro Event Alerts** (high-importance `RBI MPC`/`FOMC`/`CPI` or official exchange filings on watched symbols).
  - **Owner-Only Operational Alert:** Daily Upstox `03:30 IST` OAuth token expiry reminder for the personal-mode owner.

#### `M5.4` — Notification Delivery & Management (`/alerts`)
- **Backend API (`/api/v1/alerts/*`, `/api/v1/notifications/*`, `/api/v1/push/*`):** Full CRUD, pause/resume, trigger history, unread count, mark-read/read-all, **quiet hours & hourly frequency cap enforcement**, delivery status tracking (`DELIVERED`, `QUEUED`, `SUPPRESSED_QUIET_HOURS`, `FAILED`), and backend-only **VAPID Web Push dispatcher** (`NotificationDispatcher`).
- **Frontend:** Dedicated `/alerts` lazy route (filter chips, rule manager, delivery history, quiet hours & frequency preferences), activated **Top-Bar Alerts Bell** with unread badge & dropdown inbox, and contextual **`🔔 Set Alert`** buttons in `StockHeroHeader`, `/markets` watchlists, and `/portfolio`.

#### `M5.5` — Installable PWA & Daily-Use Mobile Experience
- **Web App Manifest & Icon Suite:** `frontend/public/manifest.webmanifest` (`name`, `short_name: "TRADEWISE"`, `display: "standalone"`, Navy/Teal `theme_color`/`background_color`, home-screen shortcuts for `Markets`, `Portfolio`, `News`, `AI Research`) + multi-resolution Navy/Teal icons (`icon-192.png`, `icon-512.png`, `icon-maskable-512.png`, `apple-touch-icon-180.png`, SVG favicons).
- **Service Worker (`vite-plugin-pwa` / Workbox) with Financial Safety Policy:**
  - App shell precaching with non-intrusive update banner.
  - **Strict `NetworkOnly` Rule** for `/api/v1/auth/*`, `/api/v1/paper-trading/*`, `/api/v1/portfolio/*`, `/api/v1/markets/quotes*`, `/api/v1/ws/*`, and `/api/v1/providers/*` (never serving stale offline quotes as live or caching private financial endpoints on shared devices).
  - Explicit `"Offline — Live market data unavailable"` banner when offline + safe read-only offline caching (`StaleWhileRevalidate`) for **Trading Academy lessons & Glossary**.
- **Daily-Use Mobile UX Polish:**
  - Refined 5-tab mobile bottom navigation (`Home`, `Markets`, `Research`, `Portfolio`, `More`), swipeable mobile holdings cards, touch-optimized mobile chart interactions (pinch/pan/crosshair + scrollable timeframe pills), sticky mobile stock mini-header, fixed bottom dual-CTA bar (`Size Risk` | `Paper Trade`), explicit opt-in notification permission prompt (never triggered on first page load), install prompt helper (`beforeinstallprompt` + iOS instructions), and documented HTTPS/TLS deployment requirements for Service Worker & Web Push activation.

---

### PHASE 6 — AI RESEARCH STUDIO AND INTELLIGENT TRADING COMPANION
**Status:** **Not Started (`0 / 6` milestones)** *(Core citation & context contracts pre-staged in `backend/app/integrations/contracts.py`)*  
**Dependencies:** Phases 1–5 (Market Data, Fundamentals & Statements, Portfolio Analytics, News & Events, Watchlists & Alerts, Academy, Risk Calculator, Journal, Backtesting).

#### Core AI Grounding & Regulatory Contract (Mandatory Across `M6.1`–`M6.6`)
- **Zero Fabrication:** AI never invents prices, financial metrics, ratios, news, filings, or live connectivity. Every quantitative value originates from backend `Decimal` computations inside `AIResearchContextPacket`.
- **Facts vs. Calculations vs. Estimates:** Every AI response explicitly separates **(a) Verified Source Facts** (with provider, timestamp, and `LIVE`/`DELAYED`/`SAMPLE`/`OFFICIAL_FILING` citation), **(b) Deterministic Platform Calculations** (ratios, R:R, position size, backtest metrics), and **(c) Analytical Scenarios / Estimates** (with explicit uncertainty & invalidation criteria).
- **Non-Advisory Guarantee (SEBI/SEC Safe):** Never presents predictions as guaranteed outcomes or personalized `"Buy/Sell now"` investment advice.
- **Security & Isolation:** Backend-only LLM keys, strict prompt-injection delimitation around untrusted news/user text, per-user daily token/request quotas, and strict isolation preventing non-owner AI calls from touching `personal_single_user` broker feeds.

#### `M6.1` — AI Infrastructure
- Backend provider-independent `LLMProvider` Protocol (`backend/app/providers/ai/`) supporting configurable backend LLM providers via env vars **plus** a deterministic offline `StructuredRuleBasedMockProvider` so all automated tests run deterministically with zero external paid calls.
- `AIResearchContextBuilder` aggregating verified market data, indicators, fundamentals, statements, news/events, and (strictly scoped to `current_user.id`) portfolio/journal/backtest/academy state into a provenance-tagged context packet.
- Additive Alembic migration: `ai_research_sessions`, `ai_research_messages`, `ai_saved_briefs`, and `ai_usage_quotas` (all strictly `(id, user_id)` isolated).
- Strict Pydantic structured-output validation, retry/timeout/error handling, prompt-injection safeguards, and usage quota enforcement.

#### `M6.2` — AI Stock Research
- Deep stock-specific research endpoint (`POST /api/v1/ai/stocks/{symbol}/analyze`) & `/stocks/:symbol` **`AI Research`** tab:
  - Synthesizes company profile, fundamentals, multi-period financial statements, technical chart indicators, valuation multiples, growth/profitability trends, and **Company Quality Radar** (6 factual dimensions derived strictly from verified metrics).
  - **AI Peer Comparison (`POST /api/v1/ai/stocks/compare`):** Side-by-side structured comparison of 2–3 stocks within the same market & currency (`IN` INR or `US` USD) highlighting comparative strengths, valuation gaps, and risks.

#### `M6.3` — AI Market Intelligence
- **Market Trend & Regime Analysis (`POST /api/v1/ai/markets/brief`):** Summarizes Indian (`NIFTY 50`/`SENSEX`) and US (`S&P 500`/`NASDAQ`/`DOW`) market trends, breadth, sector leadership, and **market regime observations** (e.g., trending vs. range-bound, expanding vs. contracting realized volatility).
- **Price & Volume Anomaly Detection:** Deterministic statistical detector (z-score volume spikes, abnormal range/gap moves, volatility breakouts) explained in plain language alongside attributed news/filings.
- **Grounded Opportunity Identification:** Connects Phase 2's Stock Screener + anomaly detector to explain stocks matching transparent, user-selected quantitative filters—explicitly stating matching criteria, risks, and missing data.

#### `M6.4` — Trading Scenario Assistant
- Structured **Bullish, Bearish, and Neutral Scenarios** for an instrument—each citing exact supporting technical/fundamental facts.
- **Illustrative Entry Areas, Exit Scenarios & Stop-Loss / Invalidation Reasoning:** Frames technical reference zones (support/resistance/moving averages/ATR) with explicit invalidation triggers (*"This scenario is invalidated if..."*).
- **Risk/Reward, Position Sizing & Backtest Integration:** Calls Phase 1's deterministic `Decimal` **Risk Management Calculator** for exact R:R & whole-share sizing and references relevant **Historical Backtest** results (`SMA`, `EMA`, `RSI`, `Bollinger`) for strategy comparison—with one-click prefill to `/risk-calculator` or simulated `/paper-trading` (never auto-placing orders).

#### `M6.5` — Personal Trading Companion
- Interactive grounded Q&A explaining market movements, technical indicators, and financial concepts.
- **Trading Academy Guide:** Recommends relevant Phase 1 **Trading Academy** lessons & glossary terms tailored to the user's current level, quiz progress, and questions.
- **Journal & Paper-Trading Coach (Strictly User-Isolated):** Reviews the authenticated user's own **Trading Journal** entries and **Paper Trading** performance to identify recurring strategy mistakes (e.g., oversized risk, exiting early, trading against plan, fee/slippage drag) and surface personalized educational checklists.

#### `M6.6` — Complete AI Integration (`/research` Studio & Global Copilot)
- Dedicated `/research` lazy route uniting Single-Stock Research, Market Intelligence, Peer Comparison, Scenario Assistant, Strategy Review, Grounded Q&A, and Saved Briefs Library.
- Activate the global **Ask AI Copilot Drawer** in the top utility bar (context-aware across `/stocks/:symbol`, `/markets`, `/portfolio`, `/news`, `/alerts`, `/journal`, and `/backtest`).
- **One-Click Export to Trading Journal:** Save any verified AI brief or scenario checklist directly as a journal entry.
- Full verification: provenance citation coverage, explicit Facts/Calculations/Estimates visual separation, honest unavailable-data handling, prompt-injection & tenant-isolation security tests, quota enforcement tests, and desktop/mobile QA.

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
| `phase_2_m1_5_planning_report.md` | **Owner-Only Daily Upstox Token Expiry Alert & Workbox `NetworkOnly` Live-Quote/Auth Safety Rule** | **Phase 5 (`M5.3`, `M5.5`)** | Preserved as mandatory security/operational safeguards inside Phase 5. |
| `phase_2_ui_ux_blueprint.md` §3.3 & §6.2 | **Company Quality Radar, Global Copilot Drawer, Export Brief to Journal, Mobile Stock Dual-CTA Bar** | **Phase 5 (`M5.5`) & Phase 6 (`M6.2`, `M6.6`)** | Recovered and mapped without duplication. |
| `architecture_plan.md` & `milestone_7_report.md` §8 | **GitHub Actions CI/CD, Dockerfiles, Multi-Year Backtest Depth & Optional Portfolio/Bracket Backtests** | **Section 4 (Production Gate) & Phase 2–6 Synergy** | Preserved in Production Launch Track; backtesting automatically gains multi-year depth from Phase 2 synced history. |
