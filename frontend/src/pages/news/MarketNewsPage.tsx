import { useCallback, useEffect, useState } from "react";
import {
  Building2,
  Calendar,
  ExternalLink,
  Flame,
  Globe2,
  Newspaper,
  RefreshCw,
  Search,
  ShieldCheck,
} from "lucide-react";
import { Link, useSearchParams } from "react-router-dom";
import { buildStockWorkstationPath } from "@/config/routes";
import { useAuth } from "@/context/AuthContext";
import {
  fetchCorporateEvents,
  fetchMacroEvents,
  fetchMarketNews,
  triggerNewsRefresh,
} from "@/lib/api-client";
import { formatHistoricalDate } from "@/lib/formatters";
import type {
  CorporateEventItem,
  MacroEventItem,
  NewsFeedResponse,
  NewsMarketFilter,
} from "@/types/news";
import { Alert } from "@/components/ui/Alert";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";

type NewsTabKey = "wire" | "corporate" | "macro";

const CATEGORIES = [
  { key: "ALL", label: "All Categories" },
  { key: "TOP_STORIES", label: "Top Stories" },
  { key: "EXCHANGE_FILING", label: "Official Filings" },
  { key: "EARNINGS", label: "Earnings" },
  { key: "MACRO", label: "Macro & Policy" },
  { key: "SECTOR", label: "Sector" },
  { key: "CORPORATE_ACTION", label: "Corporate Actions" },
];

export function MarketNewsPage() {
  const { isAuthenticated } = useAuth();
  const [searchParams, setSearchParams] = useSearchParams();
  const initialSymbol = searchParams.get("symbol") ?? "";

  const [activeTab, setActiveTab] = useState<NewsTabKey>("wire");
  const [marketFilter, setMarketFilter] = useState<NewsMarketFilter>("ALL");
  const [category, setCategory] = useState("ALL");
  const [symbolFilter, setSymbolFilter] = useState(initialSymbol);
  const [searchQuery, setSearchQuery] = useState("");
  const [officialOnly, setOfficialOnly] = useState(false);
  const [watchlistOnly, setWatchlistOnly] = useState(false);

  const [feed, setFeed] = useState<NewsFeedResponse | null>(null);
  const [corpEvents, setCorpEvents] = useState<CorporateEventItem[]>([]);
  const [macroEvents, setMacroEvents] = useState<MacroEventItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(
    async (signal?: AbortSignal) => {
      setLoading(true);
      setError(null);
      try {
        const [newsData, corpData, macroData] = await Promise.all([
          fetchMarketNews(
            {
              market: marketFilter,
              category,
              symbol: symbolFilter || undefined,
              officialOnly,
              watchlistOnly: isAuthenticated && watchlistOnly,
              q: searchQuery || undefined,
            },
            signal,
          ),
          fetchCorporateEvents(
            {
              market: marketFilter === "IN" || marketFilter === "US" ? marketFilter : "ALL",
              symbol: symbolFilter || undefined,
              watchlistOnly: isAuthenticated && watchlistOnly,
            },
            signal,
          ),
          fetchMacroEvents(
            {
              region: marketFilter,
            },
            signal,
          ),
        ]);
        setFeed(newsData);
        setCorpEvents(corpData);
        setMacroEvents(macroData);
      } catch (err) {
        if ((err as Error).name !== "AbortError") {
          setError(err instanceof Error ? err.message : "Failed to load market news & events.");
        }
      } finally {
        setLoading(false);
      }
    },
    [marketFilter, category, symbolFilter, officialOnly, watchlistOnly, searchQuery, isAuthenticated],
  );

  useEffect(() => {
    const controller = new AbortController();
    void loadData(controller.signal);
    return () => controller.abort();
  }, [loadData]);

  const handleRefresh = async () => {
    setRefreshing(true);
    try {
      await triggerNewsRefresh();
      await loadData();
    } catch {
      // Non-owners receive 403; simply re-fetch current server feed cleanly
      await loadData();
    } finally {
      setRefreshing(false);
    }
  };

  const applySymbol = (sym: string) => {
    setSymbolFilter(sym);
    if (sym) {
      setSearchParams({ symbol: sym });
    } else {
      setSearchParams({});
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-2xl font-bold tracking-tight text-ink">
              Market News &amp; Events Intelligence
            </h1>
            <Badge variant={feed?.is_sample ? "warning" : "bull"}>
              {feed?.is_sample ? "SAMPLE NEWS ARCHIVE" : "ATTRIBUTED FEED"}
            </Badge>
          </div>
          <p className="mt-1 text-sm text-ink-muted">
            Attributed India (NSE/BSE), US (NYSE/NASDAQ) &amp; global financial headlines, official
            exchange filings, earnings dates, and macro releases.
          </p>
          {feed && (
            <p className="mt-1 font-mono text-[11px] text-ink-muted">
              Last refreshed:{" "}
              {feed.last_refreshed_at
                ? formatHistoricalDate(feed.last_refreshed_at)
                : "Seed baseline"}{" "}
              · Auto-refresh:{" "}
              {feed.auto_refresh_enabled
                ? `Every ${feed.refresh_interval_minutes}m`
                : "Manual / Sample Default"}
            </p>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="inline-flex rounded-lg border border-line bg-surface-muted p-0.5 text-xs">
            {(["ALL", "IN", "US", "GLOBAL"] as NewsMarketFilter[]).map((m) => (
              <button
                key={m}
                type="button"
                onClick={() => setMarketFilter(m)}
                className={`rounded-md px-3 py-1.5 font-semibold transition-colors ${
                  marketFilter === m
                    ? "bg-brand text-brand-foreground"
                    : "text-ink-muted hover:text-ink"
                }`}
              >
                {m === "ALL" ? "All Markets" : m === "IN" ? "India" : m === "US" ? "US" : "Global"}
              </button>
            ))}
          </div>
          <button
            type="button"
            onClick={() => void handleRefresh()}
            disabled={refreshing}
            className="inline-flex items-center rounded-lg border border-line bg-surface-muted px-3 py-1.5 text-xs font-semibold text-ink hover:border-brand/50 disabled:opacity-50"
          >
            <RefreshCw
              className={`mr-1.5 h-3.5 w-3.5 ${refreshing ? "animate-spin" : ""}`}
              aria-hidden="true"
            />
            Refresh Feed
          </button>
        </div>
      </div>

      {/* Primary Section Tabs */}
      <div className="flex flex-wrap gap-2 border-b border-line pb-2" role="tablist">
        {(
          [
            { key: "wire", label: `News & Filings (${feed?.total_count ?? 0})`, icon: Newspaper },
            {
              key: "corporate",
              label: `Earnings & Corporate Actions (${corpEvents.length})`,
              icon: Building2,
            },
            {
              key: "macro",
              label: `Macro Economic Calendar (${macroEvents.length})`,
              icon: Globe2,
            },
          ] as const
        ).map((tab) => {
          const Icon = tab.icon;
          const active = activeTab === tab.key;
          return (
            <button
              key={tab.key}
              type="button"
              role="tab"
              aria-selected={active}
              onClick={() => setActiveTab(tab.key)}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold transition-colors ${
                active
                  ? "bg-brand text-brand-foreground"
                  : "bg-surface-muted/60 text-ink-muted hover:text-ink"
              }`}
            >
              <Icon className="h-3.5 w-3.5" aria-hidden="true" />
              {tab.label}
            </button>
          );
        })}
      </div>

      {error && <Alert variant="error">{error}</Alert>}

      {/* TAB 1: NEWS WIRE & OFFICIAL FILINGS */}
      {activeTab === "wire" && (
        <div className="grid gap-5 lg:grid-cols-[260px_1fr_260px]">
          {/* Left Filter Rail */}
          <Card className="h-fit space-y-4">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-ink-muted">
              Wire Filters
            </h2>

            <div className="space-y-1">
              <label htmlFor="news-search" className="text-[11px] font-medium text-ink-muted">
                Keyword Search
              </label>
              <div className="relative">
                <Search
                  className="pointer-events-none absolute left-2.5 top-2.5 h-3.5 w-3.5 text-ink-muted"
                  aria-hidden="true"
                />
                <input
                  id="news-search"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Headline, RBI, FOMC, AAPL…"
                  className="w-full rounded-lg border border-line bg-canvas py-1.5 pl-8 pr-2.5 text-xs text-ink"
                />
              </div>
            </div>

            <div className="space-y-1">
              <label htmlFor="news-symbol" className="text-[11px] font-medium text-ink-muted">
                Stock Symbol
              </label>
              <div className="flex gap-1.5">
                <input
                  id="news-symbol"
                  value={symbolFilter}
                  onChange={(e) => applySymbol(e.target.value.toUpperCase())}
                  placeholder="e.g. RELIANCE, AAPL"
                  className="w-full rounded-lg border border-line bg-canvas px-2.5 py-1.5 font-mono text-xs text-ink"
                />
                {symbolFilter && (
                  <button
                    type="button"
                    onClick={() => applySymbol("")}
                    className="rounded-lg border border-line px-2 py-1 text-xs text-ink-muted hover:text-ink"
                  >
                    Clear
                  </button>
                )}
              </div>
            </div>

            <div className="space-y-1">
              <span className="text-[11px] font-medium text-ink-muted">Category</span>
              <div className="flex flex-wrap gap-1.5">
                {CATEGORIES.map((c) => (
                  <button
                    key={c.key}
                    type="button"
                    onClick={() => setCategory(c.key)}
                    className={`rounded-md border px-2 py-1 text-[11px] font-medium ${
                      category === c.key
                        ? "border-brand bg-brand/15 text-brand"
                        : "border-line text-ink-muted hover:text-ink"
                    }`}
                  >
                    {c.label}
                  </button>
                ))}
              </div>
            </div>

            <div className="space-y-2 border-t border-line pt-3 text-xs">
              <label className="flex cursor-pointer items-center gap-2 text-ink">
                <input
                  type="checkbox"
                  checked={officialOnly}
                  onChange={(e) => setOfficialOnly(e.target.checked)}
                />
                Official exchange &amp; central-bank filings only
              </label>
              <label className="flex cursor-pointer items-center gap-2 text-ink">
                <input
                  type="checkbox"
                  disabled={!isAuthenticated}
                  checked={isAuthenticated && watchlistOnly}
                  onChange={(e) => setWatchlistOnly(e.target.checked)}
                />
                <span className={!isAuthenticated ? "text-ink-muted" : ""}>
                  My Watchlists only {!isAuthenticated && "(sign in)"}
                </span>
              </label>
            </div>
          </Card>

          {/* Center Chronological Wire */}
          <div className="space-y-3">
            {loading && !feed ? (
              <Card className="h-44 animate-pulse bg-surface-muted/40">
                <span className="sr-only">Loading market news wire…</span>
              </Card>
            ) : !feed || feed.articles.length === 0 ? (
              <Card className="py-10 text-center text-xs text-ink-muted">
                No market news records match the active filters.
              </Card>
            ) : (
              feed.articles.map((art) => (
                <Card key={art.id} className="space-y-2.5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <Badge variant={art.is_official_filing ? "brand" : "neutral"}>
                        {art.is_official_filing ? "OFFICIAL FILING" : art.category.replace("_", " ")}
                      </Badge>
                      <Badge variant="neutral">{art.market}</Badge>
                      <Badge variant={art.is_sample ? "warning" : "bull"}>
                        {art.is_sample ? "SAMPLE" : "LIVE RSS"}
                      </Badge>
                    </div>
                    <span className="font-mono text-[11px] text-ink-muted">
                      {formatHistoricalDate(art.published_at)}
                    </span>
                  </div>

                  <h3 className="text-base font-semibold leading-snug text-ink">{art.headline}</h3>
                  {art.summary && (
                    <p className="text-xs leading-relaxed text-ink-muted">{art.summary}</p>
                  )}

                  {art.relevance_note && (
                    <p className="rounded-lg border border-line/70 bg-surface-muted/40 px-2.5 py-1.5 text-[11px] text-ink-muted">
                      <strong className="text-ink">Analytical context:</strong> {art.relevance_note}
                    </p>
                  )}

                  <div className="flex flex-wrap items-center justify-between gap-2 border-t border-line/60 pt-2.5">
                    <div className="flex flex-wrap items-center gap-1.5">
                      {art.related_symbols.map((sym) => (
                        <Link
                          key={sym}
                          to={buildStockWorkstationPath(sym, {
                            market: art.market === "IN" || art.market === "US" ? art.market : undefined,
                          })}
                          className="rounded-md border border-brand/30 bg-brand/10 px-2 py-0.5 font-mono text-[11px] font-semibold text-brand hover:bg-brand/20"
                        >
                          {sym}
                        </Link>
                      ))}
                    </div>
                    <div className="flex items-center gap-3 text-[11px] text-ink-muted">
                      <span>{art.publisher}</span>
                      <a
                        href={art.source_url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 font-semibold text-brand hover:underline"
                      >
                        Source <ExternalLink className="h-3 w-3" aria-hidden="true" />
                      </a>
                    </div>
                  </div>
                </Card>
              ))
            )}
          </div>

          {/* Right Context Rail: Trending Symbols & Upcoming Events */}
          <div className="space-y-4">
            <Card className="space-y-3">
              <div className="flex items-center gap-2">
                <Flame className="h-4 w-4 text-brand" aria-hidden="true" />
                <h2 className="text-xs font-semibold uppercase tracking-wider text-ink-muted">
                  Most Mentioned Symbols
                </h2>
              </div>
              {feed && feed.trending_symbols.length > 0 ? (
                <div className="space-y-1.5">
                  {feed.trending_symbols.map((item) => (
                    <button
                      key={`${item.market}-${item.symbol}`}
                      type="button"
                      onClick={() => applySymbol(item.symbol)}
                      className="flex w-full items-center justify-between rounded-lg border border-line bg-surface-muted/35 px-2.5 py-1.5 text-left text-xs hover:border-brand/50"
                    >
                      <span className="font-mono font-semibold text-ink">{item.symbol}</span>
                      <span className="text-[11px] text-ink-muted">
                        {item.market} · {item.mentions} {item.mentions === 1 ? "item" : "items"}
                      </span>
                    </button>
                  ))}
                </div>
              ) : (
                <p className="text-xs text-ink-muted">No symbol mentions yet.</p>
              )}
            </Card>

            <Card className="space-y-2.5">
              <div className="flex items-center gap-2">
                <Calendar className="h-4 w-4 text-brand" aria-hidden="true" />
                <h2 className="text-xs font-semibold uppercase tracking-wider text-ink-muted">
                  Next Corporate Events
                </h2>
              </div>
              {corpEvents.slice(0, 4).map((ev) => (
                <div
                  key={ev.id}
                  className="rounded-lg border border-line bg-surface-muted/30 p-2.5 text-xs"
                >
                  <div className="flex items-center justify-between">
                    <Link
                      to={buildStockWorkstationPath(ev.symbol, {
                        exchange: ev.exchange,
                        market: ev.market,
                      })}
                      className="font-mono font-bold text-brand hover:underline"
                    >
                      {ev.symbol}
                    </Link>
                    <span className="font-mono text-[10px] text-ink-muted">
                      {formatHistoricalDate(ev.event_date)}
                    </span>
                  </div>
                  <p className="mt-0.5 text-[11px] text-ink">{ev.title}</p>
                </div>
              ))}
            </Card>
          </div>
        </div>
      )}

      {/* TAB 2: EARNINGS & CORPORATE ACTIONS CALENDAR */}
      {activeTab === "corporate" && (
        <Card className="space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-ink">
              Earnings, Dividends, Splits &amp; Board Meetings Calendar
            </h2>
            <Badge variant="neutral">{corpEvents.length} events</Badge>
          </div>
          {corpEvents.length === 0 ? (
            <p className="text-xs text-ink-muted">No corporate events match the current filter.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full border-collapse text-left text-xs">
                <thead>
                  <tr className="border-b border-line text-[11px] text-ink-muted">
                    <th className="py-2 pr-3 font-semibold">Date</th>
                    <th className="px-2.5 py-2 font-semibold">Symbol</th>
                    <th className="px-2.5 py-2 font-semibold">Market</th>
                    <th className="px-2.5 py-2 font-semibold">Type</th>
                    <th className="px-2.5 py-2 font-semibold">Event</th>
                    <th className="pl-2.5 py-2 text-right font-semibold">Source</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line/60">
                  {corpEvents.map((ev) => (
                    <tr key={ev.id}>
                      <td className="py-2.5 pr-3 font-mono text-ink">
                        {formatHistoricalDate(ev.event_date)}
                      </td>
                      <td className="px-2.5 py-2.5 font-mono font-semibold">
                        <Link
                          to={buildStockWorkstationPath(ev.symbol, {
                            exchange: ev.exchange,
                            market: ev.market,
                          })}
                          className="text-brand hover:underline"
                        >
                          {ev.exchange}:{ev.symbol}
                        </Link>
                      </td>
                      <td className="px-2.5 py-2.5">{ev.market}</td>
                      <td className="px-2.5 py-2.5">
                        <Badge variant="brand">{ev.event_type}</Badge>
                      </td>
                      <td className="px-2.5 py-2.5">
                        <div className="font-semibold text-ink">{ev.title}</div>
                        {ev.details && <div className="text-[11px] text-ink-muted">{ev.details}</div>}
                      </td>
                      <td className="pl-2.5 py-2.5 text-right">
                        <Badge variant={ev.is_sample ? "warning" : "bull"}>
                          {ev.is_sample ? "SAMPLE" : ev.source}
                        </Badge>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      )}

      {/* TAB 3: MACRO ECONOMIC CALENDAR */}
      {activeTab === "macro" && (
        <Card className="space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-ink">
              India (RBI / CPI / GDP) &amp; US (FOMC / CPI / NFP) Macroeconomic Calendar
            </h2>
            <Badge variant="neutral">{macroEvents.length} releases</Badge>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-left text-xs">
              <thead>
                <tr className="border-b border-line text-[11px] text-ink-muted">
                  <th className="py-2 pr-3 font-semibold">Scheduled Date</th>
                  <th className="px-2.5 py-2 font-semibold">Region</th>
                  <th className="px-2.5 py-2 font-semibold">Event</th>
                  <th className="px-2.5 py-2 font-semibold">Importance</th>
                  <th className="px-2.5 py-2 text-right font-semibold">Previous</th>
                  <th className="px-2.5 py-2 text-right font-semibold">Consensus</th>
                  <th className="pl-2.5 py-2 text-right font-semibold">Actual</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line/60">
                {macroEvents.map((ev) => (
                  <tr key={ev.id}>
                    <td className="py-2.5 pr-3 font-mono text-ink">
                      {formatHistoricalDate(ev.scheduled_at)}
                    </td>
                    <td className="px-2.5 py-2.5">
                      <Badge variant="neutral">{ev.region}</Badge>
                    </td>
                    <td className="px-2.5 py-2.5 font-semibold text-ink">{ev.event_name}</td>
                    <td className="px-2.5 py-2.5">
                      <Badge
                        variant={
                          ev.importance === "HIGH"
                            ? "bear"
                            : ev.importance === "MEDIUM"
                              ? "warning"
                              : "neutral"
                        }
                      >
                        {ev.importance}
                      </Badge>
                    </td>
                    <td className="px-2.5 py-2.5 text-right font-mono text-ink-muted">
                      {ev.previous_value ?? "—"}
                    </td>
                    <td className="px-2.5 py-2.5 text-right font-mono text-ink-muted">
                      {ev.consensus_value ?? "—"}
                    </td>
                    <td className="pl-2.5 py-2.5 text-right font-mono font-semibold text-ink">
                      {ev.actual_value ?? "Pending"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      {/* Provenance & Licensing Disclosure */}
      <div className="flex items-start gap-2.5 rounded-xl border border-line bg-surface-muted/40 p-3.5 text-xs text-ink-muted">
        <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-brand" aria-hidden="true" />
        <p>
          {feed?.disclaimer ??
            "All market news, filings, and calendar items are strictly attributed to their stated source and timestamp. Educational research only — not personalized investment advice."}
        </p>
      </div>
    </div>
  );
}
