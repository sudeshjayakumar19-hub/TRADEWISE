import { useCallback, useEffect, useMemo, useState } from "react";
import {
  Activity,
  ArrowUpRight,
  BookmarkCheck,
  BookmarkPlus,
  Clock,
  Database,
  Globe2,
  Search,
  Wallet,
} from "lucide-react";
import { Link, useSearchParams } from "react-router-dom";
import { MARKETS, type MarketCode } from "@/config/markets";
import { buildStockWorkstationPath, ROUTES } from "@/config/routes";
import { useAuth } from "@/context/AuthContext";
import { useMarketStream } from "@/hooks/useMarketStream";
import {
  addWatchlistItem,
  ApiRequestError,
  createWatchlist,
  deleteWatchlist,
  fetchInstrumentCandles,
  fetchInstrumentIndicators,
  fetchMarketOverview,
  fetchMarketProvidersStatus,
  fetchWatchlists,
  removeWatchlistItem,
  updateWatchlist,
} from "@/lib/api-client";
import { cn } from "@/lib/cn";
import {
  formatCurrency,
  formatHistoricalDate,
  formatSignedChange,
  formatVolume,
} from "@/lib/formatters";
import type {
  CandleInterval,
  CandleRange,
  CandleSeriesResponse,
  IndicatorKey,
  IndicatorSeries,
  InstrumentSnapshot,
  MarketOverviewResponse,
  MarketProvidersStatusResponse,
  Watchlist,
} from "@/types/market";
import { DataSourceBadge } from "@/components/charts/DataSourceBadge";
import { InteractiveChart } from "@/components/charts/InteractiveChart";
import { MarketScreenerPanel } from "@/components/markets/MarketScreenerPanel";
import { ProviderHealthDrawer } from "@/components/markets/ProviderHealthDrawer";
import { Alert } from "@/components/ui/Alert";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";
import { WatchlistPanel } from "@/features/markets/WatchlistPanel";

export function MarketsDashboardPage() {
  const { user, isAuthenticated } = useAuth();
  const [searchParams] = useSearchParams();
  const urlMarketParam = searchParams.get("market");
  const urlSymbolParam = searchParams.get("symbol");
  const initialMarket: MarketCode =
    urlMarketParam === "US" || urlMarketParam === "IN"
      ? urlMarketParam
      : (user?.preferences?.default_market ?? "IN");

  const [market, setMarket] = useState<MarketCode>(initialMarket);
  const [overview, setOverview] = useState<MarketOverviewResponse | null>(null);
  const [overviewLoading, setOverviewLoading] = useState(true);
  const [overviewError, setOverviewError] = useState<string | null>(null);
  const [providersStatus, setProvidersStatus] = useState<MarketProvidersStatusResponse | null>(
    null,
  );
  const [providersLoading, setProvidersLoading] = useState(false);
  const [healthDrawerOpen, setHealthDrawerOpen] = useState(false);

  const [activeExchange, setActiveExchange] = useState<string>("ALL");
  const [searchQuery, setSearchQuery] = useState("");
  const [selectedInstrument, setSelectedInstrument] = useState<InstrumentSnapshot | null>(null);

  const [interval, setInterval] = useState<CandleInterval>("1d");
  const [range, setRange] = useState<CandleRange>("6m");
  const [enabledIndicators, setEnabledIndicators] = useState<IndicatorKey[]>(["sma", "rsi"]);

  const [candleData, setCandleData] = useState<CandleSeriesResponse | null>(null);
  const [indicatorSeries, setIndicatorSeries] = useState<IndicatorSeries[]>([]);
  const [chartLoading, setChartLoading] = useState(false);

  const [watchlists, setWatchlists] = useState<Watchlist[]>([]);
  const [activeWatchlistId, setActiveWatchlistId] = useState<string | null>(null);
  const [watchlistLoading, setWatchlistLoading] = useState(false);
  const [watchlistError, setWatchlistError] = useState<string | null>(null);

  // Sync market if explicitly navigated via URL query (?market=IN|US) or user preferences
  useEffect(() => {
    if (urlMarketParam === "IN" || urlMarketParam === "US") {
      setMarket(urlMarketParam);
    } else if (user?.preferences?.default_market) {
      setMarket(user.preferences.default_market);
    }
  }, [urlMarketParam, user?.preferences?.default_market]);

  // Fetch market overview whenever market switches
  useEffect(() => {
    const controller = new AbortController();
    setOverviewLoading(true);
    setOverviewError(null);
    setActiveExchange("ALL");
    setSearchQuery("");

    fetchMarketOverview(market, controller.signal)
      .then((data) => {
        setOverview(data);
        const allItems = [
          ...data.exchange_sections.flatMap((sec) => sec.instruments),
          ...data.indices,
        ];
        const requested = urlSymbolParam
          ? allItems.find((i) => i.symbol.toUpperCase() === urlSymbolParam.toUpperCase())
          : null;
        const defaultEquity =
          requested ?? data.exchange_sections[0]?.instruments[0] ?? data.indices[0] ?? null;
        setSelectedInstrument(defaultEquity);
      })
      .catch((err: unknown) => {
        if (controller.signal.aborted) return;
        setOverviewError(
          err instanceof ApiRequestError
            ? err.message
            : "Unable to load market overview from backend.",
        );
      })
      .finally(() => {
        if (!controller.signal.aborted) setOverviewLoading(false);
      });

    return () => controller.abort();
  }, [market, urlSymbolParam]);

  // Fetch secret-free provider health status (non-blocking; degrades cleanly if offline)
  const loadProvidersStatus = useCallback((signal?: AbortSignal) => {
    setProvidersLoading(true);
    fetchMarketProvidersStatus(signal)
      .then((statusRes) => {
        if (!signal?.aborted && Array.isArray(statusRes?.providers)) {
          setProvidersStatus(statusRes);
        }
      })
      .catch(() => {
        if (!signal?.aborted) {
          setProvidersStatus(null);
        }
      })
      .finally(() => {
        if (!signal?.aborted) {
          setProvidersLoading(false);
        }
      });
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    loadProvidersStatus(controller.signal);
    return () => controller.abort();
  }, [market, isAuthenticated, loadProvidersStatus]);

  // Fetch OHLCV candles and indicators for selected instrument
  useEffect(() => {
    if (!selectedInstrument) {
      setCandleData(null);
      setIndicatorSeries([]);
      return;
    }

    const controller = new AbortController();
    setChartLoading(true);

    const candlesPromise = fetchInstrumentCandles(
      selectedInstrument.id,
      { interval, range },
      controller.signal,
    );
    const indicatorsPromise =
      enabledIndicators.length > 0
        ? fetchInstrumentIndicators(
            selectedInstrument.id,
            { indicators: enabledIndicators, interval, range },
            controller.signal,
          )
        : Promise.resolve(null);

    Promise.all([candlesPromise, indicatorsPromise])
      .then(([candlesRes, indicatorsRes]) => {
        setCandleData(candlesRes);
        setIndicatorSeries(indicatorsRes ? indicatorsRes.indicators : []);
      })
      .catch(() => {
        if (!controller.signal.aborted) {
          setCandleData(null);
          setIndicatorSeries([]);
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setChartLoading(false);
      });

    return () => controller.abort();
  }, [selectedInstrument, interval, range, enabledIndicators]);

  // Load user's market-scoped watchlists when signed in
  const loadWatchlists = useCallback(async () => {
    if (!isAuthenticated) {
      setWatchlists([]);
      setActiveWatchlistId(null);
      return;
    }
    setWatchlistLoading(true);
    setWatchlistError(null);
    try {
      const list = await fetchWatchlists(market);
      setWatchlists(list);
      setActiveWatchlistId((prev) =>
        prev && list.some((w) => w.id === prev) ? prev : (list[0]?.id ?? null),
      );
    } catch (err) {
      setWatchlistError(
        err instanceof ApiRequestError ? err.message : "Could not load watchlists.",
      );
    } finally {
      setWatchlistLoading(false);
    }
  }, [isAuthenticated, market]);

  useEffect(() => {
    void loadWatchlists();
  }, [loadWatchlists]);

  const activeWatchlist = useMemo(
    () => watchlists.find((w) => w.id === activeWatchlistId) ?? watchlists[0] ?? null,
    [watchlists, activeWatchlistId],
  );

  const watchedInstrumentIds = useMemo(
    () => new Set(activeWatchlist?.items.map((item) => item.instrument_id) ?? []),
    [activeWatchlist],
  );

  const filteredEquities = useMemo(() => {
    if (!overview) return [];
    const sections =
      activeExchange === "ALL"
        ? overview.exchange_sections
        : overview.exchange_sections.filter((sec) => sec.exchange === activeExchange);
    const all = sections.flatMap((sec) => sec.instruments);
    const q = searchQuery.trim().toLowerCase();
    if (!q) return all;
    return all.filter(
      (inst) =>
        inst.symbol.toLowerCase().includes(q) ||
        inst.name.toLowerCase().includes(q) ||
        (inst.sector?.toLowerCase().includes(q) ?? false),
    );
  }, [overview, activeExchange, searchQuery]);

  const handleToggleIndicator = (key: IndicatorKey) => {
    setEnabledIndicators((prev) =>
      prev.includes(key) ? prev.filter((item) => item !== key) : [...prev, key],
    );
  };

  const handleCreateWatchlist = async (name: string) => {
    setWatchlistError(null);
    try {
      const created = await createWatchlist({ name, market });
      setWatchlists((prev) => [...prev, created]);
      setActiveWatchlistId(created.id);
    } catch (err) {
      setWatchlistError(
        err instanceof ApiRequestError ? err.message : "Could not create watchlist.",
      );
    }
  };

  const handleRenameWatchlist = async (id: string, name: string) => {
    setWatchlistError(null);
    try {
      const updated = await updateWatchlist(id, { name });
      setWatchlists((prev) => prev.map((wl) => (wl.id === id ? updated : wl)));
    } catch (err) {
      setWatchlistError(
        err instanceof ApiRequestError ? err.message : "Could not rename watchlist.",
      );
    }
  };

  const handleDeleteWatchlist = async (id: string) => {
    setWatchlistError(null);
    try {
      await deleteWatchlist(id);
      setWatchlists((prev) => {
        const next = prev.filter((wl) => wl.id !== id);
        if (activeWatchlistId === id) {
          setActiveWatchlistId(next[0]?.id ?? null);
        }
        return next;
      });
    } catch (err) {
      setWatchlistError(
        err instanceof ApiRequestError ? err.message : "Could not delete watchlist.",
      );
    }
  };

  const handleToggleWatchInstrument = async (inst: InstrumentSnapshot) => {
    if (!isAuthenticated) return;
    setWatchlistError(null);

    try {
      let targetWatchlist = activeWatchlist;
      if (!targetWatchlist) {
        const defaultName = market === "IN" ? "India Core Watchlist" : "US Core Watchlist";
        targetWatchlist = await createWatchlist({ name: defaultName, market });
        setWatchlists([targetWatchlist]);
        setActiveWatchlistId(targetWatchlist.id);
      }

      const alreadyIn = targetWatchlist.items.some((item) => item.instrument_id === inst.id);
      const updated = alreadyIn
        ? await removeWatchlistItem(targetWatchlist.id, inst.id)
        : await addWatchlistItem(targetWatchlist.id, inst.id);

      setWatchlists((prev) => prev.map((wl) => (wl.id === updated.id ? updated : wl)));
    } catch (err) {
      setWatchlistError(
        err instanceof ApiRequestError ? err.message : "Could not update watchlist.",
      );
    }
  };

  const handleRemoveWatchlistItem = async (watchlistId: string, instrumentId: string) => {
    setWatchlistError(null);
    try {
      const updated = await removeWatchlistItem(watchlistId, instrumentId);
      setWatchlists((prev) => prev.map((wl) => (wl.id === updated.id ? updated : wl)));
    } catch (err) {
      setWatchlistError(
        err instanceof ApiRequestError ? err.message : "Could not remove instrument.",
      );
    }
  };

  const marketMeta = MARKETS[market];
  const activeProviderHealth = useMemo(
    () => providersStatus?.providers?.find((p) => p.market === market) ?? null,
    [providersStatus, market],
  );
  const supportsIntraday = Boolean(activeProviderHealth?.supports_intraday);
  const supportsStreaming = Boolean(activeProviderHealth?.supports_streaming);
  const isSampleProvider =
    overview?.provenance.is_sample ?? activeProviderHealth?.data_mode === "SAMPLE";

  // Automatically revert intraday intervals back to 1D when switching to a daily-only provider
  useEffect(() => {
    if (!supportsIntraday && ["1m", "5m", "15m", "1h"].includes(interval)) {
      setInterval("1d");
    }
  }, [supportsIntraday, interval]);

  // Subscribe to selected instrument + active watchlist items via reusable useMarketStream hook
  const streamInstrumentIds = useMemo(() => {
    const ids: string[] = [];
    if (selectedInstrument?.id) {
      ids.push(selectedInstrument.id);
    }
    const currentWl = watchlists.find((w) => w.id === activeWatchlistId) ?? watchlists[0];
    if (currentWl) {
      for (const item of currentWl.items) {
        ids.push(item.instrument_id);
      }
    }
    return ids;
  }, [selectedInstrument?.id, watchlists, activeWatchlistId]);

  const marketStream = useMarketStream({
    instrumentIds: streamInstrumentIds,
    enabled: Boolean(overview) && streamInstrumentIds.length > 0,
    isAuthenticated,
    supportsStreaming,
    isSampleMode: isSampleProvider,
  });

  const selectedLiveQuote = selectedInstrument
    ? (marketStream.quotesById[selectedInstrument.id] ?? null)
    : null;

  const hasProviderProblem =
    activeProviderHealth !== null &&
    (activeProviderHealth.status === "DEGRADED" ||
      activeProviderHealth.status === "CIRCUIT_OPEN" ||
      activeProviderHealth.status === "TOKEN_EXPIRED" ||
      activeProviderHealth.status === "UNCONFIGURED" ||
      activeProviderHealth.stale_data_detected);

  return (
    <div className="space-y-6">
      {/* Top Market Header & India / US Switcher */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-2xl font-bold tracking-tight text-ink">
              {marketMeta.name} Market Dashboard
            </h1>
            <Badge variant="brand">
              {marketMeta.currency} ({marketMeta.currencySymbol})
            </Badge>
          </div>
          <p className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-ink-muted">
            <span className="inline-flex items-center gap-1">
              <Globe2 className="h-3.5 w-3.5" aria-hidden="true" />
              Exchanges: <strong className="font-mono text-ink">{marketMeta.exchanges.join(" · ")}</strong>
            </span>
            <span className="inline-flex items-center gap-1">
              <Clock className="h-3.5 w-3.5" aria-hidden="true" />
              Regular Hours: <strong className="text-ink">{marketMeta.regularHours}</strong>
            </span>
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <button
            type="button"
            onClick={() => setHealthDrawerOpen(true)}
            aria-label="Open provider health drawer"
            className="inline-flex items-center gap-2 rounded-xl border border-line bg-surface px-3 py-2 text-xs font-semibold text-ink shadow-sm transition-colors hover:border-brand/50 hover:bg-surface-muted"
          >
            <span
              className={cn(
                "h-2 w-2 rounded-full",
                hasProviderProblem
                  ? "bg-bear"
                  : activeProviderHealth?.status === "HEALTHY"
                    ? "bg-bull"
                    : "bg-warning",
              )}
              aria-hidden="true"
            />
            <Activity className="h-3.5 w-3.5 text-brand" aria-hidden="true" />
            <span>Provider Health</span>
            <Badge
              variant={
                hasProviderProblem
                  ? "bear"
                  : marketStream.transportMode === "websocket"
                    ? "bull"
                    : marketStream.transportMode === "polling"
                      ? "brand"
                      : "warning"
              }
            >
              {hasProviderProblem
                ? "Issue"
                : marketStream.transportMode === "websocket"
                  ? "WS Live"
                  : marketStream.transportMode === "polling"
                    ? "REST Poll"
                    : "Sample"}
            </Badge>
          </button>

          <div
            role="group"
            aria-label="Select financial market"
            className="inline-flex rounded-xl border border-line bg-surface p-1 shadow-sm"
          >
            {(["IN", "US"] as const).map((code) => {
              const info = MARKETS[code];
              const active = market === code;
              return (
                <button
                  key={code}
                  type="button"
                  onClick={() => setMarket(code)}
                  aria-pressed={active}
                  className={cn(
                    "rounded-lg px-4 py-2 text-xs font-semibold transition-colors",
                    active
                      ? "bg-brand text-brand-foreground shadow-sm"
                      : "text-ink-muted hover:text-ink",
                  )}
                >
                  {info.name} ({info.currency} {info.currencySymbol})
                </button>
              );
            })}
          </div>
        </div>
      </div>

      {/* Explicit Data Provenance & Provider Connection Status Notices */}
      {overview && (
        <Alert
          variant={
            overview.provenance.is_sample
              ? "warning"
              : overview.provenance.is_stale
                ? "error"
                : "info"
          }
          title={
            overview.provenance.is_sample
              ? "Historical Sample Demonstration Dataset (Not Live Prices)"
              : overview.provenance.is_stale
                ? `Stale ${overview.provenance.data_mode} Market Data Notice`
                : `${overview.provenance.provider} (${overview.provenance.data_mode} Market Data)`
          }
        >
          <div className="flex flex-wrap items-center gap-x-4 gap-y-1.5 text-xs">
            <span>{overview.provenance.stale_reason ?? overview.provenance.disclaimer}</span>
            <DataSourceBadge provenance={overview.provenance} showMarketStatus />
            <span className="inline-flex items-center gap-1 font-mono text-ink">
              <Database className="h-3 w-3" aria-hidden="true" />
              {overview.provenance.provider} ({overview.provenance.dataset_version}) · As of{" "}
              {formatHistoricalDate(overview.provenance.as_of)}
            </span>
          </div>
        </Alert>
      )}

      {hasProviderProblem && activeProviderHealth && (
        <Alert
          variant={
            activeProviderHealth.status === "CIRCUIT_OPEN" ||
            activeProviderHealth.status === "TOKEN_EXPIRED"
              ? "error"
              : "warning"
          }
          title={`Market Data Provider Issue (${activeProviderHealth.provider_name} · ${activeProviderHealth.status})`}
        >
          <p className="text-xs">
            {activeProviderHealth.last_error_message ??
              "Provider connection is currently degraded or returning stale quotes. Simulated orders will not execute on stale or invalid prices."}
          </p>
        </Alert>
      )}

      {overviewError && <Alert variant="error">{overviewError}</Alert>}

      {/* Benchmark Market Index Cards */}
      <section aria-label={`${marketMeta.name} benchmark indices`} className="space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-ink-muted">
            {market === "IN"
              ? "Indian Benchmark Indices (NIFTY 50 & SENSEX)"
              : "US Benchmark Indices (S&P 500, NASDAQ Composite & Dow Jones)"}
          </h2>
          {overview && <DataSourceBadge provenance={overview.provenance} compact />}
        </div>

        {overviewLoading ? (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {[1, 2].map((i) => (
              <Card key={i} className="h-28 animate-pulse bg-surface-muted/50">
                <span className="sr-only">Loading index…</span>
              </Card>
            ))}
          </div>
        ) : (
          <div
            className={cn(
              "grid gap-4",
              (overview?.indices.length ?? 0) >= 3 ? "sm:grid-cols-3" : "sm:grid-cols-2",
            )}
          >
            {overview?.indices.map((idxInst) => {
              const change = formatSignedChange(idxInst.change, idxInst.change_percent);
              const selected = selectedInstrument?.id === idxInst.id;
              return (
                <button
                  key={idxInst.id}
                  type="button"
                  onClick={() => setSelectedInstrument(idxInst)}
                  className={cn(
                    "rounded-xl border bg-surface p-4 text-left shadow-sm transition-all",
                    selected
                      ? "border-brand ring-2 ring-brand/25"
                      : "border-line hover:border-brand/50",
                  )}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-xs font-bold text-ink">{idxInst.symbol}</span>
                    <Badge variant="neutral">
                      {idxInst.exchange} · {idxInst.currency}
                    </Badge>
                  </div>
                  <p className="mt-0.5 text-xs text-ink-muted">{idxInst.name}</p>
                  <div className="mt-3 flex items-baseline justify-between gap-2 font-mono tabular-nums">
                    <span className="text-xl font-bold text-ink">
                      {formatCurrency(idxInst.latest_close, idxInst.currency)}
                    </span>
                    <span
                      className={cn(
                        "text-xs font-semibold",
                        change.direction === "up"
                          ? "text-bull"
                          : change.direction === "down"
                            ? "text-bear"
                            : "text-ink-muted",
                      )}
                    >
                      {change.text}
                    </span>
                  </div>
                  <p className="mt-1.5 text-[10px] text-ink-muted">
                    Historical sample close · {formatHistoricalDate(idxInst.provenance.as_of)}
                  </p>
                </button>
              );
            })}
          </div>
        )}
      </section>

      {/* Main Trading Workspace: Chart + Exchange Directory + Watchlist Panel */}
      <div className="grid gap-6 xl:grid-cols-12">
        <div className="min-w-0 space-y-6 xl:col-span-8">
          {selectedInstrument && (
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-line bg-surface px-4 py-2.5 text-xs">
              <div className="flex flex-wrap items-center gap-2">
                <Badge variant="neutral">{selectedInstrument.exchange}</Badge>
                <span className="font-semibold text-ink">{selectedInstrument.name}</span>
              </div>
              <Link
                to={buildStockWorkstationPath(selectedInstrument.symbol, {
                  exchange: selectedInstrument.exchange,
                  market: selectedInstrument.market,
                })}
                className="inline-flex items-center gap-1 rounded-lg bg-brand/15 px-3 py-1 font-semibold text-brand transition-colors hover:bg-brand/25"
              >
                Open Workstation
                <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
              </Link>
            </div>
          )}

          <InteractiveChart
            instrumentName={selectedInstrument?.name ?? ""}
            candleData={candleData}
            indicators={indicatorSeries}
            enabledIndicators={enabledIndicators}
            onToggleIndicator={handleToggleIndicator}
            interval={interval}
            onIntervalChange={setInterval}
            range={range}
            onRangeChange={setRange}
            loading={chartLoading}
            supportsIntraday={supportsIntraday}
            streamTransportMode={marketStream.transportMode}
            liveQuote={selectedLiveQuote}
          />

          {/* Exchange Sections & Stock Directory */}
          <Card className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="text-sm font-semibold text-ink">
                  {marketMeta.name} Stocks by Exchange
                </h2>
                <div
                  role="group"
                  aria-label="Filter by exchange"
                  className="inline-flex rounded-lg border border-line bg-surface-muted p-0.5"
                >
                  {["ALL", ...marketMeta.exchanges].map((ex) => (
                    <button
                      key={ex}
                      type="button"
                      onClick={() => setActiveExchange(ex)}
                      aria-pressed={activeExchange === ex}
                      className={cn(
                        "rounded-md px-2.5 py-1 text-xs font-semibold transition-colors",
                        activeExchange === ex
                          ? "bg-surface text-ink shadow-sm"
                          : "text-ink-muted hover:text-ink",
                      )}
                    >
                      {ex}
                    </button>
                  ))}
                </div>
              </div>

              <div className="relative w-full sm:w-56">
                <Search
                  className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-ink-muted"
                  aria-hidden="true"
                />
                <input
                  type="search"
                  aria-label={`Search ${marketMeta.name} stocks`}
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Filter symbol or sector…"
                  className="w-full rounded-lg border border-line bg-canvas py-1.5 pl-8 pr-3 text-xs text-ink placeholder:text-ink-muted focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand/30"
                />
              </div>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-line text-[11px] uppercase tracking-wider text-ink-muted">
                  <tr>
                    <th className="py-2 pr-3 font-semibold">Symbol</th>
                    <th className="py-2 pr-3 font-semibold">Exchange</th>
                    <th className="py-2 pr-3 font-semibold">Sector</th>
                    <th className="py-2 pr-3 text-right font-semibold">Sample Close</th>
                    <th className="py-2 pr-3 text-right font-semibold">Change</th>
                    <th className="hidden py-2 pr-3 text-right font-semibold sm:table-cell">
                      Volume
                    </th>
                    <th className="py-2 text-right font-semibold">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line">
                  {filteredEquities.map((inst) => {
                    const change = formatSignedChange(inst.change, inst.change_percent);
                    const isSelected = selectedInstrument?.id === inst.id;
                    const isWatched = watchedInstrumentIds.has(inst.id);
                    return (
                      <tr
                        key={inst.id}
                        className={cn(
                          "transition-colors",
                          isSelected ? "bg-brand/10" : "hover:bg-surface-muted/60",
                        )}
                      >
                        <td className="py-2.5 pr-3">
                          <button
                            type="button"
                            onClick={() => setSelectedInstrument(inst)}
                            className="text-left"
                          >
                            <span className="block font-mono font-bold text-ink">
                              {inst.symbol}
                            </span>
                            <span className="block max-w-[180px] truncate text-[11px] text-ink-muted">
                              {inst.name}
                            </span>
                          </button>
                        </td>
                        <td className="py-2.5 pr-3">
                          <Badge variant="neutral">
                            {inst.exchange} · {inst.currency}
                          </Badge>
                        </td>
                        <td className="py-2.5 pr-3 text-ink-muted">{inst.sector ?? "—"}</td>
                        <td className="py-2.5 pr-3 text-right font-mono font-semibold tabular-nums text-ink">
                          {formatCurrency(inst.latest_close, inst.currency)}
                        </td>
                        <td
                          className={cn(
                            "py-2.5 pr-3 text-right font-mono tabular-nums",
                            change.direction === "up"
                              ? "text-bull"
                              : change.direction === "down"
                                ? "text-bear"
                                : "text-ink-muted",
                          )}
                        >
                          {change.text}
                        </td>
                        <td className="hidden py-2.5 pr-3 text-right font-mono tabular-nums text-ink-muted sm:table-cell">
                          {formatVolume(inst.latest_volume)}
                        </td>
                        <td className="py-2.5 text-right">
                          <div className="inline-flex items-center gap-1.5">
                            <Link
                              to={buildStockWorkstationPath(inst.symbol, {
                                exchange: inst.exchange,
                                market: inst.market,
                              })}
                              className="inline-flex items-center gap-1 rounded-lg border border-line bg-surface px-2.5 py-1 text-[11px] font-semibold text-ink hover:border-brand/50 hover:text-brand"
                            >
                              Workstation
                              <ArrowUpRight className="h-3 w-3" aria-hidden="true" />
                            </Link>
                            <Link
                              to={`${ROUTES.PAPER_TRADING}?market=${inst.market}&symbol=${encodeURIComponent(inst.symbol)}`}
                              className="inline-flex items-center gap-1 rounded-lg bg-brand/15 px-2.5 py-1 text-[11px] font-semibold text-brand hover:bg-brand/25"
                            >
                              <Wallet className="h-3 w-3" aria-hidden="true" />
                              Paper Trade
                            </Link>
                            <button
                              type="button"
                              disabled={!isAuthenticated}
                              onClick={() => void handleToggleWatchInstrument(inst)}
                              title={
                                isAuthenticated
                                  ? isWatched
                                    ? "Remove from active watchlist"
                                    : "Add to active watchlist"
                                  : "Sign in to save watchlists"
                              }
                              className={cn(
                                "inline-flex items-center gap-1 rounded-lg border px-2.5 py-1 text-[11px] font-semibold transition-colors disabled:cursor-not-allowed disabled:opacity-45",
                                isWatched
                                  ? "border-brand bg-brand/15 text-brand"
                                  : "border-line bg-surface-muted text-ink hover:bg-line/40",
                              )}
                            >
                              {isWatched ? (
                                <>
                                  <BookmarkCheck className="h-3.5 w-3.5" aria-hidden="true" />
                                  Saved
                                </>
                              ) : (
                                <>
                                  <BookmarkPlus className="h-3.5 w-3.5" aria-hidden="true" />
                                  Watch
                                </>
                              )}
                            </button>
                          </div>
                        </td>
                      </tr>
                    );
                  })}
                  {!overviewLoading && filteredEquities.length === 0 && (
                    <tr>
                      <td colSpan={7} className="py-6 text-center text-ink-muted">
                        No {marketMeta.name} instruments match your current filter.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </Card>
        </div>

        {/* Right Watchlist Column */}
        <div className="min-w-0 xl:col-span-4">
          <WatchlistPanel
            market={market}
            watchlists={watchlists}
            activeWatchlistId={activeWatchlistId}
            onSelectWatchlist={setActiveWatchlistId}
            selectedInstrumentId={selectedInstrument?.id ?? null}
            onSelectInstrument={setSelectedInstrument}
            onCreateWatchlist={handleCreateWatchlist}
            onRenameWatchlist={handleRenameWatchlist}
            onDeleteWatchlist={handleDeleteWatchlist}
            onRemoveItem={handleRemoveWatchlistItem}
            loading={watchlistLoading}
            error={watchlistError}
          />
        </div>
      </div>
      {/* Market-Scoped Stock Screener & Sector Breadth (M2.4) */}
      <MarketScreenerPanel market={market} />

      <ProviderHealthDrawer
        open={healthDrawerOpen}
        onClose={() => setHealthDrawerOpen(false)}
        providersStatus={providersStatus}
        loading={providersLoading}
        onRefresh={() => loadProvidersStatus()}
        wsConnectionState={marketStream.connectionState}
        transportMode={marketStream.transportMode}
        reconnectAttempt={marketStream.reconnectAttempt}
        lastHeartbeatAt={marketStream.lastHeartbeatAt}
        streamError={marketStream.error}
        selectedQuoteCached={Boolean(selectedLiveQuote?.provenance.is_cached)}
        selectedQuoteCacheAgeSeconds={selectedLiveQuote?.provenance.cache_age_seconds ?? null}
      />
    </div>
  );
}
