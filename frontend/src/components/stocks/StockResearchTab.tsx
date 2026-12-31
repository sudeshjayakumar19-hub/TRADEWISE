import { useEffect, useState } from "react";
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  BookOpenCheck,
  CheckCircle2,
  GitCompareArrows,
  RefreshCw,
  Scale,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { Link } from "react-router-dom";
import { buildStockWorkstationPath, ROUTES } from "@/config/routes";
import { compareStocks } from "@/lib/api-client";
import {
  formatCompactMonetary,
  formatCurrency,
  formatHistoricalDate,
} from "@/lib/formatters";
import type {
  StockCompareResponse,
  StockResearch,
  StockWorkstationOverview,
} from "@/types/stocks";
import { Alert } from "@/components/ui/Alert";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";

interface StockResearchTabProps {
  overview: StockWorkstationOverview;
  research: StockResearch | null;
  loading: boolean;
  error: string | null;
  onRetry: () => void;
  onNavigateTab?: (tab: "overview" | "fundamentals" | "financials" | "news") => void;
}

const DEFAULT_PEERS: Record<"IN" | "US", string[]> = {
  IN: ["RELIANCE", "TCS", "HDFCBANK", "INFY", "ICICIBANK", "LT", "SBIN"],
  US: ["AAPL", "MSFT", "NVDA", "AMZN", "JPM", "V"],
};

export function StockResearchTab({
  overview,
  research,
  loading,
  error,
  onRetry,
  onNavigateTab,
}: StockResearchTabProps) {
  const peerCandidates = DEFAULT_PEERS[overview.market].filter(
    (s) => s !== overview.symbol.toUpperCase(),
  );
  const [selectedPeers, setSelectedPeers] = useState<string[]>(() => peerCandidates.slice(0, 2));
  const [compareData, setCompareData] = useState<StockCompareResponse | null>(null);
  const [compareLoading, setCompareLoading] = useState(false);

  useEffect(() => {
    setSelectedPeers(
      DEFAULT_PEERS[overview.market]
        .filter((s) => s !== overview.symbol.toUpperCase())
        .slice(0, 2),
    );
  }, [overview.market, overview.symbol]);

  useEffect(() => {
    if (overview.asset_class !== "EQUITY" || selectedPeers.length === 0) {
      setCompareData(null);
      return;
    }
    const controller = new AbortController();
    setCompareLoading(true);
    compareStocks(
      [overview.symbol, ...selectedPeers.slice(0, 3)],
      overview.market,
      controller.signal,
    )
      .then((res) => {
        if (!controller.signal.aborted) setCompareData(res);
      })
      .catch(() => {
        if (!controller.signal.aborted) setCompareData(null);
      })
      .finally(() => {
        if (!controller.signal.aborted) setCompareLoading(false);
      });
    return () => controller.abort();
  }, [overview.asset_class, overview.market, overview.symbol, selectedPeers]);

  const togglePeer = (sym: string) => {
    setSelectedPeers((prev) => {
      if (prev.includes(sym)) {
        return prev.length > 1 ? prev.filter((p) => p !== sym) : prev;
      }
      if (prev.length >= 3) return [...prev.slice(1), sym];
      return [...prev, sym];
    });
  };

  if (loading && !research) {
    return (
      <div className="space-y-4">
        <Card className="h-28 animate-pulse bg-surface-muted/50">
          <span className="sr-only">Loading research synthesis…</span>
        </Card>
        <div className="grid gap-4 lg:grid-cols-2">
          <Card className="h-56 animate-pulse bg-surface-muted/50">
            <span className="sr-only">Loading strengths and risks…</span>
          </Card>
          <Card className="h-56 animate-pulse bg-surface-muted/50">
            <span className="sr-only">Loading technical context…</span>
          </Card>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="space-y-3">
        <Alert variant="error" title="Unable to Load Research Synthesis">
          <p className="text-xs">{error}</p>
        </Alert>
        <button
          type="button"
          onClick={onRetry}
          className="inline-flex items-center gap-1.5 rounded-lg border border-line bg-surface px-3.5 py-2 text-xs font-semibold text-ink hover:border-brand/50"
        >
          <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
          Retry Research
        </button>
      </div>
    );
  }

  if (!research) {
    return (
      <Card className="py-10 text-center text-sm text-ink-muted">
        Research synthesis is currently unavailable for {overview.exchange}:{overview.symbol}.
      </Card>
    );
  }

  const tech = research.technical_context;
  const val = research.valuation_context;

  return (
    <div className="space-y-5">
      {/* Mandatory Non-Advisory & Provenance Header */}
      <Alert
        variant={research.provenance.is_sample ? "warning" : "info"}
        title={`Data-Traceable Research Synthesis · ${research.citations_count} Verified Citations`}
      >
        <p className="text-xs">
          {research.disclaimer}{" "}
          <span className="font-mono text-ink">
            Market Data: {research.provenance.provider} ({research.provenance.data_mode})
          </span>
        </p>
      </Alert>

      {/* Business Overview & Cross-Section Navigation */}
      <Card className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <BookOpenCheck className="h-4 w-4 text-brand" aria-hidden="true" />
            <h2 className="text-sm font-semibold text-ink">Business Overview</h2>
          </div>
          {onNavigateTab && (
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <button
                type="button"
                onClick={() => onNavigateTab("fundamentals")}
                className="inline-flex items-center gap-1 text-brand hover:underline"
              >
                Fundamentals <ArrowRight className="h-3 w-3" aria-hidden="true" />
              </button>
              <button
                type="button"
                onClick={() => onNavigateTab("financials")}
                className="inline-flex items-center gap-1 text-brand hover:underline"
              >
                Statements <ArrowRight className="h-3 w-3" aria-hidden="true" />
              </button>
              <button
                type="button"
                onClick={() => onNavigateTab("overview")}
                className="inline-flex items-center gap-1 text-brand hover:underline"
              >
                Chart <ArrowRight className="h-3 w-3" aria-hidden="true" />
              </button>
            </div>
          )}
        </div>
        <p className="text-xs leading-relaxed text-ink-muted">
          {research.business_overview ??
            "Narrative business overview is not provided for this instrument type or active feed."}
        </p>
      </Card>

      {/* Cited Fundamental Strengths & Risk Watchpoints */}
      <div className="grid gap-4 lg:grid-cols-2">
        <Card className="space-y-3">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <CheckCircle2 className="h-4 w-4 text-bull" aria-hidden="true" />
              <h3 className="text-sm font-semibold text-ink">Data-Backed Strengths</h3>
            </div>
            <Badge variant="bull">{research.strengths.length} cited</Badge>
          </div>
          {research.strengths.length === 0 ? (
            <p className="text-xs text-ink-muted">
              No threshold-qualified fundamental strengths were triggered from available records.
            </p>
          ) : (
            <ul className="space-y-3">
              {research.strengths.map((item) => (
                <li
                  key={`${item.category}-${item.title}`}
                  className="space-y-1.5 rounded-xl border border-line bg-surface-muted/30 p-3"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold text-ink">{item.title}</span>
                    <Badge variant="neutral">{item.category}</Badge>
                  </div>
                  <p className="text-xs leading-relaxed text-ink-muted">{item.detail}</p>
                  <div className="flex flex-wrap items-center gap-2 text-[10px] font-mono text-ink-muted">
                    <span className="rounded bg-surface px-1.5 py-0.5 text-brand">
                      {item.citation.metric_key}: {item.citation.metric_value}
                    </span>
                    <span>
                      [{item.citation.source_label} · {item.citation.period_label ?? "Latest"} ·{" "}
                      {formatHistoricalDate(item.citation.as_of)}]
                    </span>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Card>

        <Card className="space-y-3">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <AlertTriangle className="h-4 w-4 text-amber-500" aria-hidden="true" />
              <h3 className="text-sm font-semibold text-ink">Key Risks &amp; Watchpoints</h3>
            </div>
            <Badge variant="warning">{research.risk_watchpoints.length} cited</Badge>
          </div>
          {research.risk_watchpoints.length === 0 ? (
            <p className="text-xs text-ink-muted">
              No automated risk threshold watchpoints fired for current metrics; review balance sheet
              leverage, cyclicality, and valuation context directly.
            </p>
          ) : (
            <ul className="space-y-3">
              {research.risk_watchpoints.map((item) => (
                <li
                  key={`${item.category}-${item.title}`}
                  className="space-y-1.5 rounded-xl border border-line bg-surface-muted/30 p-3"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold text-ink">{item.title}</span>
                    <Badge variant="warning">{item.category}</Badge>
                  </div>
                  <p className="text-xs leading-relaxed text-ink-muted">{item.detail}</p>
                  <div className="flex flex-wrap items-center gap-2 text-[10px] font-mono text-ink-muted">
                    <span className="rounded bg-surface px-1.5 py-0.5 text-amber-500">
                      {item.citation.metric_key}: {item.citation.metric_value}
                    </span>
                    <span>
                      [{item.citation.source_label} · {item.citation.period_label ?? "Latest"} ·{" "}
                      {formatHistoricalDate(item.citation.as_of)}]
                    </span>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>

      {/* Valuation & Technical Context */}
      <div className="grid gap-4 lg:grid-cols-2">
        <Card className="space-y-3">
          <div className="flex items-center gap-2">
            <Scale className="h-4 w-4 text-brand" aria-hidden="true" />
            <h3 className="text-sm font-semibold text-ink">Valuation Context</h3>
          </div>
          <dl className="grid grid-cols-3 gap-2.5 text-xs">
            <div className="rounded-lg border border-line bg-surface-muted/30 p-2.5">
              <dt className="text-ink-muted">P/E Ratio</dt>
              <dd className="mt-0.5 font-mono font-semibold tabular-nums text-ink">
                {val.current_pe ? `${Number(val.current_pe).toFixed(2)}x` : "N/A"}
              </dd>
            </div>
            <div className="rounded-lg border border-line bg-surface-muted/30 p-2.5">
              <dt className="text-ink-muted">P/B Ratio</dt>
              <dd className="mt-0.5 font-mono font-semibold tabular-nums text-ink">
                {val.current_pb ? `${Number(val.current_pb).toFixed(2)}x` : "N/A"}
              </dd>
            </div>
            <div className="rounded-lg border border-line bg-surface-muted/30 p-2.5">
              <dt className="text-ink-muted">Div Yield</dt>
              <dd className="mt-0.5 font-mono font-semibold tabular-nums text-ink">
                {val.current_dividend_yield_pct
                  ? `${Number(val.current_dividend_yield_pct).toFixed(2)}%`
                  : "N/A"}
              </dd>
            </div>
          </dl>
          <p className="text-xs leading-relaxed text-ink-muted">{val.summary_note}</p>
        </Card>

        <Card className="space-y-3">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Activity className="h-4 w-4 text-brand" aria-hidden="true" />
              <h3 className="text-sm font-semibold text-ink">
                Technical Indicators Context (Non-Advisory)
              </h3>
            </div>
            <Badge variant="neutral">{tech.rsi_zone}</Badge>
          </div>
          <dl className="grid grid-cols-2 gap-2.5 text-xs sm:grid-cols-3">
            <div className="rounded-lg border border-line bg-surface-muted/30 p-2.5">
              <dt className="text-ink-muted">SMA (20)</dt>
              <dd className="mt-0.5 font-mono font-semibold tabular-nums text-ink">
                {formatCurrency(tech.sma_20, overview.currency)}
              </dd>
            </div>
            <div className="rounded-lg border border-line bg-surface-muted/30 p-2.5">
              <dt className="text-ink-muted">RSI (14)</dt>
              <dd className="mt-0.5 font-mono font-semibold tabular-nums text-ink">
                {tech.rsi_14 ?? "N/A"}
              </dd>
            </div>
            <div className="rounded-lg border border-line bg-surface-muted/30 p-2.5">
              <dt className="text-ink-muted">ATR (14)</dt>
              <dd className="mt-0.5 font-mono font-semibold tabular-nums text-ink">
                {tech.atr_14 ? `${tech.atr_14} (${tech.atr_pct_of_price ?? "—"}%)` : "N/A"}
              </dd>
            </div>
          </dl>
          <ul className="space-y-1 text-xs text-ink-muted">
            {tech.summary_notes.map((note) => (
              <li key={note}>• {note}</li>
            ))}
          </ul>
        </Card>
      </div>

      {/* Same-Market Peer Stock Comparison Workflow */}
      {overview.asset_class === "EQUITY" && (
        <Card className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <GitCompareArrows className="h-4 w-4 text-brand" aria-hidden="true" />
              <h3 className="text-sm font-semibold text-ink">
                Same-Market Peer Comparison ({overview.market} · {overview.currency})
              </h3>
            </div>
            <div className="flex flex-wrap items-center gap-1.5">
              {peerCandidates.map((sym) => {
                const active = selectedPeers.includes(sym);
                return (
                  <button
                    key={sym}
                    type="button"
                    onClick={() => togglePeer(sym)}
                    className={`rounded-full border px-2.5 py-0.5 font-mono text-[11px] font-semibold transition-colors ${
                      active
                        ? "border-brand bg-brand/15 text-brand"
                        : "border-line bg-surface-muted/40 text-ink-muted hover:text-ink"
                    }`}
                  >
                    {sym}
                  </button>
                );
              })}
            </div>
          </div>

          {compareLoading && !compareData ? (
            <p className="text-xs text-ink-muted">Loading same-market peer comparison…</p>
          ) : compareData && compareData.items.length > 0 ? (
            <div className="overflow-x-auto">
              <table className="w-full border-collapse text-left text-xs">
                <thead>
                  <tr className="border-b border-line text-[11px] text-ink-muted">
                    <th className="py-2 pr-3 font-semibold text-ink">Stock</th>
                    <th className="px-2.5 py-2 text-right font-semibold">Price</th>
                    <th className="px-2.5 py-2 text-right font-semibold">Market Cap</th>
                    <th className="px-2.5 py-2 text-right font-semibold">P/E</th>
                    <th className="px-2.5 py-2 text-right font-semibold">ROE %</th>
                    <th className="px-2.5 py-2 text-right font-semibold">Rev YoY %</th>
                    <th className="px-2.5 py-2 text-right font-semibold">Net Margin %</th>
                    <th className="pl-2.5 py-2 text-right font-semibold">D/E</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line/60 font-mono tabular-nums">
                  {compareData.items.map((item) => (
                    <tr key={item.instrument_id} className="hover:bg-surface-muted/30">
                      <td className="py-2 pr-3 font-sans">
                        <Link
                          to={buildStockWorkstationPath(item.symbol, {
                            exchange: item.exchange,
                            market: item.market,
                          })}
                          className="font-semibold text-brand hover:underline"
                        >
                          {item.symbol}
                        </Link>
                        <div className="text-[10px] text-ink-muted">{item.sector ?? "Equity"}</div>
                      </td>
                      <td className="px-2.5 py-2 text-right">
                        {formatCurrency(item.latest_close, item.currency)}
                      </td>
                      <td className="px-2.5 py-2 text-right">
                        {formatCompactMonetary(item.market_cap, item.currency)}
                      </td>
                      <td className="px-2.5 py-2 text-right">
                        {item.pe_ratio ? `${Number(item.pe_ratio).toFixed(1)}x` : "N/A"}
                      </td>
                      <td className="px-2.5 py-2 text-right">
                        {item.roe_pct ? `${Number(item.roe_pct).toFixed(1)}%` : "N/A"}
                      </td>
                      <td className="px-2.5 py-2 text-right">
                        {item.revenue_growth_yoy_pct
                          ? `${Number(item.revenue_growth_yoy_pct).toFixed(1)}%`
                          : "N/A"}
                      </td>
                      <td className="px-2.5 py-2 text-right">
                        {item.net_margin_pct ? `${Number(item.net_margin_pct).toFixed(1)}%` : "N/A"}
                      </td>
                      <td className="pl-2.5 py-2 text-right">
                        {item.debt_to_equity ? `${Number(item.debt_to_equity).toFixed(2)}x` : "N/A"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <p className="text-xs text-ink-muted">Select peer symbols to compare metrics.</p>
          )}
        </Card>
      )}

      {/* Grounded AI Research Readiness Card */}
      <Card className="flex flex-wrap items-center justify-between gap-3 border-brand/30 bg-brand/5">
        <div className="flex items-start gap-2.5">
          <Sparkles className="mt-0.5 h-4 w-4 shrink-0 text-brand" aria-hidden="true" />
          <div className="space-y-0.5">
            <p className="text-xs font-semibold text-ink">
              Grounded AI Research Context Ready ({overview.exchange}:{overview.symbol})
            </p>
            <p className="text-[11px] text-ink-muted">
              Verified OHLCV, technicals, fundamentals, and filing citations are structured into the
              typed AI context packet for the Phase 6 AI Research Studio.
            </p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <span className="inline-flex items-center gap-1 rounded-full border border-brand/30 bg-surface px-2.5 py-1 text-[10px] font-semibold text-brand">
            <ShieldCheck className="h-3 w-3" aria-hidden="true" />
            Citation-Locked
          </span>
          <Link
            to={`${ROUTES.RESEARCH}?symbol=${encodeURIComponent(overview.symbol)}&market=${encodeURIComponent(overview.market)}`}
            className="inline-flex items-center gap-1 rounded-lg bg-brand px-3 py-1.5 text-xs font-semibold text-brand-foreground hover:opacity-90"
          >
            <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
            Open in AI Research Studio
          </Link>
        </div>
      </Card>
    </div>
  );
}
