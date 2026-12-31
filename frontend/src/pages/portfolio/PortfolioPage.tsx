import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  Activity,
  Calculator,
  LineChart,
  PieChart,
  Plus,
  Scale,
  ShieldAlert,
  Target,
  Trash2,
  TrendingUp,
  Wallet,
} from "lucide-react";
import { Link, useSearchParams } from "react-router-dom";
import type { MarketCode } from "@/config/markets";
import { buildStockWorkstationPath, ROUTES } from "@/config/routes";
import { useAuth } from "@/context/AuthContext";
import { useWorkspace } from "@/context/WorkspaceContext";
import {
  calculateSipProjection,
  createInvestmentPlan,
  createTrackedHolding,
  deleteAllocationTarget,
  deleteInvestmentPlan,
  deleteTrackedHolding,
  fetchInvestmentPlans,
  fetchPortfolioAnalytics,
  fetchTrackedHoldings,
  upsertAllocationTarget,
} from "@/lib/api-client";
import { cn } from "@/lib/cn";
import { formatCompactMonetary, formatCurrency } from "@/lib/formatters";
import type {
  InvestmentPlan,
  PortfolioAnalytics,
  SipProjection,
  TrackedHolding,
} from "@/types/portfolio";
import { Alert } from "@/components/ui/Alert";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";

type PortfolioTab = "overview" | "risk" | "planner" | "tracked";

const SLICE_COLORS = ["#14B8A6", "#38BDF8", "#22C55E", "#F59E0B", "#818CF8", "#F43F5E", "#94A3B8"];

export function PortfolioPage() {
  const { isAuthenticated } = useAuth();
  const { activeMarket, setActiveMarket } = useWorkspace();
  const [searchParams, setSearchParams] = useSearchParams();
  const tabParam = searchParams.get("tab") as PortfolioTab | null;

  const [market, setMarket] = useState<MarketCode>(activeMarket);
  const [activeTab, setActiveTab] = useState<PortfolioTab>(
    tabParam && ["overview", "risk", "planner", "tracked"].includes(tabParam)
      ? tabParam
      : "overview",
  );
  const [range, setRange] = useState<"1m" | "3m" | "6m" | "1y" | "all">("6m");

  const [analytics, setAnalytics] = useState<PortfolioAnalytics | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Target rebalancer form
  const [targetType, setTargetType] = useState<"SECTOR" | "CASH" | "HOLDING">("SECTOR");
  const [targetKey, setTargetKey] = useState("Technology");
  const [targetWeight, setTargetWeight] = useState("25");

  // Tracked personal holdings (visibly separated from Paper Trading)
  const [tracked, setTracked] = useState<TrackedHolding[]>([]);
  const [thSymbol, setThSymbol] = useState("");
  const [thExchange, setThExchange] = useState("NSE");
  const [thQty, setThQty] = useState("10");
  const [thPrice, setThPrice] = useState("1000");
  const [thSector, setThSector] = useState("");

  // SIP & Goal Planner state
  const [planName, setPlanName] = useState("Long-Term Wealth Goal");
  const [lumpSum, setLumpSum] = useState("100000");
  const [monthlySip, setMonthlySip] = useState("15000");
  const [stepUpPct, setStepUpPct] = useState("10");
  const [horizonYears, setHorizonYears] = useState("15");
  const [consPct, setConsPct] = useState("8");
  const [modPct, setModPct] = useState("12");
  const [optPct, setOptPct] = useState("15");
  const [inflationPct, setInflationPct] = useState("5");
  const [goalAmount, setGoalAmount] = useState("10000000");
  const [actualInvested, setActualInvested] = useState("0");
  const [actualCurrent, setActualCurrent] = useState("0");
  const [sipResult, setSipResult] = useState<SipProjection | null>(null);
  const [savedPlans, setSavedPlans] = useState<InvestmentPlan[]>([]);
  const [notice, setNotice] = useState<string | null>(null);

  const currency = market === "IN" ? "INR" : "USD";

  const handleMarketSwitch = (next: MarketCode) => {
    setMarket(next);
    setActiveMarket(next);
    setThExchange(next === "IN" ? "NSE" : "NASDAQ");
    if (next === "US") {
      setLumpSum("5000");
      setMonthlySip("500");
      setGoalAmount("250000");
    } else {
      setLumpSum("100000");
      setMonthlySip("15000");
      setGoalAmount("10000000");
    }
  };

  const loadPortfolioData = useCallback(async () => {
    if (!isAuthenticated) {
      setAnalytics(null);
      setTracked([]);
      setSavedPlans([]);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const [ana, trk, plans] = await Promise.all([
        fetchPortfolioAnalytics(market, range),
        fetchTrackedHoldings(market),
        fetchInvestmentPlans(market),
      ]);
      setAnalytics(ana);
      setTracked(trk);
      setSavedPlans(plans);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load portfolio analytics.");
    } finally {
      setLoading(false);
    }
  }, [isAuthenticated, market, range]);

  useEffect(() => {
    void loadPortfolioData();
  }, [loadPortfolioData]);

  // Run deterministic SIP projection automatically when planner inputs change
  const runSipCalc = useCallback(async () => {
    try {
      const res = await calculateSipProjection({
        market,
        initial_lump_sum: lumpSum || "0",
        monthly_sip_amount: monthlySip || "0",
        annual_step_up_pct: stepUpPct || "0",
        horizon_years: Math.max(1, Math.min(50, Number(horizonYears) || 10)),
        conservative_return_pct: consPct || "8",
        moderate_return_pct: modPct || "12",
        optimistic_return_pct: optPct || "15",
        inflation_rate_pct: inflationPct || "5",
        target_goal_amount: goalAmount.trim() ? goalAmount : null,
        actual_invested_so_far: actualInvested || "0",
        actual_current_value: actualCurrent || "0",
      });
      setSipResult(res);
    } catch {
      // Keep previous valid projection if intermediate typing is invalid
    }
  }, [
    market,
    lumpSum,
    monthlySip,
    stepUpPct,
    horizonYears,
    consPct,
    modPct,
    optPct,
    inflationPct,
    goalAmount,
    actualInvested,
    actualCurrent,
  ]);

  useEffect(() => {
    if (activeTab === "planner") {
      void runSipCalc();
    }
  }, [activeTab, runSipCalc]);

  const handleSaveTarget = async (e: FormEvent) => {
    e.preventDefault();
    if (!targetKey.trim()) return;
    setNotice(null);
    try {
      await upsertAllocationTarget({
        market,
        target_type: targetType,
        target_key: targetKey.trim(),
        target_weight_pct: targetWeight,
      });
      setNotice(`Saved target allocation for ${targetKey}.`);
      await loadPortfolioData();
    } catch (err) {
      setNotice(err instanceof Error ? err.message : "Could not save target allocation.");
    }
  };

  const handleDeleteTarget = async (id: string) => {
    try {
      await deleteAllocationTarget(id);
      await loadPortfolioData();
    } catch (err) {
      setNotice(err instanceof Error ? err.message : "Delete failed.");
    }
  };

  const handleAddTrackedHolding = async (e: FormEvent) => {
    e.preventDefault();
    if (!thSymbol.trim()) return;
    setNotice(null);
    try {
      await createTrackedHolding({
        symbol: thSymbol.trim().toUpperCase(),
        exchange: thExchange.trim().toUpperCase(),
        market,
        sector: thSector.trim() || undefined,
        quantity: thQty,
        avg_cost_price: thPrice,
      });
      setThSymbol("");
      setNotice("Added manual tracked holding (strictly separate from paper trading).");
      await loadPortfolioData();
    } catch (err) {
      setNotice(err instanceof Error ? err.message : "Could not add tracked holding.");
    }
  };

  const handleSavePlan = async (e: FormEvent) => {
    e.preventDefault();
    if (!isAuthenticated || !planName.trim()) return;
    setNotice(null);
    try {
      await createInvestmentPlan({
        name: planName.trim(),
        market,
        initial_lump_sum: lumpSum || "0",
        monthly_sip_amount: monthlySip || "0",
        annual_step_up_pct: stepUpPct || "0",
        horizon_years: Math.max(1, Math.min(50, Number(horizonYears) || 10)),
        expected_return_conservative_pct: consPct || "8",
        expected_return_moderate_pct: modPct || "12",
        expected_return_optimistic_pct: optPct || "15",
        inflation_rate_pct: inflationPct || "5",
        target_goal_amount: goalAmount.trim() ? goalAmount : null,
        actual_invested_so_far: actualInvested || "0",
        actual_current_value: actualCurrent || "0",
      });
      setNotice(`Saved SIP plan "${planName.trim()}".`);
      await loadPortfolioData();
    } catch (err) {
      setNotice(err instanceof Error ? err.message : "Could not save SIP plan.");
    }
  };

  const selectTab = (tab: PortfolioTab) => {
    setActiveTab(tab);
    setSearchParams(tab === "overview" ? {} : { tab });
  };

  return (
    <div className="space-y-6">
      {/* Header & Strict India/US Currency Switcher */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <Wallet className="h-5 w-5 text-brand" aria-hidden="true" />
            <h1 className="text-2xl font-bold tracking-tight text-ink">
              Portfolio Analytics &amp; Investment Planner
            </h1>
          </div>
          <p className="text-xs text-ink-muted">
            Strict single-currency portfolio performance, benchmark comparison, risk concentration,
            rebalancing drift, and SIP goal planning.
          </p>
        </div>

        <div className="inline-flex rounded-xl border border-line bg-surface p-1 text-xs font-semibold">
          <button
            type="button"
            onClick={() => handleMarketSwitch("IN")}
            className={cn(
              "rounded-lg px-3.5 py-1.5 transition-colors",
              market === "IN"
                ? "bg-brand text-brand-foreground"
                : "text-ink-muted hover:text-ink",
            )}
          >
            India Portfolio (INR ₹)
          </button>
          <button
            type="button"
            onClick={() => handleMarketSwitch("US")}
            className={cn(
              "rounded-lg px-3.5 py-1.5 transition-colors",
              market === "US"
                ? "bg-brand text-brand-foreground"
                : "text-ink-muted hover:text-ink",
            )}
          >
            US Portfolio (USD $)
          </button>
        </div>
      </div>

      {/* Explicit Simulated Virtual Portfolio Notice */}
      <Alert
        variant="warning"
        title={`SIMULATED VIRTUAL PORTFOLIO · ${market === "IN" ? "INR (₹)" : "USD ($)"} ONLY — NO SILENT CURRENCY CONVERSION`}
      >
        <p className="text-xs">
          {analytics?.disclaimer ??
            "All paper portfolio figures reflect simulated virtual capital reconciled from your immutable paper ledger. INR and USD accounts are strictly isolated."}
        </p>
      </Alert>

      {notice && (
        <Alert variant="info">
          <p className="text-xs">{notice}</p>
        </Alert>
      )}

      {/* Workspace Tabs */}
      <div className="overflow-x-auto border-b border-line">
        <div role="tablist" aria-label="Portfolio sections" className="flex min-w-max gap-1 pb-px">
          {(
            [
              { id: "overview", label: "Dashboard & Performance", icon: LineChart },
              { id: "risk", label: "Risk & Rebalancer", icon: ShieldAlert },
              { id: "planner", label: "SIP & Goal Planner", icon: Target },
              { id: "tracked", label: "Manual Tracked Holdings", icon: PieChart },
            ] as const
          ).map((t) => {
            const Icon = t.icon;
            return (
              <button
                key={t.id}
                type="button"
                role="tab"
                aria-selected={activeTab === t.id}
                onClick={() => selectTab(t.id)}
                className={cn(
                  "inline-flex items-center gap-1.5 border-b-2 px-3.5 py-2.5 text-xs font-semibold transition-colors",
                  activeTab === t.id
                    ? "border-brand text-brand"
                    : "border-transparent text-ink-muted hover:border-line hover:text-ink",
                )}
              >
                <Icon className="h-3.5 w-3.5" aria-hidden="true" />
                {t.label}
              </button>
            );
          })}
        </div>
      </div>

      {/* Guest Notice for Authenticated Portfolio Views (SIP Calculator works for everyone!) */}
      {!isAuthenticated && activeTab !== "planner" ? (
        <Card className="space-y-3 py-10 text-center">
          <h2 className="text-base font-semibold text-ink">
            Sign in to view your isolated {market} ({currency}) Portfolio Analytics
          </h2>
          <p className="mx-auto max-w-md text-xs text-ink-muted">
            Portfolio holdings, benchmark curves, concentration analytics, target allocations, and
            saved SIP plans are strictly scoped to your authenticated TRADEWISE account. You can
            still use the SIP &amp; Goal Planner tab immediately without signing in.
          </p>
          <div className="flex justify-center gap-3 pt-2">
            <Link
              to={ROUTES.LOGIN}
              className="rounded-lg bg-brand px-4 py-2 text-xs font-semibold text-brand-foreground"
            >
              Sign In
            </Link>
            <button
              type="button"
              onClick={() => selectTab("planner")}
              className="rounded-lg border border-line bg-surface-muted px-4 py-2 text-xs font-semibold text-ink"
            >
              Open SIP Calculator
            </button>
          </div>
        </Card>
      ) : null}

      {error && <Alert variant="error">{error}</Alert>}

      {/* TAB 1: DASHBOARD & PERFORMANCE ANALYTICS (M3.1 & M3.2) */}
      {isAuthenticated && activeTab === "overview" && (
        <div className="space-y-5">
          {loading && !analytics ? (
            <Card className="h-44 animate-pulse bg-surface-muted/40">
              <span className="sr-only">Loading portfolio analytics…</span>
            </Card>
          ) : !analytics || !analytics.has_paper_account ? (
            <Card className="space-y-3 py-8 text-center">
              <h2 className="text-base font-semibold text-ink">
                No {market} ({currency}) Paper Portfolio Account Yet
              </h2>
              <p className="mx-auto max-w-md text-xs text-ink-muted">
                Initialize your virtual {currency} paper trading account to unlock live portfolio
                equity curves, {analytics?.benchmark_symbol ?? "benchmark"} comparison, sector
                allocation, and risk metrics.
              </p>
              <Link
                to={ROUTES.PAPER_TRADING}
                className="inline-flex items-center gap-1.5 rounded-lg bg-brand px-4 py-2 text-xs font-semibold text-brand-foreground"
              >
                Open Paper Trading Setup
              </Link>
            </Card>
          ) : (
            <>
              {/* Hero KPI Row */}
              <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
                <Card className="space-y-1 p-4">
                  <span className="text-[11px] font-semibold uppercase text-ink-muted">
                    Total Virtual Value ({currency})
                  </span>
                  <p className="font-mono text-2xl font-bold tabular-nums text-ink">
                    {formatCurrency(analytics.total_portfolio_value, currency)}
                  </p>
                  <p className="text-[11px] text-ink-muted">
                    Initial: {formatCurrency(analytics.initial_capital, currency)}
                  </p>
                </Card>

                <Card className="space-y-1 p-4">
                  <span className="text-[11px] font-semibold uppercase text-ink-muted">
                    Total P&amp;L (Realised + Unrealised)
                  </span>
                  <p
                    className={cn(
                      "font-mono text-2xl font-bold tabular-nums",
                      Number(analytics.total_pnl) >= 0 ? "text-bull" : "text-bear",
                    )}
                  >
                    {formatCurrency(analytics.total_pnl, currency)}
                  </p>
                  <p className="font-mono text-[11px] text-ink-muted">
                    Return: {Number(analytics.total_return_pct) >= 0 ? "+" : ""}
                    {analytics.total_return_pct}% vs {analytics.benchmark_symbol}{" "}
                    {analytics.benchmark_return_pct !== null
                      ? `${Number(analytics.benchmark_return_pct) >= 0 ? "+" : ""}${analytics.benchmark_return_pct}%`
                      : "N/A"}
                  </p>
                </Card>

                <Card className="space-y-1 p-4">
                  <span className="text-[11px] font-semibold uppercase text-ink-muted">
                    Available Cash / Invested
                  </span>
                  <p className="font-mono text-lg font-bold tabular-nums text-ink">
                    {formatCurrency(analytics.available_cash, currency)}
                  </p>
                  <p className="font-mono text-[11px] text-ink-muted">
                    Invested: {formatCurrency(analytics.holdings_market_value, currency)} (
                    {analytics.risk_summary.invested_exposure_pct}%)
                  </p>
                </Card>

                <Card className="space-y-1 p-4">
                  <span className="text-[11px] font-semibold uppercase text-ink-muted">
                    Activity &amp; Friction
                  </span>
                  <p className="font-mono text-lg font-bold tabular-nums text-ink">
                    {analytics.holdings.length} Holdings · {analytics.open_orders_count} Open
                  </p>
                  <p className="text-[11px] text-ink-muted">
                    {analytics.total_executions_count} fills · {analytics.journal_entries_count}{" "}
                    journal notes · {analytics.watchlist_count} watchlists
                  </p>
                </Card>
              </div>

              {/* Equity Curve vs Benchmark + Sector Allocation */}
              <div className="grid gap-4 xl:grid-cols-12">
                <Card className="space-y-3 xl:col-span-8">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <TrendingUp className="h-4 w-4 text-brand" aria-hidden="true" />
                      <h2 className="text-sm font-semibold text-ink">
                        Portfolio Performance vs. {analytics.benchmark_symbol}
                      </h2>
                    </div>
                    <div className="inline-flex rounded-lg border border-line bg-surface-muted/40 p-0.5 text-[11px]">
                      {(["1m", "3m", "6m", "1y", "all"] as const).map((r) => (
                        <button
                          key={r}
                          type="button"
                          onClick={() => setRange(r)}
                          className={cn(
                            "rounded px-2 py-0.5 font-mono font-semibold uppercase",
                            range === r ? "bg-brand text-brand-foreground" : "text-ink-muted",
                          )}
                        >
                          {r}
                        </button>
                      ))}
                    </div>
                  </div>
                  <BenchmarkCurveChart
                    points={analytics.equity_curve}
                    benchmarkSymbol={analytics.benchmark_symbol}
                  />
                </Card>

                <Card className="space-y-3 xl:col-span-4">
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <PieChart className="h-4 w-4 text-brand" aria-hidden="true" />
                      <h2 className="text-sm font-semibold text-ink">Sector &amp; Cash Mix</h2>
                    </div>
                    <Badge variant="neutral">
                      {analytics.risk_summary.diversification_rating.replace("_", " ")}
                    </Badge>
                  </div>
                  <ul className="space-y-2.5 text-xs">
                    {analytics.sector_allocation.map((slice, idx) => (
                      <li key={slice.label} className="space-y-1">
                        <div className="flex items-center justify-between">
                          <span className="inline-flex items-center gap-1.5 font-medium text-ink">
                            <span
                              className="h-2.5 w-2.5 rounded-full"
                              style={{
                                backgroundColor: SLICE_COLORS[idx % SLICE_COLORS.length],
                              }}
                              aria-hidden="true"
                            />
                            {slice.label}
                          </span>
                          <span className="font-mono tabular-nums text-ink">
                            {slice.weight_pct}% ({formatCompactMonetary(slice.value, currency)})
                          </span>
                        </div>
                        <div className="h-1.5 w-full overflow-hidden rounded-full bg-surface-muted">
                          <div
                            className="h-full rounded-full"
                            style={{
                              width: `${Math.min(100, Number(slice.weight_pct))}%`,
                              backgroundColor: SLICE_COLORS[idx % SLICE_COLORS.length],
                            }}
                          />
                        </div>
                      </li>
                    ))}
                  </ul>
                </Card>
              </div>

              {/* Holdings Table with Deep Integrations (M3.5) */}
              <Card className="space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h2 className="text-sm font-semibold text-ink">
                    Current Holdings ({analytics.holdings.length})
                  </h2>
                  <div className="flex flex-wrap gap-2 text-xs">
                    <Link
                      to={ROUTES.PAPER_TRADING}
                      className="rounded-lg border border-brand/40 bg-brand/10 px-3 py-1 font-semibold text-brand"
                    >
                      Paper Order Ticket
                    </Link>
                    <Link
                      to={ROUTES.RISK_CALCULATOR}
                      className="rounded-lg border border-line bg-surface-muted px-3 py-1 font-semibold text-ink"
                    >
                      Risk Calculator
                    </Link>
                    <Link
                      to={ROUTES.JOURNAL}
                      className="rounded-lg border border-line bg-surface-muted px-3 py-1 font-semibold text-ink"
                    >
                      Trading Journal
                    </Link>
                  </div>
                </div>
                {analytics.holdings.length === 0 ? (
                  <p className="py-6 text-center text-xs text-ink-muted">
                    No open {market} equity positions. Place a simulated trade in Paper Trading to
                    track holdings here.
                  </p>
                ) : (
                  <div className="overflow-x-auto">
                    <table className="w-full border-collapse text-left text-xs">
                      <thead>
                        <tr className="border-b border-line text-[11px] text-ink-muted">
                          <th className="py-2 pr-3 font-semibold text-ink">Instrument</th>
                          <th className="px-2.5 py-2 text-right font-semibold">Qty</th>
                          <th className="px-2.5 py-2 text-right font-semibold">Avg Cost</th>
                          <th className="px-2.5 py-2 text-right font-semibold">Ref Price</th>
                          <th className="px-2.5 py-2 text-right font-semibold">Market Value</th>
                          <th className="px-2.5 py-2 text-right font-semibold">Unrealised P&amp;L</th>
                          <th className="px-2.5 py-2 text-right font-semibold">Weight</th>
                          <th className="pl-2.5 py-2 text-right font-semibold">Actions</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-line/60 font-mono tabular-nums">
                        {analytics.holdings.map((h) => (
                          <tr key={h.instrument_id} className="hover:bg-surface-muted/30">
                            <td className="py-2.5 pr-3 font-sans">
                              <Link
                                to={buildStockWorkstationPath(h.symbol, {
                                  exchange: h.exchange,
                                  market: h.market,
                                })}
                                className="font-semibold text-brand hover:underline"
                              >
                                {h.symbol}
                              </Link>
                              <div className="text-[10px] text-ink-muted">{h.sector}</div>
                            </td>
                            <td className="px-2.5 py-2.5 text-right">{Number(h.quantity)}</td>
                            <td className="px-2.5 py-2.5 text-right">
                              {formatCurrency(h.avg_cost_price, currency)}
                            </td>
                            <td className="px-2.5 py-2.5 text-right">
                              {formatCurrency(h.reference_price, currency)}
                            </td>
                            <td className="px-2.5 py-2.5 text-right font-semibold">
                              {formatCurrency(h.market_value, currency)}
                            </td>
                            <td
                              className={cn(
                                "px-2.5 py-2.5 text-right font-semibold",
                                Number(h.unrealized_pnl) >= 0 ? "text-bull" : "text-bear",
                              )}
                            >
                              {formatCurrency(h.unrealized_pnl, currency)}
                              {h.unrealized_pnl_pct !== null && (
                                <span className="ml-1 text-[10px]">
                                  ({h.unrealized_pnl_pct}%)
                                </span>
                              )}
                            </td>
                            <td className="px-2.5 py-2.5 text-right">{h.weight_pct}%</td>
                            <td className="pl-2.5 py-2.5 text-right font-sans">
                              <Link
                                to={`${ROUTES.RISK_CALCULATOR}?market=${h.market}&symbol=${h.symbol}&entry=${h.reference_price ?? h.avg_cost_price}`}
                                className="inline-flex items-center gap-1 rounded border border-line px-2 py-0.5 text-[10px] font-semibold text-ink hover:border-brand/50"
                              >
                                <Calculator className="h-3 w-3" aria-hidden="true" />
                                Size Risk
                              </Link>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </Card>
            </>
          )}
        </div>
      )}

      {/* TAB 2: RISK EXPOSURE & TARGET ALLOCATION REBALANCER (M3.3) */}
      {isAuthenticated && activeTab === "risk" && analytics && (
        <div className="space-y-5">
          <div className="grid gap-4 md:grid-cols-3">
            <Card className="space-y-1 p-4">
              <div className="flex items-center gap-1.5 text-[11px] font-semibold uppercase text-ink-muted">
                <Activity className="h-3.5 w-3.5 text-brand" aria-hidden="true" />
                Equity Exposure &amp; Cash
              </div>
              <p className="font-mono text-xl font-bold text-ink">
                {analytics.risk_summary.invested_exposure_pct}% Invested
              </p>
              <p className="text-xs text-ink-muted">
                Cash Reserve: {analytics.risk_summary.cash_reserve_pct}% · Max Drawdown:{" "}
                {analytics.risk_summary.max_drawdown_pct}%
              </p>
            </Card>
            <Card className="space-y-1 p-4">
              <div className="flex items-center gap-1.5 text-[11px] font-semibold uppercase text-ink-muted">
                <Scale className="h-3.5 w-3.5 text-brand" aria-hidden="true" />
                Concentration Risk (HHI)
              </div>
              <p className="font-mono text-xl font-bold text-ink">
                {analytics.risk_summary.diversification_rating.replace("_", " ")}
              </p>
              <p className="text-xs text-ink-muted">
                Largest Stock: {analytics.risk_summary.largest_holding_symbol ?? "None"} (
                {analytics.risk_summary.largest_holding_weight_pct}%) · HHI{" "}
                {analytics.risk_summary.hhi_concentration_index}
              </p>
            </Card>
            <Card className="space-y-1 p-4">
              <div className="flex items-center gap-1.5 text-[11px] font-semibold uppercase text-ink-muted">
                <ShieldAlert className="h-3.5 w-3.5 text-brand" aria-hidden="true" />
                Simulated Costs Drag
              </div>
              <p className="font-mono text-xl font-bold text-ink">
                {formatCurrency(analytics.risk_summary.total_simulated_fees_paid, currency)}
              </p>
              <p className="text-xs text-ink-muted">
                Simulated Slippage:{" "}
                {formatCurrency(analytics.risk_summary.total_simulated_slippage, currency)}
              </p>
            </Card>
          </div>

          {analytics.risk_summary.risk_notes.length > 0 && (
            <Card className="space-y-2">
              <h3 className="text-sm font-semibold text-ink">Portfolio Risk Observations</h3>
              <ul className="space-y-1 text-xs text-ink-muted">
                {analytics.risk_summary.risk_notes.map((n) => (
                  <li key={n}>• {n}</li>
                ))}
              </ul>
            </Card>
          )}

          {/* Target Allocation Rebalancer */}
          <Card className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-sm font-semibold text-ink">
                Target Allocation Rebalancer ({market} · {currency})
              </h2>
              <Badge variant="neutral">Illustrative Drift — Non-Advisory</Badge>
            </div>
            <form onSubmit={(e) => void handleSaveTarget(e)} className="flex flex-wrap gap-2 text-xs">
              <select
                value={targetType}
                onChange={(e) => setTargetType(e.target.value as "SECTOR" | "CASH" | "HOLDING")}
                className="rounded-lg border border-line bg-surface px-2.5 py-1.5 text-ink"
              >
                <option value="SECTOR">Sector</option>
                <option value="HOLDING">Holding Symbol</option>
                <option value="CASH">Cash Reserve</option>
              </select>
              <input
                type="text"
                value={targetType === "CASH" ? "Cash Reserve" : targetKey}
                onChange={(e) => setTargetKey(e.target.value)}
                disabled={targetType === "CASH"}
                placeholder="e.g. Technology or RELIANCE"
                className="rounded-lg border border-line bg-surface px-3 py-1.5 text-ink"
              />
              <input
                type="number"
                min="0"
                max="100"
                step="0.5"
                value={targetWeight}
                onChange={(e) => setTargetWeight(e.target.value)}
                className="w-24 rounded-lg border border-line bg-surface px-2.5 py-1.5 font-mono text-ink"
              />
              <button
                type="submit"
                className="inline-flex items-center gap-1 rounded-lg bg-brand px-3.5 py-1.5 font-semibold text-brand-foreground"
              >
                <Plus className="h-3.5 w-3.5" aria-hidden="true" />
                Save Target %
              </button>
            </form>

            {analytics.rebalance_drift.length === 0 ? (
              <p className="text-xs text-ink-muted">
                Add target weights above to calculate allocation drift against current holdings.
              </p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full border-collapse text-left text-xs">
                  <thead>
                    <tr className="border-b border-line text-[11px] text-ink-muted">
                      <th className="py-2 pr-3 font-semibold text-ink">Bucket</th>
                      <th className="px-2.5 py-2 text-right font-semibold">Current %</th>
                      <th className="px-2.5 py-2 text-right font-semibold">Target %</th>
                      <th className="px-2.5 py-2 text-right font-semibold">Drift %</th>
                      <th className="px-2.5 py-2 text-right font-semibold">Illustrative Delta</th>
                      <th className="pl-2.5 py-2 text-right font-semibold">Remove</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-line/60 font-mono tabular-nums">
                    {analytics.rebalance_drift.map((d) => (
                      <tr key={d.target_id ?? d.target_key}>
                        <td className="py-2 pr-3 font-sans font-semibold text-ink">
                          {d.target_key}{" "}
                          <span className="text-[10px] font-normal text-ink-muted">
                            ({d.target_type})
                          </span>
                        </td>
                        <td className="px-2.5 py-2 text-right">{d.current_weight_pct}%</td>
                        <td className="px-2.5 py-2 text-right">{d.target_weight_pct}%</td>
                        <td
                          className={cn(
                            "px-2.5 py-2 text-right font-semibold",
                            Math.abs(Number(d.drift_pct)) > 5 ? "text-amber-500" : "text-bull",
                          )}
                        >
                          {Number(d.drift_pct) > 0 ? "+" : ""}
                          {d.drift_pct}%
                        </td>
                        <td className="px-2.5 py-2 text-right">
                          {formatCurrency(d.illustrative_delta_amount, currency)}
                        </td>
                        <td className="pl-2.5 py-2 text-right">
                          {d.target_id && (
                            <button
                              type="button"
                              aria-label={`Delete target ${d.target_key}`}
                              onClick={() => void handleDeleteTarget(d.target_id!)}
                              className="text-ink-muted hover:text-bear"
                            >
                              <Trash2 className="h-3.5 w-3.5" />
                            </button>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>
        </div>
      )}

      {/* TAB 3: SIP & LONG-TERM INVESTMENT PLANNER (M3.4) */}
      {activeTab === "planner" && (
        <div className="space-y-5">
          <Alert
            variant="info"
            title="Illustrative Compounding Estimate — Not Guaranteed Returns"
          >
            <p className="text-xs">
              SIP and goal projections use deterministic Decimal monthly compounding based strictly
              on your entered assumptions. Market returns fluctuate and are never guaranteed.
            </p>
          </Alert>

          <div className="grid gap-5 xl:grid-cols-12">
            <Card className="space-y-4 xl:col-span-5">
              <h2 className="text-sm font-semibold text-ink">
                SIP &amp; Goal Parameters ({market} · {currency})
              </h2>
              <form onSubmit={(e) => void handleSavePlan(e)} className="space-y-3 text-xs">
                <label className="block space-y-1">
                  <span className="text-ink-muted">Plan Name</span>
                  <input
                    type="text"
                    value={planName}
                    onChange={(e) => setPlanName(e.target.value)}
                    className="w-full rounded-lg border border-line bg-surface px-3 py-1.5 text-ink"
                  />
                </label>
                <div className="grid grid-cols-2 gap-2.5">
                  <label className="block space-y-1">
                    <span className="text-ink-muted">Initial Lump Sum ({currency})</span>
                    <input
                      type="number"
                      min="0"
                      value={lumpSum}
                      onChange={(e) => setLumpSum(e.target.value)}
                      className="w-full rounded-lg border border-line bg-surface px-2.5 py-1.5 font-mono text-ink"
                    />
                  </label>
                  <label className="block space-y-1">
                    <span className="text-ink-muted">Monthly SIP ({currency})</span>
                    <input
                      type="number"
                      min="0"
                      value={monthlySip}
                      onChange={(e) => setMonthlySip(e.target.value)}
                      className="w-full rounded-lg border border-line bg-surface px-2.5 py-1.5 font-mono text-ink"
                    />
                  </label>
                  <label className="block space-y-1">
                    <span className="text-ink-muted">Annual Step-Up (%)</span>
                    <input
                      type="number"
                      min="0"
                      max="50"
                      value={stepUpPct}
                      onChange={(e) => setStepUpPct(e.target.value)}
                      className="w-full rounded-lg border border-line bg-surface px-2.5 py-1.5 font-mono text-ink"
                    />
                  </label>
                  <label className="block space-y-1">
                    <span className="text-ink-muted">Horizon (Years)</span>
                    <input
                      type="number"
                      min="1"
                      max="50"
                      value={horizonYears}
                      onChange={(e) => setHorizonYears(e.target.value)}
                      className="w-full rounded-lg border border-line bg-surface px-2.5 py-1.5 font-mono text-ink"
                    />
                  </label>
                  <label className="block space-y-1">
                    <span className="text-ink-muted">Conservative / Mod / Opt %</span>
                    <div className="flex gap-1">
                      <input
                        type="number"
                        value={consPct}
                        onChange={(e) => setConsPct(e.target.value)}
                        className="w-full rounded-lg border border-line bg-surface px-1.5 py-1.5 font-mono text-ink"
                      />
                      <input
                        type="number"
                        value={modPct}
                        onChange={(e) => setModPct(e.target.value)}
                        className="w-full rounded-lg border border-line bg-surface px-1.5 py-1.5 font-mono text-ink"
                      />
                      <input
                        type="number"
                        value={optPct}
                        onChange={(e) => setOptPct(e.target.value)}
                        className="w-full rounded-lg border border-line bg-surface px-1.5 py-1.5 font-mono text-ink"
                      />
                    </div>
                  </label>
                  <label className="block space-y-1">
                    <span className="text-ink-muted">Inflation Rate (%)</span>
                    <input
                      type="number"
                      min="0"
                      max="25"
                      value={inflationPct}
                      onChange={(e) => setInflationPct(e.target.value)}
                      className="w-full rounded-lg border border-line bg-surface px-2.5 py-1.5 font-mono text-ink"
                    />
                  </label>
                  <label className="block space-y-1">
                    <span className="text-ink-muted">Target Goal ({currency})</span>
                    <input
                      type="number"
                      min="0"
                      value={goalAmount}
                      onChange={(e) => setGoalAmount(e.target.value)}
                      className="w-full rounded-lg border border-line bg-surface px-2.5 py-1.5 font-mono text-ink"
                    />
                  </label>
                  <label className="block space-y-1">
                    <span className="text-ink-muted">Actual Value So Far</span>
                    <input
                      type="number"
                      min="0"
                      value={actualCurrent}
                      onChange={(e) => setActualCurrent(e.target.value)}
                      className="w-full rounded-lg border border-line bg-surface px-2.5 py-1.5 font-mono text-ink"
                    />
                  </label>
                </div>
                <label className="block space-y-1">
                  <span className="text-ink-muted">Actual Invested So Far ({currency})</span>
                  <input
                    type="number"
                    min="0"
                    value={actualInvested}
                    onChange={(e) => setActualInvested(e.target.value)}
                    className="w-full rounded-lg border border-line bg-surface px-2.5 py-1.5 font-mono text-ink"
                  />
                </label>

                <div className="flex flex-wrap gap-2 pt-1">
                  <button
                    type="button"
                    onClick={() => void runSipCalc()}
                    className="rounded-lg border border-brand/50 bg-brand/10 px-3.5 py-2 font-semibold text-brand"
                  >
                    Recalculate
                  </button>
                  {isAuthenticated && (
                    <button
                      type="submit"
                      className="rounded-lg bg-brand px-4 py-2 font-semibold text-brand-foreground"
                    >
                      Save Plan
                    </button>
                  )}
                </div>
              </form>
            </Card>

            <div className="space-y-4 xl:col-span-7">
              {sipResult && (
                <>
                  <div className="grid gap-3 sm:grid-cols-3">
                    {sipResult.scenarios.map((sc) => (
                      <Card key={sc.label} className="space-y-1 p-3.5">
                        <div className="flex items-center justify-between">
                          <span className="text-[10px] font-bold uppercase text-ink-muted">
                            {sc.label} ({sc.annual_return_pct}%)
                          </span>
                          {sc.goal_achieved !== null && (
                            <Badge variant={sc.goal_achieved ? "bull" : "warning"}>
                              {sc.goal_achieved ? "Goal Met" : "Gap"}
                            </Badge>
                          )}
                        </div>
                        <p className="font-mono text-lg font-bold tabular-nums text-ink">
                          {formatCompactMonetary(sc.projected_value, currency)}
                        </p>
                        <p className="text-[11px] text-ink-muted">
                          Real (inflation-adj):{" "}
                          <strong className="font-mono text-ink">
                            {formatCompactMonetary(sc.inflation_adjusted_value, currency)}
                          </strong>
                        </p>
                        <p className="text-[10px] text-ink-muted">
                          Invested: {formatCompactMonetary(sc.total_invested, currency)}
                        </p>
                      </Card>
                    ))}
                  </div>

                  {sipResult.required_monthly_sip_for_goal !== null && (
                    <Card className="flex flex-wrap items-center justify-between gap-2 p-3.5 text-xs">
                      <span className="text-ink-muted">
                        Illustrative Monthly SIP needed for Goal (Moderate {modPct}%):{" "}
                        <strong className="font-mono text-brand">
                          {formatCurrency(sipResult.required_monthly_sip_for_goal, currency)}/mo
                        </strong>
                      </span>
                      {sipResult.actual_vs_target_progress_pct !== null && (
                        <span className="font-mono text-ink">
                          Actual Progress: {sipResult.actual_vs_target_progress_pct}%
                        </span>
                      )}
                    </Card>
                  )}

                  {/* Yearly Contribution Schedule Table */}
                  <Card className="space-y-2 p-4">
                    <h3 className="text-xs font-semibold text-ink">
                      Yearly Illustrative Compounding Schedule ({currency})
                    </h3>
                    <div className="max-h-64 overflow-auto">
                      <table className="w-full border-collapse text-left text-xs">
                        <thead>
                          <tr className="border-b border-line text-[10px] text-ink-muted">
                            <th className="py-1.5 pr-2">Year</th>
                            <th className="px-2 py-1.5 text-right">Invested</th>
                            <th className="px-2 py-1.5 text-right">Conservative</th>
                            <th className="px-2 py-1.5 text-right">Moderate</th>
                            <th className="px-2 py-1.5 text-right">Optimistic</th>
                            <th className="pl-2 py-1.5 text-right">Real (Mod)</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-line/50 font-mono text-[11px] tabular-nums">
                          {sipResult.yearly_schedule.map((row) => (
                            <tr key={row.year}>
                              <td className="py-1.5 pr-2 font-semibold">Yr {row.year}</td>
                              <td className="px-2 py-1.5 text-right text-ink-muted">
                                {formatCompactMonetary(row.cumulative_invested, currency)}
                              </td>
                              <td className="px-2 py-1.5 text-right">
                                {formatCompactMonetary(row.conservative_value, currency)}
                              </td>
                              <td className="px-2 py-1.5 text-right font-semibold text-brand">
                                {formatCompactMonetary(row.moderate_value, currency)}
                              </td>
                              <td className="px-2 py-1.5 text-right text-bull">
                                {formatCompactMonetary(row.optimistic_value, currency)}
                              </td>
                              <td className="pl-2 py-1.5 text-right text-ink-muted">
                                {formatCompactMonetary(
                                  row.inflation_adjusted_moderate_value,
                                  currency,
                                )}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </Card>
                </>
              )}

              {/* Saved User Plans */}
              {isAuthenticated && savedPlans.length > 0 && (
                <Card className="space-y-3 p-4">
                  <h3 className="text-sm font-semibold text-ink">
                    Saved {market} Investment Plans ({savedPlans.length})
                  </h3>
                  <div className="space-y-2">
                    {savedPlans.map((p) => (
                      <div
                        key={p.id}
                        className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-line bg-surface-muted/30 p-3 text-xs"
                      >
                        <div>
                          <div className="font-semibold text-ink">{p.name}</div>
                          <div className="font-mono text-[11px] text-ink-muted">
                            {formatCurrency(p.monthly_sip_amount, p.currency)}/mo · {p.horizon_years}
                            y · Actual: {formatCompactMonetary(p.actual_current_value, p.currency)}
                          </div>
                        </div>
                        <button
                          type="button"
                          aria-label={`Delete plan ${p.name}`}
                          onClick={() => void deleteInvestmentPlan(p.id).then(loadPortfolioData)}
                          className="text-ink-muted hover:text-bear"
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </div>
                    ))}
                  </div>
                </Card>
              )}
            </div>
          </div>
        </div>
      )}

      {/* TAB 4: MANUAL TRACKED PERSONAL HOLDINGS (STRICTLY SEPARATED) */}
      {isAuthenticated && activeTab === "tracked" && (
        <div className="space-y-4">
          <Alert
            variant="info"
            title="Manually Tracked Holdings — Strictly Separate from Simulated Paper Accounts"
          >
            <p className="text-xs">
              Records added here are personal self-entered notes for tracking outside positions.
              They never mix with your Paper Trading virtual cash balance or simulated executions.
            </p>
          </Alert>
          <Card className="space-y-3">
            <h2 className="text-sm font-semibold text-ink">
              Add Manual Tracked Holding ({market} · {currency})
            </h2>
            <form
              onSubmit={(e) => void handleAddTrackedHolding(e)}
              className="grid gap-2 text-xs sm:grid-cols-6"
            >
              <input
                type="text"
                placeholder="Symbol (e.g. TCS)"
                value={thSymbol}
                onChange={(e) => setThSymbol(e.target.value)}
                required
                className="rounded-lg border border-line bg-surface px-2.5 py-1.5 font-mono text-ink"
              />
              <input
                type="text"
                placeholder="Exchange"
                value={thExchange}
                onChange={(e) => setThExchange(e.target.value)}
                required
                className="rounded-lg border border-line bg-surface px-2.5 py-1.5 font-mono text-ink"
              />
              <input
                type="number"
                step="0.01"
                min="0.01"
                placeholder="Qty"
                value={thQty}
                onChange={(e) => setThQty(e.target.value)}
                required
                className="rounded-lg border border-line bg-surface px-2.5 py-1.5 font-mono text-ink"
              />
              <input
                type="number"
                step="0.01"
                min="0.01"
                placeholder={`Avg Cost (${currency})`}
                value={thPrice}
                onChange={(e) => setThPrice(e.target.value)}
                required
                className="rounded-lg border border-line bg-surface px-2.5 py-1.5 font-mono text-ink"
              />
              <input
                type="text"
                placeholder="Sector (optional)"
                value={thSector}
                onChange={(e) => setThSector(e.target.value)}
                className="rounded-lg border border-line bg-surface px-2.5 py-1.5 text-ink"
              />
              <button
                type="submit"
                className="rounded-lg bg-brand px-3 py-1.5 font-semibold text-brand-foreground"
              >
                Add Entry
              </button>
            </form>
          </Card>

          <Card className="space-y-2">
            <h3 className="text-sm font-semibold text-ink">
              Tracked {market} Entries ({tracked.length})
            </h3>
            {tracked.length === 0 ? (
              <p className="py-6 text-center text-xs text-ink-muted">
                No manual tracked holdings recorded for {market}.
              </p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full border-collapse text-left text-xs">
                  <thead>
                    <tr className="border-b border-line text-[11px] text-ink-muted">
                      <th className="py-2 pr-3">Symbol</th>
                      <th className="px-2 py-2">Sector</th>
                      <th className="px-2 py-2 text-right">Qty</th>
                      <th className="px-2 py-2 text-right">Avg Cost</th>
                      <th className="px-2 py-2 text-right">Cost Basis</th>
                      <th className="pl-2 py-2 text-right">Delete</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-line/60 font-mono tabular-nums">
                    {tracked.map((row) => (
                      <tr key={row.id}>
                        <td className="py-2 pr-3 font-semibold text-ink">
                          {row.exchange}:{row.symbol}
                        </td>
                        <td className="px-2 py-2 font-sans text-ink-muted">{row.sector ?? "—"}</td>
                        <td className="px-2 py-2 text-right">{Number(row.quantity)}</td>
                        <td className="px-2 py-2 text-right">
                          {formatCurrency(row.avg_cost_price, row.currency)}
                        </td>
                        <td className="px-2 py-2 text-right font-semibold">
                          {formatCurrency(row.cost_basis, row.currency)}
                        </td>
                        <td className="pl-2 py-2 text-right">
                          <button
                            type="button"
                            aria-label={`Delete ${row.symbol}`}
                            onClick={() => void deleteTrackedHolding(row.id).then(loadPortfolioData)}
                            className="text-ink-muted hover:text-bear"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>
        </div>
      )}
    </div>
  );
}

function BenchmarkCurveChart({
  points,
  benchmarkSymbol,
}: {
  points: PortfolioAnalytics["equity_curve"];
  benchmarkSymbol: string;
}) {
  if (points.length < 2) {
    return (
      <div className="flex h-48 items-center justify-center rounded-xl border border-dashed border-line text-xs text-ink-muted">
        Insufficient benchmark history to render comparison curve.
      </div>
    );
  }
  const pVals = points.map((p) => Number(p.portfolio_return_pct));
  const bVals = points.map((p) => (p.benchmark_return_pct !== null ? Number(p.benchmark_return_pct) : 0));
  const all = [...pVals, ...bVals, 0];
  const minV = Math.min(...all);
  const maxV = Math.max(...all);
  const span = Math.max(maxV - minV, 1);

  const w = 520;
  const h = 160;
  const toX = (i: number) => (i / Math.max(points.length - 1, 1)) * w;
  const toY = (v: number) => h - 12 - ((v - minV) / span) * (h - 24);
  const pPath = pVals.map((v, i) => `${i === 0 ? "M" : "L"}${toX(i).toFixed(1)},${toY(v).toFixed(1)}`).join(" ");
  const bPath = bVals.map((v, i) => `${i === 0 ? "M" : "L"}${toX(i).toFixed(1)},${toY(v).toFixed(1)}`).join(" ");

  return (
    <div className="space-y-2">
      <svg
        viewBox={`0 0 ${w} ${h}`}
        className="h-44 w-full"
        role="img"
        aria-label={`Portfolio return vs ${benchmarkSymbol} benchmark curve`}
      >
        <line
          x1="0"
          y1={toY(0)}
          x2={w}
          y2={toY(0)}
          stroke="currentColor"
          strokeOpacity="0.2"
          strokeDasharray="4 4"
        />
        <path d={bPath} fill="none" stroke="#94A3B8" strokeWidth="1.75" strokeDasharray="3 3" />
        <path d={pPath} fill="none" stroke="#14B8A6" strokeWidth="2.5" />
      </svg>
      <div className="flex flex-wrap items-center justify-between text-[11px] text-ink-muted">
        <div className="flex items-center gap-4">
          <span className="inline-flex items-center gap-1.5">
            <span className="h-0.5 w-4 bg-brand" aria-hidden="true" />
            Virtual Portfolio (%)
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-0.5 w-4 border-t border-dashed border-ink-muted" aria-hidden="true" />
            {benchmarkSymbol} (%)
          </span>
        </div>
        <span className="font-mono">
          {points[0].date_label} → {points[points.length - 1].date_label}
        </span>
      </div>
    </div>
  );
}
