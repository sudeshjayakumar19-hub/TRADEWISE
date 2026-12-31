import { useCallback, useEffect, useMemo, useRef, useState, type KeyboardEvent } from "react";
import {
  AlertCircle,
  ArrowRight,
  BarChart3,
  Building2,
  Database,
  Info,
  Lock,
  RefreshCw,
} from "lucide-react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { ROUTES } from "@/config/routes";
import { useAuth } from "@/context/AuthContext";
import { useWorkspace } from "@/context/WorkspaceContext";
import { useMarketStream } from "@/hooks/useMarketStream";
import {
  addWatchlistItem,
  ApiRequestError,
  createWatchlist,
  fetchInstrumentCandles,
  fetchInstrumentIndicators,
  fetchMarketProvidersStatus,
  fetchStockFinancials,
  fetchStockFundamentals,
  fetchStockMyActivity,
  fetchStockResearch,
  fetchStockWorkstationOverview,
  removeWatchlistItem,
} from "@/lib/api-client";
import { cn } from "@/lib/cn";
import {
  formatCompactMonetary,
  formatCurrency,
  formatHistoricalDate,
  formatShares,
  formatVolume,
} from "@/lib/formatters";
import type {
  CandleInterval,
  CandleRange,
  CandleSeriesResponse,
  IndicatorKey,
  IndicatorSeries,
  MarketProvidersStatusResponse,
} from "@/types/market";
import type {
  StockFinancialStatements,
  StockFundamentals,
  StockMyActivity,
  StockResearch,
  StockWorkstationOverview,
} from "@/types/stocks";
import { InteractiveChart } from "@/components/charts/InteractiveChart";
import { ProviderHealthDrawer } from "@/components/markets/ProviderHealthDrawer";
import { StockFinancialsTab } from "@/components/stocks/StockFinancialsTab";
import { StockFundamentalsTab } from "@/components/stocks/StockFundamentalsTab";
import { StockHeroHeader } from "@/components/stocks/StockHeroHeader";
import { StockMyActivityTab } from "@/components/stocks/StockMyActivityTab";
import { StockNewsFilingsTab } from "@/components/stocks/StockNewsFilingsTab";
import { StockResearchTab } from "@/components/stocks/StockResearchTab";
import { Alert } from "@/components/ui/Alert";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";

type WorkstationTabId =
  | "overview"
  | "my-activity"
  | "fundamentals"
  | "financials"
  | "research"
  | "news";

interface TabDefinition {
  id: WorkstationTabId;
  label: string;
  milestoneTag?: string;
}

const WORKSTATION_TABS: TabDefinition[] = [
  { id: "overview", label: "Overview & Chart" },
  { id: "fundamentals", label: "Fundamentals" },
  { id: "financials", label: "Financial Statements" },
  { id: "research", label: "Research" },
  { id: "news", label: "News & Filings" },
  { id: "my-activity", label: "My Activity" },
];

export function StockWorkstationPage() {
  const { symbol = "" } = useParams<{ symbol: string }>();
  const [searchParams] = useSearchParams();
  const exchangeParam = searchParams.get("exchange");
  const marketParam = searchParams.get("market");

  const { isAuthenticated } = useAuth();
  const { setActiveMarket } = useWorkspace();

  const [activeTab, setActiveTab] = useState<WorkstationTabId>("overview");
  const tabButtonRefs = useRef<Record<string, HTMLButtonElement | null>>({});

  // Overview state
  const [overview, setOverview] = useState<StockWorkstationOverview | null>(null);
  const [overviewLoading, setOverviewLoading] = useState(true);
  const [overviewError, setOverviewError] = useState<string | null>(null);
  const [notFound, setNotFound] = useState(false);

  // Chart & Indicator state
  const [interval, setInterval] = useState<CandleInterval>("1d");
  const [range, setRange] = useState<CandleRange>("6m");
  const [enabledIndicators, setEnabledIndicators] = useState<IndicatorKey[]>(["sma"]);
  const [candleData, setCandleData] = useState<CandleSeriesResponse | null>(null);
  const [indicatorSeries, setIndicatorSeries] = useState<IndicatorSeries[]>([]);
  const [chartLoading, setChartLoading] = useState(false);
  const [chartError, setChartError] = useState<string | null>(null);

  // Provider Health drawer state
  const [providersStatus, setProvidersStatus] = useState<MarketProvidersStatusResponse | null>(
    null,
  );
  const [providersLoading, setProvidersLoading] = useState(false);
  const [healthDrawerOpen, setHealthDrawerOpen] = useState(false);

  // Tenant-isolated My Activity state
  const [myActivity, setMyActivity] = useState<StockMyActivity | null>(null);
  const [myActivityLoading, setMyActivityLoading] = useState(false);
  const [myActivityError, setMyActivityError] = useState<string | null>(null);
  const [watchlistBusy, setWatchlistBusy] = useState(false);
  const [actionNotice, setActionNotice] = useState<string | null>(null);

  // Company Profile & Fundamentals state (M2.2)
  const [fundamentals, setFundamentals] = useState<StockFundamentals | null>(null);
  const [fundamentalsLoading, setFundamentalsLoading] = useState(false);
  const [fundamentalsError, setFundamentalsError] = useState<string | null>(null);

  // Financial Statements state (M2.3)
  const [finPeriodType, setFinPeriodType] = useState<"annual" | "quarterly">("annual");
  const [finConsolidation, setFinConsolidation] = useState<"consolidated" | "standalone">(
    "consolidated",
  );
  const [financials, setFinancials] = useState<StockFinancialStatements | null>(null);
  const [financialsLoading, setFinancialsLoading] = useState(false);
  const [financialsError, setFinancialsError] = useState<string | null>(null);

  // Data-Grounded Research & Filing References state (M2.4)
  const [research, setResearch] = useState<StockResearch | null>(null);
  const [researchLoading, setResearchLoading] = useState(false);
  const [researchError, setResearchError] = useState<string | null>(null);

  const loadOverview = useCallback(
    async (signal?: AbortSignal) => {
      if (!symbol.trim()) {
        setNotFound(true);
        setOverview(null);
        setOverviewLoading(false);
        return;
      }
      setOverviewLoading(true);
      setOverviewError(null);
      setNotFound(false);
      try {
        const data = await fetchStockWorkstationOverview(
          symbol,
          { exchange: exchangeParam, market: marketParam },
          signal,
        );
        if (signal?.aborted) return;
        setOverview(data);
        setActiveMarket(data.market);
        // Reset interval to 1d if current interval is intraday and provider doesn't support it
        if (!data.capabilities.supports_intraday) {
          setInterval((prev) =>
            prev === "1m" || prev === "5m" || prev === "15m" || prev === "1h" ? "1d" : prev,
          );
        }
      } catch (err) {
        if (signal?.aborted) return;
        if (err instanceof ApiRequestError && err.status === 404) {
          setNotFound(true);
          setOverview(null);
        } else {
          setOverviewError(
            err instanceof Error ? err.message : "Failed to load stock workstation overview.",
          );
        }
      } finally {
        if (!signal?.aborted) {
          setOverviewLoading(false);
        }
      }
    },
    [symbol, exchangeParam, marketParam, setActiveMarket],
  );

  const loadProvidersHealth = useCallback(async (signal?: AbortSignal) => {
    setProvidersLoading(true);
    try {
      const data = await fetchMarketProvidersStatus(signal);
      if (!signal?.aborted) {
        setProvidersStatus(data);
      }
    } catch {
      // Keep previous status silently if health check fails
    } finally {
      if (!signal?.aborted) {
        setProvidersLoading(false);
      }
    }
  }, []);

  const loadMyActivity = useCallback(
    async (signal?: AbortSignal) => {
      if (!isAuthenticated || !symbol.trim()) {
        setMyActivity(null);
        setMyActivityError(null);
        setMyActivityLoading(false);
        return;
      }
      setMyActivityLoading(true);
      setMyActivityError(null);
      try {
        const data = await fetchStockMyActivity(
          symbol,
          { exchange: exchangeParam, market: marketParam },
          signal,
        );
        if (!signal?.aborted) {
          setMyActivity(data);
        }
      } catch (err) {
        if (signal?.aborted) return;
        if (err instanceof ApiRequestError && err.status === 404) {
          setMyActivity(null);
        } else {
          setMyActivityError(
            err instanceof Error ? err.message : "Failed to load personal activity.",
          );
        }
      } finally {
        if (!signal?.aborted) {
          setMyActivityLoading(false);
        }
      }
    },
    [isAuthenticated, symbol, exchangeParam, marketParam],
  );

  const loadFundamentals = useCallback(
    async (signal?: AbortSignal) => {
      if (!symbol.trim()) {
        setFundamentals(null);
        setFundamentalsError(null);
        setFundamentalsLoading(false);
        return;
      }
      setFundamentalsLoading(true);
      setFundamentalsError(null);
      try {
        const data = await fetchStockFundamentals(
          symbol,
          { exchange: exchangeParam, market: marketParam },
          signal,
        );
        if (!signal?.aborted) {
          setFundamentals(data);
        }
      } catch (err) {
        if (signal?.aborted) return;
        if (err instanceof ApiRequestError && err.status === 404) {
          setFundamentals(null);
        } else {
          setFundamentalsError(
            err instanceof Error ? err.message : "Failed to load fundamentals.",
          );
        }
      } finally {
        if (!signal?.aborted) {
          setFundamentalsLoading(false);
        }
      }
    },
    [symbol, exchangeParam, marketParam],
  );

  const loadFinancials = useCallback(
    async (signal?: AbortSignal) => {
      if (!symbol.trim()) {
        setFinancials(null);
        setFinancialsError(null);
        setFinancialsLoading(false);
        return;
      }
      setFinancialsLoading(true);
      setFinancialsError(null);
      try {
        const data = await fetchStockFinancials(
          symbol,
          {
            statement: "all",
            period_type: finPeriodType,
            consolidation: finConsolidation,
            limit: finPeriodType === "quarterly" ? 8 : 6,
            exchange: exchangeParam,
            market: marketParam,
          },
          signal,
        );
        if (!signal?.aborted) {
          setFinancials(data);
        }
      } catch (err) {
        if (signal?.aborted) return;
        if (err instanceof ApiRequestError && err.status === 404) {
          setFinancials(null);
        } else {
          setFinancialsError(
            err instanceof Error ? err.message : "Failed to load financial statements.",
          );
        }
      } finally {
        if (!signal?.aborted) {
          setFinancialsLoading(false);
        }
      }
    },
    [symbol, finPeriodType, finConsolidation, exchangeParam, marketParam],
  );

  useEffect(() => {
    const controller = new AbortController();
    void loadOverview(controller.signal);
    void loadProvidersHealth(controller.signal);
    void loadFundamentals(controller.signal);
    return () => controller.abort();
  }, [loadOverview, loadProvidersHealth, loadFundamentals]);

  const loadResearch = useCallback(
    async (signal?: AbortSignal) => {
      if (!symbol.trim()) {
        setResearch(null);
        setResearchError(null);
        setResearchLoading(false);
        return;
      }
      setResearchLoading(true);
      setResearchError(null);
      try {
        const data = await fetchStockResearch(
          symbol,
          { exchange: exchangeParam, market: marketParam },
          signal,
        );
        if (!signal?.aborted) {
          setResearch(data);
        }
      } catch (err) {
        if (signal?.aborted) return;
        if (err instanceof ApiRequestError && err.status === 404) {
          setResearch(null);
        } else {
          setResearchError(
            err instanceof Error ? err.message : "Failed to load research synthesis.",
          );
        }
      } finally {
        if (!signal?.aborted) {
          setResearchLoading(false);
        }
      }
    },
    [symbol, exchangeParam, marketParam],
  );

  useEffect(() => {
    if (activeTab !== "financials") return;
    const controller = new AbortController();
    void loadFinancials(controller.signal);
    return () => controller.abort();
  }, [activeTab, loadFinancials]);

  useEffect(() => {
    if (activeTab !== "research" && activeTab !== "news") return;
    const controller = new AbortController();
    void loadResearch(controller.signal);
    return () => controller.abort();
  }, [activeTab, loadResearch]);

  useEffect(() => {
    const controller = new AbortController();
    void loadMyActivity(controller.signal);
    return () => controller.abort();
  }, [loadMyActivity]);

  // Load candles and indicators once overview instrument UUID is resolved
  useEffect(() => {
    if (!overview) {
      setCandleData(null);
      setIndicatorSeries([]);
      return;
    }
    const controller = new AbortController();
    setChartLoading(true);
    setChartError(null);

    const candlesPromise = fetchInstrumentCandles(
      overview.id,
      { interval, range },
      controller.signal,
    );
    const indicatorsPromise =
      enabledIndicators.length > 0
        ? fetchInstrumentIndicators(
            overview.id,
            { indicators: enabledIndicators, interval, range },
            controller.signal,
          )
        : Promise.resolve(null);

    void Promise.all([candlesPromise, indicatorsPromise])
      .then(([candlesResp, indResp]) => {
        if (controller.signal.aborted) return;
        setCandleData(candlesResp);
        setIndicatorSeries(indResp?.indicators ?? []);
      })
      .catch((err) => {
        if (controller.signal.aborted) return;
        setChartError(
          err instanceof Error ? err.message : "Unable to load historical OHLCV data.",
        );
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setChartLoading(false);
        }
      });

    return () => controller.abort();
  }, [overview, interval, range, enabledIndicators]);

  const streamIds = useMemo(() => (overview ? [overview.id] : []), [overview]);
  const marketStream = useMarketStream({
    instrumentIds: streamIds,
    enabled: Boolean(overview),
    isAuthenticated,
    supportsStreaming: overview?.capabilities.supports_streaming ?? false,
    isSampleMode: overview?.provenance.is_sample ?? true,
  });

  const liveQuote = overview ? (marketStream.quotesById[overview.id] ?? overview.quote) : null;

  const handleToggleIndicator = useCallback((key: IndicatorKey) => {
    setEnabledIndicators((prev) =>
      prev.includes(key) ? prev.filter((item) => item !== key) : [...prev, key],
    );
  }, []);

  const handleToggleWatchlistMembership = useCallback(
    async (watchlistId: string, currentlyIncluded: boolean) => {
      if (!overview) return;
      setWatchlistBusy(true);
      setActionNotice(null);
      try {
        if (currentlyIncluded) {
          await removeWatchlistItem(watchlistId, overview.id);
          setActionNotice(`Removed ${overview.symbol} from watchlist.`);
        } else {
          await addWatchlistItem(watchlistId, overview.id);
          setActionNotice(`Added ${overview.symbol} to watchlist.`);
        }
        await loadMyActivity();
      } catch (err) {
        setActionNotice(err instanceof Error ? err.message : "Watchlist update failed.");
      } finally {
        setWatchlistBusy(false);
      }
    },
    [overview, loadMyActivity],
  );

  const handleHeroWatchlistToggle = useCallback(async () => {
    if (!overview || !isAuthenticated) return;
    setWatchlistBusy(true);
    setActionNotice(null);
    try {
      const watchlists = myActivity?.watchlists ?? [];
      if (watchlists.length === 0) {
        const created = await createWatchlist({
          name: `${overview.market} Watchlist`,
          market: overview.market,
        });
        await addWatchlistItem(created.id, overview.id);
        setActionNotice(`Created ${created.name} and added ${overview.symbol}.`);
      } else {
        const target =
          watchlists.find((wl) => wl.contains_instrument) ??
          watchlists.find((wl) => wl.is_default) ??
          watchlists[0];
        if (target.contains_instrument) {
          await removeWatchlistItem(target.watchlist_id, overview.id);
          setActionNotice(`Removed ${overview.symbol} from ${target.watchlist_name}.`);
        } else {
          await addWatchlistItem(target.watchlist_id, overview.id);
          setActionNotice(`Added ${overview.symbol} to ${target.watchlist_name}.`);
        }
      }
      await loadMyActivity();
    } catch (err) {
      setActionNotice(err instanceof Error ? err.message : "Watchlist update failed.");
    } finally {
      setWatchlistBusy(false);
    }
  }, [overview, isAuthenticated, myActivity, loadMyActivity]);

  const handleTabKeyDown = (event: KeyboardEvent<HTMLButtonElement>, index: number) => {
    let nextIndex: number | null = null;
    if (event.key === "ArrowRight") nextIndex = (index + 1) % WORKSTATION_TABS.length;
    else if (event.key === "ArrowLeft")
      nextIndex = (index - 1 + WORKSTATION_TABS.length) % WORKSTATION_TABS.length;
    else if (event.key === "Home") nextIndex = 0;
    else if (event.key === "End") nextIndex = WORKSTATION_TABS.length - 1;

    if (nextIndex !== null) {
      event.preventDefault();
      const targetTab = WORKSTATION_TABS[nextIndex];
      setActiveTab(targetTab.id);
      tabButtonRefs.current[targetTab.id]?.focus();
    }
  };

  // Visual period high/low range progress
  const rangeBarPercent = useMemo(() => {
    if (!overview) return null;
    const low = overview.period_low !== null ? Number(overview.period_low) : NaN;
    const high = overview.period_high !== null ? Number(overview.period_high) : NaN;
    const price =
      (liveQuote?.last_price ?? overview.latest_close) !== null
        ? Number(liveQuote?.last_price ?? overview.latest_close)
        : NaN;
    if (!Number.isFinite(low) || !Number.isFinite(high) || !Number.isFinite(price)) return null;
    if (high <= low) return 50;
    return Math.min(100, Math.max(0, ((price - low) / (high - low)) * 100));
  }, [overview, liveQuote]);

  if (overviewLoading) {
    return (
      <div className="space-y-6">
        <Card className="h-44 animate-pulse bg-surface-muted/50">
          <span className="sr-only">Loading stock workstation…</span>
        </Card>
        <div className="grid gap-6 xl:grid-cols-12">
          <Card className="h-[460px] animate-pulse bg-surface-muted/50 xl:col-span-8">
            <span className="sr-only">Loading chart…</span>
          </Card>
          <Card className="h-[460px] animate-pulse bg-surface-muted/50 xl:col-span-4">
            <span className="sr-only">Loading market inspector…</span>
          </Card>
        </div>
      </div>
    );
  }

  if (notFound) {
    return (
      <Card className="mx-auto max-w-2xl space-y-4 py-10 text-center">
        <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl border border-bear/30 bg-bear/10 text-bear">
          <AlertCircle className="h-6 w-6" aria-hidden="true" />
        </div>
        <h1 className="text-xl font-bold text-ink">
          Instrument “{symbol.toUpperCase()}” Not Found
        </h1>
        <p className="mx-auto max-w-md text-sm text-ink-muted">
          No active instrument matching that ticker exists in the verified TRADEWISE India
          (NSE/BSE) or US (NYSE/NASDAQ) catalog. TRADEWISE never fabricates prices or listings for
          unknown symbols.
        </p>
        <div className="flex flex-wrap justify-center gap-3 pt-2">
          <Link
            to={`${ROUTES.MARKETS}?market=IN`}
            className="rounded-lg bg-brand px-4 py-2 text-xs font-semibold text-brand-foreground hover:opacity-90"
          >
            Browse India Markets (INR)
          </Link>
          <Link
            to={`${ROUTES.MARKETS}?market=US`}
            className="rounded-lg border border-line bg-surface-muted px-4 py-2 text-xs font-semibold text-ink hover:border-brand/50"
          >
            Browse US Markets (USD)
          </Link>
        </div>
      </Card>
    );
  }

  if (overviewError || !overview) {
    return (
      <div className="space-y-4">
        <Alert variant="error" title="Unable to Load Stock Workstation">
          <p className="text-xs">{overviewError ?? "Unexpected error loading instrument."}</p>
        </Alert>
        <button
          type="button"
          onClick={() => void loadOverview()}
          className="inline-flex items-center gap-1.5 rounded-lg border border-line bg-surface px-3.5 py-2 text-xs font-semibold text-ink hover:border-brand/50"
        >
          <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
          Retry
        </button>
      </div>
    );
  }

  const activityCount = myActivity
    ? (myActivity.paper_position ? 1 : 0) +
      myActivity.recent_orders.length +
      myActivity.journal_entries.length +
      myActivity.backtest_runs.length
    : 0;

  return (
    <div className="space-y-6">
      {/* Stock Overview Hero */}
      <StockHeroHeader
        overview={overview}
        liveQuote={liveQuote}
        isAuthenticated={isAuthenticated}
        isWatchlisted={Boolean(myActivity?.is_watchlisted)}
        watchlistBusy={watchlistBusy}
        onToggleWatchlist={() => void handleHeroWatchlistToggle()}
        onOpenProviderHealth={() => {
          setHealthDrawerOpen(true);
          void loadProvidersHealth();
        }}
        availableCapital={myActivity?.paper_account?.available_cash ?? null}
      />

      {actionNotice && (
        <Alert variant="info">
          <p className="text-xs">{actionNotice}</p>
        </Alert>
      )}

      {/* Explicit Data Provenance / Stale Warning */}
      <Alert
        variant={
          overview.provenance.is_sample
            ? "warning"
            : overview.provenance.is_stale || overview.provenance.data_mode === "UNAVAILABLE"
              ? "error"
              : "info"
        }
        title={
          overview.provenance.is_sample
            ? "Historical Sample Demonstration Dataset (Not Live Market Prices)"
            : overview.provenance.is_stale
              ? `Stale ${overview.provenance.data_mode} Market Data Notice`
              : `${overview.provenance.provider} · ${overview.provenance.data_mode} Data`
        }
      >
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs">
          <span>{overview.provenance.stale_reason ?? overview.provenance.disclaimer}</span>
          <span className="inline-flex items-center gap-1 font-mono text-ink">
            <Database className="h-3 w-3" aria-hidden="true" />
            {overview.provenance.provider} ({overview.provenance.dataset_version}) · As of{" "}
            {formatHistoricalDate(overview.provenance.as_of)}
          </span>
        </div>
      </Alert>

      {/* Accessible Workstation Tabs */}
      <div className="overflow-x-auto border-b border-line">
        <div
          role="tablist"
          aria-label="Stock workstation sections"
          className="flex min-w-max items-center gap-1 pb-px"
        >
          {WORKSTATION_TABS.map((tab, idx) => {
            const isSelected = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                ref={(el) => {
                  tabButtonRefs.current[tab.id] = el;
                }}
                id={`stock-tab-${tab.id}`}
                type="button"
                role="tab"
                aria-selected={isSelected}
                aria-controls={`stock-panel-${tab.id}`}
                tabIndex={isSelected ? 0 : -1}
                onClick={() => setActiveTab(tab.id)}
                onKeyDown={(e) => handleTabKeyDown(e, idx)}
                className={cn(
                  "inline-flex items-center gap-1.5 border-b-2 px-3.5 py-2.5 text-xs font-semibold transition-colors",
                  isSelected
                    ? "border-brand text-brand"
                    : "border-transparent text-ink-muted hover:border-line hover:text-ink",
                )}
              >
                <span>{tab.label}</span>
                {tab.id === "my-activity" && isAuthenticated && activityCount > 0 && (
                  <span className="rounded-full bg-brand/15 px-1.5 py-0.5 font-mono text-[10px] text-brand">
                    {activityCount}
                  </span>
                )}
                {tab.milestoneTag && (
                  <span className="rounded border border-line bg-surface-muted px-1.5 py-0.5 font-mono text-[10px] text-ink-muted">
                    {tab.milestoneTag}
                  </span>
                )}
              </button>
            );
          })}
        </div>
      </div>

      {/* Tab Panel 1: Overview & Interactive Chart */}
      {activeTab === "overview" && (
        <section
          id="stock-panel-overview"
          role="tabpanel"
          aria-labelledby="stock-tab-overview"
          className="grid gap-6 xl:grid-cols-12"
        >
          {/* Left: Interactive Chart + Technical Indicators */}
          <div className="min-w-0 space-y-4 xl:col-span-8">
            {chartError && <Alert variant="error">{chartError}</Alert>}

            <InteractiveChart
              instrumentName={overview.name}
              candleData={candleData}
              indicators={indicatorSeries}
              enabledIndicators={enabledIndicators}
              onToggleIndicator={handleToggleIndicator}
              interval={interval}
              onIntervalChange={setInterval}
              range={range}
              onRangeChange={setRange}
              loading={chartLoading}
              supportsIntraday={overview.capabilities.supports_intraday}
              streamTransportMode={marketStream.transportMode}
              liveQuote={liveQuote}
            />

            {!overview.capabilities.supports_intraday && (
              <div className="flex items-start gap-2.5 rounded-xl border border-line bg-surface-muted/40 px-4 py-3 text-xs text-ink-muted">
                <Lock className="mt-0.5 h-3.5 w-3.5 shrink-0 text-brand" aria-hidden="true" />
                <p>
                  <strong className="text-ink">Intraday intervals (1m, 5m, 15m, 1h) locked:</strong>{" "}
                  The active provider (
                  <span className="font-mono">{overview.provenance.provider}</span>) supplies
                  verified{" "}
                  <span className="font-mono">
                    {overview.capabilities.supported_intervals.join(", ").toUpperCase()}
                  </span>{" "}
                  historical bars only. TRADEWISE never fabricates intraday candles.
                </p>
              </div>
            )}
          </div>

          {/* Right: Session Summary, Historical Range & Provenance Inspector */}
          <div className="min-w-0 space-y-5 xl:col-span-4">
            {/* Period Range Bar & Key Session Reference Metrics */}
            <Card className="space-y-4">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <BarChart3 className="h-4 w-4 text-brand" aria-hidden="true" />
                  <h2 className="text-sm font-semibold text-ink">Reference Price &amp; Range</h2>
                </div>
                <Badge variant="neutral">{overview.currency}</Badge>
              </div>

              {/* Historical Period Low - High Visual Bar */}
              {overview.period_low !== null && overview.period_high !== null && (
                <div className="space-y-1.5 rounded-xl border border-line bg-surface-muted/35 p-3">
                  <div className="flex items-center justify-between text-[11px] text-ink-muted">
                    <span>Available Period Low</span>
                    <span>Available Period High</span>
                  </div>
                  <div className="relative h-2 w-full overflow-hidden rounded-full bg-line/60">
                    <div
                      className="h-full rounded-full bg-brand"
                      style={{ width: `${rangeBarPercent ?? 50}%` }}
                    />
                  </div>
                  <div className="flex items-center justify-between font-mono text-xs font-semibold tabular-nums text-ink">
                    <span>{formatCurrency(overview.period_low, overview.currency)}</span>
                    <span>{formatCurrency(overview.period_high, overview.currency)}</span>
                  </div>
                </div>
              )}

              <dl className="grid grid-cols-2 gap-3 text-xs">
                <div className="rounded-lg border border-line bg-surface-muted/30 p-2.5">
                  <dt className="text-ink-muted">Previous Close</dt>
                  <dd className="mt-0.5 font-mono font-semibold tabular-nums text-ink">
                    {formatCurrency(
                      liveQuote?.previous_close ?? overview.previous_close,
                      overview.currency,
                    )}
                  </dd>
                </div>
                <div className="rounded-lg border border-line bg-surface-muted/30 p-2.5">
                  <dt className="text-ink-muted">Latest Volume</dt>
                  <dd className="mt-0.5 font-mono font-semibold tabular-nums text-ink">
                    {formatVolume(liveQuote?.volume ?? overview.latest_volume)}
                  </dd>
                </div>
                <div className="rounded-lg border border-line bg-surface-muted/30 p-2.5">
                  <dt className="text-ink-muted">Session Open</dt>
                  <dd className="mt-0.5 font-mono font-semibold tabular-nums text-ink">
                    {formatCurrency(liveQuote?.open_price, overview.currency)}
                  </dd>
                </div>
                <div className="rounded-lg border border-line bg-surface-muted/30 p-2.5">
                  <dt className="text-ink-muted">Session High / Low</dt>
                  <dd className="mt-0.5 font-mono font-semibold tabular-nums text-ink">
                    {liveQuote?.high_price && liveQuote?.low_price
                      ? `${formatCurrency(liveQuote.high_price, overview.currency)} / ${formatCurrency(liveQuote.low_price, overview.currency)}`
                      : "—"}
                  </dd>
                </div>
                <div className="rounded-lg border border-line bg-surface-muted/30 p-2.5">
                  <dt className="text-ink-muted">Tick / Lot Size</dt>
                  <dd className="mt-0.5 font-mono font-semibold tabular-nums text-ink">
                    {overview.tick_size} / {overview.lot_size}
                  </dd>
                </div>
                <div className="rounded-lg border border-line bg-surface-muted/30 p-2.5">
                  <dt className="text-ink-muted">Trading Days</dt>
                  <dd className="mt-0.5 font-mono font-semibold tabular-nums text-ink">
                    {overview.trading_days_available > 0
                      ? `${overview.trading_days_available} bars`
                      : "None"}
                  </dd>
                </div>
              </dl>
            </Card>

            {/* Dataset Coverage & Provenance */}
            <Card className="space-y-3">
              <div className="flex items-center gap-2">
                <Info className="h-4 w-4 text-brand" aria-hidden="true" />
                <h2 className="text-sm font-semibold text-ink">Dataset Coverage &amp; Licensing</h2>
              </div>

              <dl className="space-y-2 text-xs">
                <div className="flex items-center justify-between gap-2">
                  <dt className="text-ink-muted">Historical Window</dt>
                  <dd className="font-mono text-ink">
                    {overview.earliest_candle_at && overview.latest_candle_at
                      ? `${formatHistoricalDate(overview.earliest_candle_at)} → ${formatHistoricalDate(overview.latest_candle_at)}`
                      : "Unavailable"}
                  </dd>
                </div>
                <div className="flex items-center justify-between gap-2">
                  <dt className="text-ink-muted">Data Provider</dt>
                  <dd className="font-mono text-ink">{overview.provenance.provider}</dd>
                </div>
                <div className="flex items-center justify-between gap-2">
                  <dt className="text-ink-muted">Redistribution Scope</dt>
                  <dd className="font-mono text-ink">
                    {overview.provenance.redistribution_scope ?? "SAMPLE_ONLY"}
                  </dd>
                </div>
                <div className="flex items-center justify-between gap-2">
                  <dt className="text-ink-muted">Supported Intervals</dt>
                  <dd className="font-mono uppercase text-ink">
                    {overview.capabilities.supported_intervals.join(", ")}
                  </dd>
                </div>
              </dl>

              <p className="rounded-lg border border-line bg-surface-muted/40 p-2.5 text-[11px] leading-relaxed text-ink-muted">
                All fundamentals, financial statements, technical indicators, and research citations
                are derived strictly from verified backend records with explicit provenance.
              </p>
            </Card>

            {/* Concise Company Profile Summary Card (M2.2) */}
            {overview.profile_summary && (
              <Card className="space-y-3">
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <Building2 className="h-4 w-4 text-brand" aria-hidden="true" />
                    <h2 className="text-sm font-semibold text-ink">Company Snapshot</h2>
                  </div>
                  <Badge variant={overview.profile_summary.provenance.is_sample ? "warning" : "bull"}>
                    {overview.profile_summary.provenance.is_sample ? "Sample" : "Filing"}
                  </Badge>
                </div>
                {overview.profile_summary.description && (
                  <p className="line-clamp-3 text-xs leading-relaxed text-ink-muted">
                    {overview.profile_summary.description}
                  </p>
                )}
                <dl className="grid grid-cols-2 gap-2.5 text-xs">
                  <div>
                    <dt className="text-ink-muted">Market Cap</dt>
                    <dd className="font-mono font-semibold tabular-nums text-ink">
                      {formatCompactMonetary(
                        overview.profile_summary.market_cap,
                        overview.currency,
                      )}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-ink-muted">Shares</dt>
                    <dd className="font-mono font-semibold tabular-nums text-ink">
                      {formatShares(overview.profile_summary.shares_outstanding)}
                    </dd>
                  </div>
                </dl>
                <button
                  type="button"
                  onClick={() => setActiveTab("fundamentals")}
                  className="inline-flex items-center gap-1 text-xs font-semibold text-brand hover:underline"
                >
                  Open Full Profile &amp; Fundamentals
                  <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                </button>
              </Card>
            )}
          </div>
        </section>
      )}

      {/* Tab Panel 2: Company Profile & Fundamentals (M2.2) */}
      {activeTab === "fundamentals" && (
        <section
          id="stock-panel-fundamentals"
          role="tabpanel"
          aria-labelledby="stock-tab-fundamentals"
        >
          <StockFundamentalsTab
            overview={overview}
            fundamentals={fundamentals}
            loading={fundamentalsLoading}
            error={fundamentalsError}
            onRetry={() => void loadFundamentals()}
          />
        </section>
      )}

      {/* Tab Panel 3: Tenant-Isolated My Activity */}
      {activeTab === "my-activity" && (
        <section
          id="stock-panel-my-activity"
          role="tabpanel"
          aria-labelledby="stock-tab-my-activity"
        >
          <StockMyActivityTab
            overview={overview}
            isAuthenticated={isAuthenticated}
            activity={myActivity}
            loading={myActivityLoading}
            error={myActivityError}
            watchlistBusy={watchlistBusy}
            onToggleWatchlistMembership={(wlId, included) =>
              void handleToggleWatchlistMembership(wlId, included)
            }
            onQuickAddWatchlist={() => void handleHeroWatchlistToggle()}
          />
        </section>
      )}

      {/* Tab Panel 4: Multi-Period Financial Statements & Historical Comparisons (M2.3) */}
      {activeTab === "financials" && (
        <section
          id="stock-panel-financials"
          role="tabpanel"
          aria-labelledby="stock-tab-financials"
        >
          <StockFinancialsTab
            overview={overview}
            financials={financials}
            loading={financialsLoading}
            error={financialsError}
            periodType={finPeriodType}
            consolidation={finConsolidation}
            onPeriodTypeChange={setFinPeriodType}
            onConsolidationChange={setFinConsolidation}
            onRetry={() => void loadFinancials()}
          />
        </section>
      )}

      {activeTab === "research" && (
        <section
          id="stock-panel-research"
          role="tabpanel"
          aria-labelledby="stock-tab-research"
        >
          <StockResearchTab
            overview={overview}
            research={research}
            loading={researchLoading}
            error={researchError}
            onRetry={() => void loadResearch()}
            onNavigateTab={(target) => setActiveTab(target)}
          />
        </section>
      )}

      {activeTab === "news" && (
        <section id="stock-panel-news" role="tabpanel" aria-labelledby="stock-tab-news">
          <StockNewsFilingsTab
            overview={overview}
            filings={research?.filing_references ?? []}
            newsFeedStatus={research?.news_feed_status ?? "PLANNED_PHASE_4"}
          />
        </section>
      )}

      {/* Provider Health Drawer */}
      <ProviderHealthDrawer
        open={healthDrawerOpen}
        onClose={() => setHealthDrawerOpen(false)}
        providersStatus={providersStatus}
        loading={providersLoading}
        onRefresh={() => void loadProvidersHealth()}
        wsConnectionState={marketStream.connectionState}
        transportMode={marketStream.transportMode}
        reconnectAttempt={marketStream.reconnectAttempt}
        lastHeartbeatAt={marketStream.lastHeartbeatAt}
        streamError={marketStream.error}
        selectedQuoteCached={Boolean(liveQuote?.provenance.is_cached)}
        selectedQuoteCacheAgeSeconds={liveQuote?.provenance.cache_age_seconds ?? null}
      />
    </div>
  );
}
