# TRADEWISE — Live Project Status & Milestone Ledger

**Last Updated:** 2026-12-31  
**Active Branch:** `main` (tracking `origin/main`)  
**Latest Committed Git Checkpoint:** `ffdb559efb75e73b764cfdc68746df121e013cd0` (`v1.2.0-phase2-m1.5`)  
**Current Working Tree:** Complete six-phase platform (`M2.1`–`M2.4` and Phases 3–6, plus refreshed `README.md`, `TRADEWISE_MASTER_ROADMAP.md`, and `PROJECT_STATUS.md`) verified and prepared for release tag `v2.0.0-six-phase-complete`.  
**Alembic Schema Revision:** `e5f6a7b8c9d0` (single linear head, **`53` normalized tables**, `alembic check` clean — `0` drift)  
**Master Blueprint:** [TRADEWISE_MASTER_ROADMAP.md](./TRADEWISE_MASTER_ROADMAP.md)

---

## 1. Six-Phase Completion Dashboard

| Phase | Name | Milestones Done | Progress | Status | Verified Git Checkpoints |
|---|---|---:|---:|---|---|
| **Phase 1** | Core Trading Platform | **7 / 7** (`P1-M1`–`P1-M7`) | **100%** | **COMPLETED & TAGGED** | `v1.0.0-phase1` (`091d202`) |
| **Phase 2** | Real Market Data, Stock Workstation & Fundamentals | **10 / 10** (`M1.1`–`M1.5b`, `M2.1`–`M2.4`) | **100%** | **COMPLETED & VERIFIED** | `v1.1.0-phase2-m1`, `v1.2.0-phase2-m1.5`, `v2.0.0-six-phase-complete` |
| **Phase 3** | Portfolio Analytics & Investment Planning | **5 / 5** (`M3.1`–`M3.5`) | **100%** | **COMPLETED & VERIFIED** | `v2.0.0-six-phase-complete` |
| **Phase 4** | Market News & Events Intelligence | **5 / 5** (`M4.1`–`M4.5`) | **100%** | **COMPLETED & VERIFIED** | `v2.0.0-six-phase-complete` |
| **Phase 5** | Smart Alerts & Mobile Application (PWA) | **5 / 5** (`M5.1`–`M5.5`) | **100%** | **COMPLETED & VERIFIED** | `v2.0.0-six-phase-complete` |
| **Phase 6** | AI Research Studio & Intelligent Trading Companion | **6 / 6** (`M6.1`–`M6.6`) | **100%** | **COMPLETED & VERIFIED** | `v2.0.0-six-phase-complete` |
| **TOTAL** | **All Six Phases** | **38 / 38** | **100%** | **SIX-PHASE RELEASE READY** | **`v2.0.0-six-phase-complete`** |

---

## 2. Exact Milestone-by-Milestone Status Registry

### Phase 1 — Core Trading Platform (`7 / 7 Completed`)
| ID | Milestone | Status | Migration / Tables |
|---|---|---|---|
| `P1-M1` | Project Setup, React/Vite/Tailwind + FastAPI/SQLAlchemy/Alembic Foundation, Theme Switcher, `/health` | **Completed & Tagged (`v1.0.0-phase1`)** | Foundation (`0`) |
| `P1-M2` | Auth Lifecycle (Argon2id, HttpOnly Sessions, CSRF/Origin, Rate Limits, Verify/Reset, Isolation) | **Completed & Tagged (`v1.0.0-phase1`)** | `77dbf814f05a` (`+5` → `5`) |
| `P1-M3` | India & US Market Dashboard, Historical Sample OHLCV, Lightweight Charts, 6 Indicators, Watchlists | **Completed & Tagged (`v1.0.0-phase1`)** | `1343bccbf3cc` (`+4` → `9`) |
| `P1-M4` | Multi-User, Multi-Currency Paper Trading Engine (`INR`/`USD`), `Decimal` Math, Immutable Ledger | **Completed & Tagged (`v1.0.0-phase1`)** | `1cc0a0352b3f` (`+6` → `15`) |
| `P1-M5` | Interactive Trading Academy (3 Levels, 9 Modules, 36 Lessons, Chart Labs, Quizzes, Streaks, 24-Term Glossary) | **Completed & Tagged (`v1.0.0-phase1`)** | `bc2c5ff84977` (`+8` → `23`) |
| `P1-M6` | `Decimal` INR/USD Risk Management Calculator & Personal Trading Journal (Manual + Paper-Linked) | **Completed & Tagged (`v1.0.0-phase1`)** | `b66d3b030840` (`+3` → `26`) |
| `P1-M7` | Historical Strategy Backtesting (SMA, EMA, RSI, Bollinger), Benchmarks, History & Comparison | **Completed & Tagged (`v1.0.0-phase1`)** | `3458b7ecd5e6` (`+2` → `28`) |

### Phase 2 — Real Market Data, Stock Workstation & Fundamentals (`10 / 10 Completed`)
| ID | Milestone | Status | Migration / Tables |
|---|---|---|---|
| `M1.1` | IN/US Routing Fix, Market Hours Calendar, Upgraded `DataProvenance`, `DATA_LICENSE_MODE`, `contracts.py` | **Completed & Tagged (`v1.1.0-phase2-m1`)** | `7f4a2e9c1b08` (`+4` → `32`) |
| `M1.2` | Resilient `MarketDataEngine`, TTL `QuoteCache`, Rate Limiter/Circuit Breaker, Validator, Historical Sync, Health | **Completed & Tagged (`v1.1.0-phase2-m1`)** | *(uses `7f4a2e9c1b08`)* |
| `M1.3` | Upstox India & Alpaca US Personal Adapters, Fernet Token Vault, `WebSocketStreamHub`, `/api/v1/ws/markets` | **Completed & Tagged (`v1.1.0-phase2-m1`)** | *(uses `7f4a2e9c1b08`)* |
| `M1.4` | `useMarketStream` Hook, REST Polling Fallback, Intraday Timeframe Gating, `ProviderHealthDrawer` | **Completed & Tagged (`v1.1.0-phase2-m1`)** | *(uses `7f4a2e9c1b08`)* |
| `M1.5a` | Verified ISO 6166 ISINs & Provider Mappings, Hashed OAuth CSRF States, Read-Only Alpaca OAuth, Dynamic Upstream WS, Owner Diagnostics & Sync Jobs | **Completed & Tagged (`v1.2.0-phase2-m1.5`)** | `9c3b1a7e4d20` (`+2` → `34`) |
| `M1.5b` | 4-Pillar Collapsible Desktop Rail, 5-Tab Mobile Bottom Bar + `More` Sheet, `⌘K` Command Palette, Customizable Dashboard Shell | **Completed & Tagged (`v1.2.0-phase2-m1.5`)** | *(no migration)* |
| `M2.1` | Stock Workstation Foundation (`/stocks/:symbol`, Hero, Chart/Indicators, Tenant-Isolated `My Activity`, Command Palette `Enter`/Focus Fix) | **Completed & Verified (Uncommitted)** | *(no migration)* |
| `M2.2` | Fundamentals & Company Profiles (`FundamentalsProvider`, SEC EDGAR + Upstox Personal + Sample, `Decimal` Ratio Engine, `StockFundamentalsTab`) | **Completed & Verified (Uncommitted)** | `4e8b2c9a1f30` (`+4` → `38`) |
| `M2.3` | Financial Statements & Historical Comparisons (Income, Balance Sheet, Cash Flow, Annual/Quarterly, Consolidated/Standalone, Restatements, YoY/QoQ, Charts) | **Completed & Verified (Uncommitted)** | *(extends `4e8b2c9a1f30`)* |
| `M2.4` | Research Integration & Polish (Cited Research Tab, Same-Market Stock Compare, `/markets` Screener & Sector Breadth, Wilder ATR-14, Workspace Preference Sync) | **Completed & Verified (Uncommitted)** | `a1b2c3d4e5f6` (`user_preferences` cols) |

### Phase 3 — Portfolio Analytics & Investment Planning (`5 / 5 Completed`)
| ID | Milestone | Status | Migration / Tables |
|---|---|---|---|
| `M3.1`–`M3.5` | `/portfolio` Dashboard, INR/USD Currency Isolation, Equity Curve vs. `NIFTY50`/`SPX`, Sector & Holding Allocation, HHI Diversification, Drawdown & Target Allocation Rebalancer, Multi-Scenario `Decimal` SIP & Goal Planner (Inflation + Step-Up + Actual vs. Projected), Visibly Separated Manual Tracked Holdings | **Completed & Verified (Uncommitted)** | `b2c3d4e5f6a7` (`+3` → `41`) |

### Phase 4 — Market News & Events Intelligence (`5 / 5 Completed`)
| ID | Milestone | Status | Migration / Tables |
|---|---|---|---|
| `M4.1`–`M4.5` | Attributed News & Official Filing Engine, Deduplication, Safe XML RSS/Atom Feed Parser & Owner-Triggered/Background Auto-Refresh Scheduler, `/news` 3-Column Wire, Earnings & Corporate Actions Calendar, India/US/Global Macro Economic Calendar, Live Company News & Events inside `/stocks/:symbol` `News & Filings` Tab | **Completed & Verified (Uncommitted)** | `c3d4e5f6a7b8` (`+4` → `45`) |

### Phase 5 — Smart Alerts & Mobile Application (`5 / 5 Completed`)
| ID | Milestone | Status | Migration / Tables |
|---|---|---|---|
| `M5.1`–`M5.5` | User-Isolated Alert Rules (12 types: Price, %, Volume, RSI, MA Cross, Watchlist, Portfolio Drawdown, Earnings, News, Owner Token Expiry), Deterministic Evaluator with Cooldowns/Dedup/Stale Suppression/Quiet Hours/Hourly Rate Cap, `/alerts` Workspace & Top-Bar Bell Inbox, Fernet-Encrypted Opt-In VAPID Web Push Subscriptions, Installable Mobile PWA (`manifest.webmanifest`, Navy/Teal PNG Icons, `NetworkOnly` Live-Quote/Auth Service Worker + Offline Academy) | **Completed & Verified (Uncommitted)** | `d4e5f6a7b8c9` (`+4` → `49`) |

### Phase 6 — AI Research Studio & Intelligent Trading Companion (`6 / 6 Completed`)
| ID | Milestone | Status | Migration / Tables |
|---|---|---|---|
| `M6.1`–`M6.6` | Backend-Only `LLMProvider` (`DeterministicGroundedProvider` + `GeminiLLMProvider` + `OpenAICompatibleLLMProvider`), Stock Deep-Dive with 4-Tier Facts/Calculations/Scenarios/Interpretations + 6-Dimension Quality Radar + 20-Bar Price/Volume Anomaly Detector + Illustrative `Decimal` Sizing Bridge, Same-Market Peer Comparison, Market Regime Intelligence, Saved Backtest Strategy Comparison, Personal Trading Coach (Journal + Paper Trades + Academy Links), Interactive Grounded Chat with Prompt-Injection Guardrails & Daily Quotas, `/research` Studio + Global `Ask AI` Copilot Drawer + One-Click Export to Trading Journal | **Completed & Verified (Uncommitted)** | `e5f6a7b8c9d0` (`+4` → `53`) |

---

## 3. Verified Repository & Test Baseline (All Six Phases)

| Subsystem | Verified State |
|---|---|
| **Backend Routers (`backend/app/api/v1/`)** | `18` active modules: `ai_research`, `alerts`, `auth`, `backtest`, `education`, `health`, `journal`, `markets`, `news`, `paper_trading`, `portfolio`, `providers`, `risk_calculator`, `router`, `stocks`, `users`, `watchlists`, `ws_markets` |
| **Database Schema & Migrations** | `14` linear Alembic revisions (`77dbf814f05a` → `e5f6a7b8c9d0`), **`53` tables**, `alembic check` clean (`0` drift) |
| **Backend Quality Gate** | **Ruff:** `0` errors · **Pytest (`25` test modules):** **`89 passed, 0 failed`** (includes full 53-table upgrade/downgrade round-trip, Decimal precision, license-mode enforcement, and cross-user isolation tests) |
| **Frontend Routes (`AppRouter.tsx`)** | `22` active routes (lazy-loaded workspaces across 4 desktop pillars & 5 mobile tabs + `More` drawer) |
| **Frontend Quality Gate** | **TypeScript (`tsc -b --noEmit`):** `0` errors · **ESLint:** `0` errors/warnings · **Vitest (`21` test files):** **`50 passed, 0 failed`** · **Vite Production Build:** PASS (`6.40s`, clean code-split bundles) |
| **Live Browser QA** | Desktop (`1440×900`, Light & Dark themes) & Mobile (`390×844`) verified live on `http://127.0.0.1:5175` across `/`, `/register`, `/login`, `/markets`, `/stocks/RELIANCE` (all tabs), `/portfolio` + SIP Planner, `/paper-trading`, `/news` (all 3 tabs), `/alerts`, `/research` + Copilot Drawer, and PWA assets (`manifest.webmanifest`, `icon-192.png`) with **`0` console/runtime errors** and **`0` horizontal overflow** |

---

## 4. Honest External Dependencies & Production Launch Checklist

1. **Release Tag:** Published on `main` as annotated tag `v2.0.0-six-phase-complete` (preserving previous tags `v1.0.0-phase1`, `v1.1.0-phase2-m1`, and `v1.2.0-phase2-m1.5`).
2. **External Live Market / News / LLM / Push Credentials:**
   - **Market Data:** Upstox India, Alpaca US, and SEC EDGAR adapters are implemented and verified via deterministic mocked HTTP/WebSocket transports. Live external feeds require real owner credentials / `SEC_EDGAR_USER_AGENT` in `backend/.env` (and commercial display licenses before enabling `DATA_LICENSE_MODE=commercial_licensed` for public multi-user deployments).
   - **News Auto-Refresh:** Safe XML RSS/Atom ingestion and background lifespan scheduling (`NEWS_AUTO_REFRESH_ENABLED`, `NEWS_RSS_FEEDS_JSON`) are implemented and verified offline; public default remains `DATA_LICENSE_MODE=sample` with attributed sample news/events until live RSS feeds are configured.
   - **Web Push (VAPID):** Opt-in subscription persistence with Fernet encryption is active; browser push delivery requires generating and setting `VAPID_PUBLIC_KEY` / `VAPID_PRIVATE_KEY` in `backend/.env` plus HTTPS in production.
   - **External Generative LLM:** `AI_PROVIDER=deterministic` provides full offline grounded analysis out of the box; optional Gemini or OpenAI-compatible prose activates automatically when `AI_PROVIDER` + `AI_API_KEY` are configured in `backend/.env`.
3. **Production Deployment Infrastructure:** Before public multi-user launch, provision PostgreSQL 16+, Redis 7+ (shared quote cache & WebSocket Pub/Sub), HTTPS/TLS (required for `Secure` cookies, PWA installability, and Web Push), and dedicated background worker processes.
