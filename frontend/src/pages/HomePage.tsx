import { useEffect, useState, type ReactNode } from "react";
import {
  Activity,
  AlertCircle,
  ArrowDown,
  ArrowRight,
  ArrowUp,
  BookOpen,
  Calculator,
  CandlestickChart,
  CheckCircle2,
  Clock,
  Eye,
  EyeOff,
  FlaskConical,
  Globe2,
  Layers,
  NotebookPen,
  RotateCcw,
  Search,
  SlidersHorizontal,
  Wallet,
} from "lucide-react";
import { Link } from "react-router-dom";
import { MARKETS, type MarketCode } from "@/config/markets";
import { buildStockWorkstationPath, ROUTES } from "@/config/routes";
import { useAuth } from "@/context/AuthContext";
import { useWorkspace } from "@/context/WorkspaceContext";
import { fetchBackendHealth, fetchMarketOverview } from "@/lib/api-client";
import { cn } from "@/lib/cn";
import { formatCurrency, formatSignedChange } from "@/lib/formatters";
import type { HealthResponse } from "@/types/api";
import type { MarketOverviewResponse } from "@/types/market";
import { DataSourceBadge } from "@/components/charts/DataSourceBadge";
import {
  DASHBOARD_WIDGET_REGISTRY,
  DEFAULT_DASHBOARD_LAYOUT,
  loadDashboardLayout,
  saveDashboardLayout,
  type DashboardLayoutState,
  type DashboardWidgetId,
} from "@/components/dashboard/dashboardWidgets";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";

type HealthState =
  | { status: "loading" }
  | { status: "online"; data: HealthResponse }
  | { status: "offline"; message: string };

const PLATFORM_MODULES = [
  {
    title: "Market Dashboard & Charting",
    milestone: "India · US",
    description:
      "TradingView Lightweight Charts synchronized with Light/Dark themes, 6 technical indicators, user watchlists, and explicitly labelled historical sample datasets.",
    icon: CandlestickChart,
    to: ROUTES.MARKETS,
  },
  {
    title: "Multi-Currency Paper Trading",
    milestone: "INR · USD",
    description:
      "Separate INR and USD paper accounts, configurable virtual capital, simulated fees/slippage, immutable ledger reconciliation, and deterministic Market & Limit execution.",
    icon: Wallet,
    to: ROUTES.PAPER_TRADING,
  },
  {
    title: "Interactive Trading Academy",
    milestone: "3 Levels · 36 Lessons",
    description:
      "Beginner to Advanced curriculum with embedded interactive sample chart labs, quizzes, learning streaks, and a 24-term searchable glossary.",
    icon: BookOpen,
    to: ROUTES.EDUCATION,
  },
  {
    title: "Risk Management Calculator",
    milestone: "Decimal Sizing",
    description:
      "Long-only position sizing in INR or USD with brokerage/fee adjustments, formula breakdowns, worked examples, and Paper Trading order-ticket prefill.",
    icon: Calculator,
    to: ROUTES.RISK_CALCULATOR,
  },
  {
    title: "Personal Trading Journal",
    milestone: "Manual & Linked",
    description:
      "Track setups, psychology, tags, and mistakes; link verified simulated paper executions; and inspect honest currency-separated stats and performance curves.",
    icon: NotebookPen,
    to: ROUTES.JOURNAL,
  },
  {
    title: "Historical Strategy Backtesting",
    milestone: "Zero Look-Ahead",
    description:
      "Simulate SMA, EMA, RSI, and Bollinger Band strategies on historical sample candles with next-bar open execution, drawdown charts, saved runs, and side-by-side comparison.",
    icon: FlaskConical,
    to: ROUTES.BACKTEST,
  },
] as const;

export function HomePage() {
  const { user, isAuthenticated } = useAuth();
  const { activeMarket, setActiveMarket, openCommandPalette } = useWorkspace();

  const [health, setHealth] = useState<HealthState>({ status: "loading" });
  const [pulseMarket, setPulseMarket] = useState<MarketCode>(activeMarket);
  const [pulseOverview, setPulseOverview] = useState<MarketOverviewResponse | null>(null);
  const [pulseLoading, setPulseLoading] = useState(false);

  const [layout, setLayout] = useState<DashboardLayoutState>(() => loadDashboardLayout());
  const [customizing, setCustomizing] = useState(false);

  // Sync pulse market with active workspace market
  useEffect(() => {
    setPulseMarket(activeMarket);
  }, [activeMarket]);

  useEffect(() => {
    const controller = new AbortController();

    fetchBackendHealth(controller.signal)
      .then((data) => setHealth({ status: "online", data }))
      .catch((error: unknown) => {
        if (controller.signal.aborted) {
          return;
        }
        const message =
          error instanceof Error ? error.message : "Backend API is currently unreachable";
        setHealth({ status: "offline", message });
      });

    return () => controller.abort();
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    setPulseLoading(true);
    fetchMarketOverview(pulseMarket, controller.signal)
      .then((data) => {
        if (!controller.signal.aborted && data && Array.isArray(data.indices)) {
          setPulseOverview(data);
        }
      })
      .catch(() => {
        if (!controller.signal.aborted) {
          setPulseOverview(null);
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setPulseLoading(false);
        }
      });

    return () => controller.abort();
  }, [pulseMarket]);

  const updateLayout = (next: DashboardLayoutState) => {
    setLayout(next);
    saveDashboardLayout(next);
  };

  const handleToggleWidget = (id: DashboardWidgetId) => {
    const isHidden = layout.hidden.includes(id);
    const nextHidden = isHidden
      ? layout.hidden.filter((item) => item !== id)
      : [...layout.hidden, id];
    updateLayout({ ...layout, hidden: nextHidden });
  };

  const handleMoveWidget = (id: DashboardWidgetId, direction: -1 | 1) => {
    const idx = layout.order.indexOf(id);
    if (idx === -1) return;
    const targetIdx = idx + direction;
    if (targetIdx < 0 || targetIdx >= layout.order.length) return;
    const nextOrder = [...layout.order];
    [nextOrder[idx], nextOrder[targetIdx]] = [nextOrder[targetIdx], nextOrder[idx]];
    updateLayout({ ...layout, order: nextOrder });
  };

  const handleResetLayout = () => {
    updateLayout(DEFAULT_DASHBOARD_LAYOUT);
  };

  const renderSystemAndMarketsWidget = () => (
    <section key="system_markets" className="grid gap-5 lg:grid-cols-3">
      {/* Live API health card */}
      <Card className="flex flex-col justify-between">
        <div>
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2 text-sm font-semibold text-ink">
              <Activity className="h-4 w-4 text-brand" aria-hidden="true" />
              Backend API Status
            </div>
            {health.status === "online" && <Badge variant="bull">Online</Badge>}
            {health.status === "loading" && <Badge variant="neutral">Checking…</Badge>}
            {health.status === "offline" && <Badge variant="warning">Offline</Badge>}
          </div>

          <div className="mt-4 space-y-2 text-sm">
            {health.status === "online" && (
              <>
                <p className="flex items-center gap-2 text-bull">
                  <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
                  Connected to <span className="font-mono">{health.data.service}</span>
                </p>
                <dl className="grid grid-cols-2 gap-2 rounded-lg bg-surface-muted p-3 text-xs">
                  <div>
                    <dt className="text-ink-muted">Version</dt>
                    <dd className="font-mono font-medium text-ink">{health.data.version}</dd>
                  </div>
                  <div>
                    <dt className="text-ink-muted">Database</dt>
                    <dd className="font-mono font-medium text-ink">
                      {health.data.database_dialect}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-ink-muted">Environment</dt>
                    <dd className="font-mono font-medium text-ink">{health.data.environment}</dd>
                  </div>
                  <div>
                    <dt className="text-ink-muted">Markets</dt>
                    <dd className="font-mono font-medium text-ink">
                      {health.data.markets_supported.join(", ")}
                    </dd>
                  </div>
                </dl>
              </>
            )}

            {health.status === "loading" && (
              <p className="text-ink-muted">
                Querying <span className="font-mono">/api/v1/health</span>…
              </p>
            )}

            {health.status === "offline" && (
              <div className="space-y-2">
                <p className="flex items-center gap-2 text-warning">
                  <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
                  Backend server not detected
                </p>
                <p className="text-xs text-ink-muted">
                  Start FastAPI on port <span className="font-mono">8000</span> to verify live API
                  connectivity ({health.message}).
                </p>
              </div>
            )}
          </div>
        </div>

        <p className="mt-4 border-t border-line pt-3 font-mono text-[11px] text-ink-muted">
          Endpoint: GET /api/v1/health
        </p>
      </Card>

      {/* Indian & US market metadata cards (strictly no fake live prices) */}
      {[MARKETS.IN, MARKETS.US].map((market) => (
        <Card key={market.code} className="flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2 text-sm font-semibold text-ink">
                <Globe2 className="h-4 w-4 text-brand" aria-hidden="true" />
                {market.name} Market
              </div>
              <Badge variant="brand">
                {market.currency} ({market.currencySymbol})
              </Badge>
            </div>

            <dl className="mt-4 space-y-2.5 text-sm">
              <div className="flex items-center justify-between">
                <dt className="text-ink-muted">Exchanges</dt>
                <dd className="font-mono font-medium text-ink">{market.exchanges.join(" · ")}</dd>
              </div>
              <div className="flex items-center justify-between">
                <dt className="text-ink-muted">Timezone</dt>
                <dd className="font-mono text-xs text-ink">{market.timezone}</dd>
              </div>
              <div className="flex items-center justify-between">
                <dt className="flex items-center gap-1 text-ink-muted">
                  <Clock className="h-3.5 w-3.5" aria-hidden="true" />
                  Session
                </dt>
                <dd className="text-xs font-medium text-ink">{market.regularHours}</dd>
              </div>
            </dl>
          </div>

          <div className="mt-4 flex items-center justify-between gap-2 border-t border-line pt-3 text-xs">
            <span className="text-ink-muted">Isolated {market.currency} workspace</span>
            <Link
              to={`${ROUTES.MARKETS}?market=${market.code}`}
              onClick={() => setActiveMarket(market.code)}
              className="inline-flex items-center gap-1 font-semibold text-brand hover:underline"
            >
              Open {market.code}
              <ArrowRight className="h-3 w-3" aria-hidden="true" />
            </Link>
          </div>
        </Card>
      ))}
    </section>
  );

  const renderMarketPulseWidget = () => {
    const featuredEquities =
      pulseOverview?.exchange_sections?.flatMap((sec) => sec.instruments).slice(0, 4) ?? [];

    return (
      <section key="market_pulse" className="space-y-3">
        <Card className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <CandlestickChart className="h-4 w-4 text-brand" aria-hidden="true" />
                <h2 className="text-base font-semibold text-ink">Market Pulse Snapshot</h2>
                {pulseOverview?.provenance && (
                  <DataSourceBadge provenance={pulseOverview.provenance} compact />
                )}
              </div>
              <p className="text-xs text-ink-muted">
                Quick benchmark &amp; equity jump-links strictly separated by market and currency.
              </p>
            </div>

            <div className="inline-flex rounded-xl border border-line bg-surface-muted p-1">
              {(["IN", "US"] as const).map((code) => (
                <button
                  key={code}
                  type="button"
                  onClick={() => {
                    setPulseMarket(code);
                    setActiveMarket(code);
                  }}
                  className={cn(
                    "rounded-lg px-3 py-1 text-xs font-semibold transition-colors",
                    pulseMarket === code
                      ? "bg-brand text-brand-foreground shadow-sm"
                      : "text-ink-muted hover:text-ink",
                  )}
                >
                  {code === "IN" ? "India · INR ₹" : "US · USD $"}
                </button>
              ))}
            </div>
          </div>

          {pulseLoading ? (
            <p className="text-xs text-ink-muted">Loading {pulseMarket} market snapshot…</p>
          ) : !pulseOverview ? (
            <p className="rounded-lg border border-line bg-surface-muted/50 p-3 text-xs text-ink-muted">
              Market snapshot is unavailable while the backend API is offline. No fabricated prices
              are displayed.
            </p>
          ) : (
            <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
              {pulseOverview.indices.map((idx) => {
                const isPos = idx.change_percent !== null && Number(idx.change_percent) >= 0;
                return (
                  <Link
                    key={idx.id}
                    to={buildStockWorkstationPath(idx.symbol, {
                      exchange: idx.exchange,
                      market: idx.market,
                    })}
                    className="rounded-xl border border-line bg-surface-muted/40 p-3.5 transition-colors hover:border-brand/40"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono text-xs font-bold text-ink">{idx.symbol}</span>
                      <Badge variant="neutral">{idx.exchange}</Badge>
                    </div>
                    <p className="mt-1 truncate text-xs text-ink-muted">{idx.name}</p>
                    <div className="mt-2 flex items-baseline justify-between gap-2">
                      <span className="font-mono text-sm font-bold tabular-nums text-ink">
                        {formatCurrency(idx.latest_close, idx.currency)}
                      </span>
                      <span
                        className={cn(
                          "font-mono text-xs font-semibold tabular-nums",
                          isPos ? "text-bull" : "text-bear",
                        )}
                      >
                        {formatSignedChange(idx.change_percent, "%").text}
                      </span>
                    </div>
                  </Link>
                );
              })}

              {featuredEquities.slice(0, Math.max(0, 4 - pulseOverview.indices.length)).map((eq) => {
                const isPos = eq.change_percent !== null && Number(eq.change_percent) >= 0;
                return (
                  <Link
                    key={eq.id}
                    to={buildStockWorkstationPath(eq.symbol, {
                      exchange: eq.exchange,
                      market: eq.market,
                    })}
                    className="rounded-xl border border-line bg-surface-muted/40 p-3.5 transition-colors hover:border-brand/40"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono text-xs font-bold text-ink">{eq.symbol}</span>
                      <Badge variant="neutral">{eq.exchange}</Badge>
                    </div>
                    <p className="mt-1 truncate text-xs text-ink-muted">{eq.name}</p>
                    <div className="mt-2 flex items-baseline justify-between gap-2">
                      <span className="font-mono text-sm font-bold tabular-nums text-ink">
                        {formatCurrency(eq.latest_close, eq.currency)}
                      </span>
                      <span
                        className={cn(
                          "font-mono text-xs font-semibold tabular-nums",
                          isPos ? "text-bull" : "text-bear",
                        )}
                      >
                        {formatSignedChange(eq.change_percent, "%").text}
                      </span>
                    </div>
                  </Link>
                );
              })}
            </div>
          )}
        </Card>
      </section>
    );
  };

  const renderPlatformModulesWidget = () => (
    <section key="platform_modules" className="space-y-4">
      <div className="flex items-center gap-2">
        <Layers className="h-5 w-5 text-brand" aria-hidden="true" />
        <h2 className="text-lg font-semibold text-ink">Active Platform Workspaces</h2>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {PLATFORM_MODULES.map(({ title, milestone, description, icon: Icon, to }) => (
          <Card key={title} className="flex flex-col justify-between gap-3">
            <div className="space-y-2">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2 font-semibold text-ink">
                  <Icon className="h-4 w-4 text-brand" aria-hidden="true" />
                  {title}
                </div>
                <Badge variant="neutral">{milestone}</Badge>
              </div>
              <p className="text-sm leading-relaxed text-ink-muted">{description}</p>
            </div>
            <div>
              <Link to={to} className="text-xs font-semibold text-brand hover:underline">
                Open workspace →
              </Link>
            </div>
          </Card>
        ))}
      </div>
    </section>
  );

  const widgetRenderers: Record<DashboardWidgetId, () => ReactNode> = {
    system_markets: renderSystemAndMarketsWidget,
    market_pulse: renderMarketPulseWidget,
    platform_modules: renderPlatformModulesWidget,
  };

  const visibleWidgets = layout.order.filter((id) => !layout.hidden.includes(id));

  return (
    <div className="space-y-6">
      {/* Phase 2 Dashboard Shell Header */}
      <section className="rounded-2xl border border-line bg-surface p-6 shadow-sm sm:p-7">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant="brand">TRADEWISE Workspace</Badge>
            <Badge variant="warning">Historical Sample Default · Paper Simulation Only</Badge>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={openCommandPalette}
              className="inline-flex items-center gap-1.5 rounded-lg border border-line bg-surface-muted px-3 py-1.5 text-xs font-semibold text-ink hover:bg-line/40"
            >
              <Search className="h-3.5 w-3.5 text-brand" aria-hidden="true" />
              Command Search
              <kbd className="rounded border border-line bg-surface px-1 font-mono text-[10px]">
                ⌘K
              </kbd>
            </button>
            <button
              type="button"
              onClick={() => setCustomizing((prev) => !prev)}
              aria-expanded={customizing}
              className={cn(
                "inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-semibold transition-colors",
                customizing
                  ? "border-brand bg-brand/12 text-brand"
                  : "border-line bg-surface-muted text-ink hover:bg-line/40",
              )}
            >
              <SlidersHorizontal className="h-3.5 w-3.5" aria-hidden="true" />
              Customize Layout
            </button>
          </div>
        </div>

        <div className="mt-4 max-w-3xl space-y-2.5">
          <h1 className="text-2xl font-bold tracking-tight text-ink sm:text-3xl">
            {isAuthenticated && user
              ? `Welcome back, ${user.full_name} — Learn & Practice Equity Markets`
              : "Learn & Practice Equity Markets Across India and the US"}
          </h1>
          <p className="text-sm leading-relaxed text-ink-muted sm:text-base">
            TRADEWISE is a modular trading education, market analysis, and paper trading platform
            built with strict separation between Indian (
            <span className="font-mono font-medium text-ink">INR</span>) and US (
            <span className="font-mono font-medium text-ink">USD</span>) accounts, exact decimal
            accounting, and transparent market-data provenance.
          </p>
        </div>

        <div className="mt-5 flex flex-wrap gap-2.5">
          <Link
            to={ROUTES.MARKETS}
            className="inline-flex items-center gap-2 rounded-lg bg-brand px-4 py-2 text-sm font-semibold text-brand-foreground transition-opacity hover:opacity-90"
          >
            <CandlestickChart className="h-4 w-4" aria-hidden="true" />
            Explore Markets Dashboard
          </Link>
          <Link
            to={ROUTES.EDUCATION}
            className="inline-flex items-center gap-2 rounded-lg border border-line bg-surface-muted px-4 py-2 text-sm font-semibold text-ink transition-colors hover:bg-line/40"
          >
            <BookOpen className="h-4 w-4" aria-hidden="true" />
            Trading Academy
          </Link>
          <Link
            to={ROUTES.BACKTEST}
            className="inline-flex items-center gap-2 rounded-lg border border-line bg-surface-muted px-4 py-2 text-sm font-semibold text-ink transition-colors hover:bg-line/40"
          >
            <FlaskConical className="h-4 w-4" aria-hidden="true" />
            Strategy Backtesting
          </Link>
        </div>
      </section>

      {/* Modular Widget Layout Customizer (ready for future M2–M6 widgets) */}
      {customizing && (
        <Card className="space-y-4 border-brand/35" data-testid="dashboard-customizer">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-bold text-ink">Customize Dashboard Widgets</h2>
              <p className="text-xs text-ink-muted">
                Toggle visibility and reorder modular dashboard sections. Preferences persist in
                this browser.
              </p>
            </div>
            <button
              type="button"
              onClick={handleResetLayout}
              className="inline-flex items-center gap-1.5 rounded-lg border border-line bg-surface-muted px-3 py-1.5 text-xs font-semibold text-ink hover:bg-line/40"
            >
              <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
              Reset Default
            </button>
          </div>

          <div className="space-y-2">
            {layout.order.map((widgetId, idx) => {
              const def = DASHBOARD_WIDGET_REGISTRY.find((w) => w.id === widgetId);
              if (!def) return null;
              const isHidden = layout.hidden.includes(widgetId);
              return (
                <div
                  key={widgetId}
                  className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-line bg-surface-muted/40 px-3.5 py-2.5"
                >
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="text-xs font-semibold text-ink">{def.title}</span>
                      <Badge variant="neutral">{def.pillar}</Badge>
                    </div>
                    <p className="text-[11px] text-ink-muted">{def.description}</p>
                  </div>

                  <div className="flex items-center gap-1.5">
                    <button
                      type="button"
                      disabled={idx === 0}
                      onClick={() => handleMoveWidget(widgetId, -1)}
                      aria-label={`Move ${def.title} up`}
                      className="inline-flex h-7 w-7 items-center justify-center rounded-md border border-line bg-surface text-ink-muted hover:text-ink disabled:opacity-40"
                    >
                      <ArrowUp className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                    <button
                      type="button"
                      disabled={idx === layout.order.length - 1}
                      onClick={() => handleMoveWidget(widgetId, 1)}
                      aria-label={`Move ${def.title} down`}
                      className="inline-flex h-7 w-7 items-center justify-center rounded-md border border-line bg-surface text-ink-muted hover:text-ink disabled:opacity-40"
                    >
                      <ArrowDown className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                    <button
                      type="button"
                      onClick={() => handleToggleWidget(widgetId)}
                      aria-label={isHidden ? `Show ${def.title}` : `Hide ${def.title}`}
                      className="inline-flex items-center gap-1 rounded-md border border-line bg-surface px-2.5 py-1 text-xs font-semibold text-ink hover:bg-surface-muted"
                    >
                      {isHidden ? (
                        <>
                          <Eye className="h-3.5 w-3.5 text-brand" aria-hidden="true" />
                          Show
                        </>
                      ) : (
                        <>
                          <EyeOff className="h-3.5 w-3.5 text-ink-muted" aria-hidden="true" />
                          Hide
                        </>
                      )}
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        </Card>
      )}

      {/* Render Ordered Modular Dashboard Widgets */}
      {visibleWidgets.length === 0 ? (
        <Card className="py-8 text-center text-sm text-ink-muted">
          All dashboard widgets are hidden. Click{" "}
          <button
            type="button"
            onClick={handleResetLayout}
            className="font-semibold text-brand hover:underline"
          >
            Reset Default
          </button>{" "}
          to restore them.
        </Card>
      ) : (
        visibleWidgets.map((widgetId) => widgetRenderers[widgetId]())
      )}
    </div>
  );
}
