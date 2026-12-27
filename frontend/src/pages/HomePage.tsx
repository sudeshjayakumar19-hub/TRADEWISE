import { useEffect, useState } from "react";
import {
  Activity,
  BookOpen,
  Calculator,
  CandlestickChart,
  CheckCircle2,
  Clock,
  FlaskConical,
  Globe2,
  Layers,
  NotebookPen,
  Wallet,
  AlertCircle,
} from "lucide-react";
import { Link } from "react-router-dom";
import { MARKETS } from "@/config/markets";
import { ROUTES } from "@/config/routes";
import { fetchBackendHealth } from "@/lib/api-client";
import type { HealthResponse } from "@/types/api";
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
  const [health, setHealth] = useState<HealthState>({ status: "loading" });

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

  return (
    <div className="space-y-8">
      {/* Hero section */}
      <section className="rounded-2xl border border-line bg-surface p-6 shadow-sm sm:p-8">
        <div className="flex flex-wrap items-center gap-2">
          <Badge variant="brand">TRADEWISE Phase 1 Platform</Badge>
          <Badge variant="warning">Historical Sample Data &amp; Simulation Only</Badge>
        </div>

        <div className="mt-4 max-w-3xl space-y-3">
          <h1 className="text-3xl font-bold tracking-tight text-ink sm:text-4xl">
            Learn &amp; Practice Equity Markets Across India and the US
          </h1>
          <p className="text-base leading-relaxed text-ink-muted">
            TRADEWISE is a modular trading education, market analysis, and paper trading platform
            built with strict separation between Indian (<span className="font-mono font-medium text-ink">INR</span>)
            and US (<span className="font-mono font-medium text-ink">USD</span>) accounts, exact decimal
            accounting, and transparent sample historical datasets.
          </p>
        </div>

        <div className="mt-6 flex flex-wrap gap-3">
          <Link
            to={ROUTES.MARKETS}
            className="inline-flex items-center gap-2 rounded-lg bg-brand px-4 py-2.5 text-sm font-semibold text-brand-foreground transition-opacity hover:opacity-90"
          >
            <CandlestickChart className="h-4 w-4" aria-hidden="true" />
            Explore Markets Dashboard
          </Link>
          <Link
            to={ROUTES.EDUCATION}
            className="inline-flex items-center gap-2 rounded-lg border border-line bg-surface-muted px-4 py-2.5 text-sm font-semibold text-ink transition-colors hover:bg-line/40"
          >
            <BookOpen className="h-4 w-4" aria-hidden="true" />
            Trading Academy
          </Link>
          <Link
            to={ROUTES.BACKTEST}
            className="inline-flex items-center gap-2 rounded-lg border border-line bg-surface-muted px-4 py-2.5 text-sm font-semibold text-ink transition-colors hover:bg-line/40"
          >
            <FlaskConical className="h-4 w-4" aria-hidden="true" />
            Strategy Backtesting
          </Link>
        </div>
      </section>

      {/* Backend connectivity & market separation overview */}
      <section className="grid gap-5 lg:grid-cols-3">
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
                    Start FastAPI on port <span className="font-mono">8000</span> to verify live
                    API connectivity ({health.message}).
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

            <p className="mt-4 border-t border-line pt-3 text-xs text-ink-muted">
              Isolated {market.currency} paper account, risk sizing, journal analytics, and
              historical sample backtesting.
            </p>
          </Card>
        ))}
      </section>

      {/* Live Phase 1 platform modules */}
      <section className="space-y-4">
        <div className="flex items-center gap-2">
          <Layers className="h-5 w-5 text-brand" aria-hidden="true" />
          <h2 className="text-lg font-semibold text-ink">Phase 1 Platform Modules</h2>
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
                <Link
                  to={to}
                  className="text-xs font-semibold text-brand hover:underline"
                >
                  Open workspace →
                </Link>
              </div>
            </Card>
          ))}
        </div>
      </section>
    </div>
  );
}
