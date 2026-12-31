import { useCallback, useEffect, useState } from "react";
import {
  Activity,
  AlertTriangle,
  BookmarkCheck,
  BookOpen,
  Calculator,
  FileDown,
  GitCompare,
  Globe2,
  GraduationCap,
  MessageSquare,
  Send,
  ShieldCheck,
  Sparkles,
  Trash2,
} from "lucide-react";
import { Link, useSearchParams } from "react-router-dom";
import type { MarketCode } from "@/config/markets";
import { buildStockWorkstationPath, ROUTES } from "@/config/routes";
import {
  deleteAIBrief,
  exportAIBriefToJournal,
  fetchAIMarketIntelligence,
  fetchAIPeerCompare,
  fetchAIPersonalCoach,
  fetchAISavedBriefs,
  fetchAIStockAnalysis,
  fetchAIStudioStatus,
  saveAIBrief,
  sendAIChatPrompt,
} from "@/lib/api-client";
import { formatCurrency, formatHistoricalDate } from "@/lib/formatters";
import type {
  AIMarketIntelligence,
  AIMessage,
  AIPeerCompare,
  AIPersonalCoach,
  AISavedBrief,
  AIStockAnalysis,
  AIStudioStatus,
} from "@/types/ai";
import { Alert } from "@/components/ui/Alert";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";

type StudioTab = "stock" | "market" | "compare" | "coach" | "chat" | "briefs";

export function AIResearchStudioPage() {
  const [searchParams] = useSearchParams();
  const initialMarket: MarketCode = searchParams.get("market")?.toUpperCase() === "US" ? "US" : "IN";
  const initialSymbol =
    searchParams.get("symbol")?.toUpperCase() ?? (initialMarket === "IN" ? "RELIANCE" : "AAPL");

  const [tab, setTab] = useState<StudioTab>("stock");
  const [market, setMarket] = useState<MarketCode>(initialMarket);
  const [symbol, setSymbol] = useState(initialSymbol);
  const [compareInput, setCompareInput] = useState(
    initialMarket === "IN" ? "RELIANCE,TCS,INFY" : "AAPL,MSFT,NVDA",
  );

  const [statusInfo, setStatusInfo] = useState<AIStudioStatus | null>(null);
  const [analysis, setAnalysis] = useState<AIStockAnalysis | null>(null);
  const [marketIntel, setMarketIntel] = useState<AIMarketIntelligence | null>(null);
  const [peerComp, setPeerComp] = useState<AIPeerCompare | null>(null);
  const [coach, setCoach] = useState<AIPersonalCoach | null>(null);
  const [briefs, setBriefs] = useState<AISavedBrief[]>([]);

  const [chatPrompt, setChatPrompt] = useState("");
  const [chatSessionId, setChatSessionId] = useState<string | null>(null);
  const [chatMessages, setChatMessages] = useState<AIMessage[]>([]);

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const loadHeaderAndBriefs = useCallback(async () => {
    try {
      const [st, br] = await Promise.all([fetchAIStudioStatus(), fetchAISavedBriefs()]);
      setStatusInfo(st);
      setBriefs(br);
    } catch {
      // Non-fatal
    }
  }, []);

  const runStockAnalysis = useCallback(
    async (sym: string, mkt: MarketCode) => {
      setLoading(true);
      setError(null);
      try {
        const res = await fetchAIStockAnalysis(sym, mkt);
        setAnalysis(res);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to generate stock analysis.");
      } finally {
        setLoading(false);
      }
    },
    [],
  );

  const runMarketIntel = useCallback(async (mkt: MarketCode) => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchAIMarketIntelligence(mkt);
      setMarketIntel(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load market intelligence.");
    } finally {
      setLoading(false);
    }
  }, []);

  const runPeerCompare = useCallback(async (raw: string, mkt: MarketCode) => {
    const syms = raw
      .split(",")
      .map((s) => s.trim().toUpperCase())
      .filter(Boolean);
    if (syms.length < 2) {
      setError("Enter 2 to 4 comma-separated symbols in the selected market.");
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const res = await fetchAIPeerCompare(syms, mkt);
      setPeerComp(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Peer comparison failed.");
    } finally {
      setLoading(false);
    }
  }, []);

  const runCoach = useCallback(async (mkt: MarketCode) => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchAIPersonalCoach(mkt);
      setCoach(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load personal coach review.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadHeaderAndBriefs();
    void runStockAnalysis(initialSymbol, initialMarket);
  }, [loadHeaderAndBriefs, runStockAnalysis, initialSymbol, initialMarket]);

  const handleMarketSwitch = (nextMarket: MarketCode) => {
    setMarket(nextMarket);
    const defaultSym = nextMarket === "IN" ? "RELIANCE" : "AAPL";
    setSymbol(defaultSym);
    setCompareInput(nextMarket === "IN" ? "RELIANCE,TCS,INFY" : "AAPL,MSFT,NVDA");
    if (tab === "stock") void runStockAnalysis(defaultSym, nextMarket);
    if (tab === "market") void runMarketIntel(nextMarket);
    if (tab === "coach") void runCoach(nextMarket);
  };

  const handleSaveCurrentAnalysis = async () => {
    if (!analysis) return;
    setNotice(null);
    try {
      await saveAIBrief({
        brief_type: "STOCK_ANALYSIS",
        market: analysis.market,
        symbol: analysis.symbol,
        title: `${analysis.exchange}:${analysis.symbol} AI Grounded Research Brief`,
        summary: analysis.interpretations.join(" "),
        payload: { data_mode: analysis.data_mode, scenarios: analysis.scenarios.length },
      });
      setNotice(`Saved brief for ${analysis.symbol} to your private Research Briefs library.`);
      await loadHeaderAndBriefs();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save brief.");
    }
  };

  const handleExportBrief = async (briefId: string) => {
    setNotice(null);
    try {
      await exportAIBriefToJournal(briefId);
      setNotice("Exported brief into your Trading Journal as a manual research note.");
      await loadHeaderAndBriefs();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Export failed.");
    }
  };

  const handleSendChat = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!chatPrompt.trim()) return;
    setLoading(true);
    setError(null);
    try {
      const res = await sendAIChatPrompt({
        prompt: chatPrompt.trim(),
        session_id: chatSessionId,
        context_symbol: symbol.trim().toUpperCase() || null,
        context_market: market,
      });
      setChatSessionId(res.session_id);
      setChatMessages((prev) => [...prev, res.user_message, res.assistant_message]);
      setChatPrompt("");
      await loadHeaderAndBriefs();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Chat request failed.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Studio Header */}
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-2xl font-bold tracking-tight text-ink">AI Research Studio</h1>
            <Badge variant="brand">
              {statusInfo?.external_llm_configured
                ? `External LLM: ${statusInfo.active_provider}`
                : "Grounded Analytical Engine"}
            </Badge>
            <Badge variant={statusInfo?.data_license_mode === "sample" ? "warning" : "bull"}>
              {statusInfo?.data_license_mode === "sample" ? "SAMPLE DATA MODE" : "LIVE/PERSONAL MODE"}
            </Badge>
          </div>
          <p className="mt-1 text-sm text-ink-muted">
            Evidence-backed stock deep-dives, anomaly detection, multi-scenario planning, market
            regime intelligence, and personal Trading Journal coaching.
          </p>
          {statusInfo && (
            <p className="mt-1 font-mono text-[11px] text-ink-muted">
              Model: {statusInfo.active_model} · Daily AI Chat Quota: {statusInfo.daily_requests_used}/
              {statusInfo.daily_request_limit}
            </p>
          )}
        </div>

        <div className="inline-flex rounded-lg border border-line bg-surface-muted p-0.5 text-xs">
          {(["IN", "US"] as MarketCode[]).map((m) => (
            <button
              key={m}
              type="button"
              onClick={() => handleMarketSwitch(m)}
              className={`rounded-md px-3 py-1.5 font-semibold ${
                market === m ? "bg-brand text-brand-foreground" : "text-ink-muted hover:text-ink"
              }`}
            >
              {m === "IN" ? "India (INR ₹)" : "US (USD $)"}
            </button>
          ))}
        </div>
      </div>

      {/* Studio Mode Tabs */}
      <div className="flex flex-wrap gap-2 border-b border-line pb-2" role="tablist">
        {(
          [
            { key: "stock", label: "Stock Deep-Dive", icon: Sparkles },
            { key: "market", label: "Market Regime & Anomalies", icon: Globe2 },
            { key: "compare", label: "Peer Comparison", icon: GitCompare },
            { key: "coach", label: "Personal Trading Coach", icon: GraduationCap },
            { key: "chat", label: "Grounded Q&A Chat", icon: MessageSquare },
            { key: "briefs", label: `Saved Briefs (${briefs.length})`, icon: BookmarkCheck },
          ] as const
        ).map((t) => {
          const Icon = t.icon;
          return (
            <button
              key={t.key}
              type="button"
              role="tab"
              aria-selected={tab === t.key}
              onClick={() => {
                setTab(t.key);
                if (t.key === "market" && !marketIntel) void runMarketIntel(market);
                if (t.key === "compare" && !peerComp) void runPeerCompare(compareInput, market);
                if (t.key === "coach" && !coach) void runCoach(market);
              }}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-2 text-xs font-semibold ${
                tab === t.key
                  ? "bg-brand text-brand-foreground"
                  : "bg-surface-muted/60 text-ink-muted hover:text-ink"
              }`}
            >
              <Icon className="h-3.5 w-3.5" aria-hidden="true" />
              {t.label}
            </button>
          );
        })}
      </div>

      {error && <Alert variant="error">{error}</Alert>}
      {notice && <Alert variant="success">{notice}</Alert>}

      {/* TAB 1: STOCK DEEP-DIVE */}
      {tab === "stock" && (
        <div className="space-y-5">
          <Card className="flex flex-wrap items-end justify-between gap-3">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                void runStockAnalysis(symbol, market);
              }}
              className="flex flex-wrap items-end gap-2 text-xs"
            >
              <label className="space-y-1">
                <span className="font-medium text-ink-muted">Stock Symbol ({market})</span>
                <input
                  value={symbol}
                  onChange={(e) => setSymbol(e.target.value.toUpperCase())}
                  placeholder={market === "IN" ? "RELIANCE, TCS, HDFCBANK" : "AAPL, MSFT, NVDA"}
                  className="w-48 rounded-lg border border-line bg-canvas px-3 py-2 font-mono text-ink"
                />
              </label>
              <button
                type="submit"
                disabled={loading}
                className="rounded-lg bg-brand px-4 py-2 font-semibold text-brand-foreground hover:opacity-90 disabled:opacity-50"
              >
                {loading ? "Analyzing…" : "Analyze Stock"}
              </button>
            </form>

            {analysis && (
              <div className="flex flex-wrap items-center gap-2">
                <Link
                  to={buildStockWorkstationPath(analysis.symbol, {
                    exchange: analysis.exchange,
                    market: analysis.market,
                  })}
                  className="rounded-lg border border-line bg-surface-muted px-3 py-1.5 text-xs font-semibold text-ink hover:border-brand/50"
                >
                  Open Workstation
                </Link>
                <button
                  type="button"
                  onClick={() => void handleSaveCurrentAnalysis()}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-brand/40 bg-brand/10 px-3 py-1.5 text-xs font-semibold text-brand hover:bg-brand/20"
                >
                  <BookmarkCheck className="h-3.5 w-3.5" aria-hidden="true" />
                  Save Research Brief
                </button>
              </div>
            )}
          </Card>

          {analysis && (
            <>
              {/* 4-Tier Provenance Grid: Verified Facts & Calculated Values */}
              <div className="grid gap-5 lg:grid-cols-2">
                <Card className="space-y-3">
                  <div className="flex items-center justify-between">
                    <h2 className="text-sm font-semibold text-ink">
                      1. Verified Source Facts ({analysis.exchange}:{analysis.symbol})
                    </h2>
                    <Badge variant={analysis.is_sample_data ? "warning" : "bull"}>
                      {analysis.data_mode}
                    </Badge>
                  </div>
                  <div className="space-y-2 text-xs">
                    {analysis.verified_facts.map((f) => (
                      <div
                        key={f.metric_key}
                        className="flex items-center justify-between rounded-lg border border-line bg-surface-muted/35 px-3 py-2"
                      >
                        <div>
                          <div className="font-semibold text-ink">{f.label}</div>
                          <div className="text-[10px] text-ink-muted">Source: {f.source}</div>
                        </div>
                        <span className="font-mono font-bold text-ink">{f.value}</span>
                      </div>
                    ))}
                  </div>
                </Card>

                <Card className="space-y-3">
                  <h2 className="text-sm font-semibold text-ink">
                    2. Calculated Platform Values &amp; Quality Radar
                  </h2>
                  <div className="grid grid-cols-2 gap-2 text-xs">
                    {analysis.calculated_values.map((c) => (
                      <div
                        key={c.metric_key}
                        className="rounded-lg border border-line bg-surface-muted/35 p-2.5"
                      >
                        <div className="text-[10px] text-ink-muted">{c.label}</div>
                        <div className="mt-0.5 font-mono font-bold text-ink">{c.value}</div>
                      </div>
                    ))}
                  </div>
                  <div className="space-y-2 pt-1 text-xs">
                    {analysis.quality_radar.map((dim) => (
                      <div key={dim.dimension} className="space-y-1">
                        <div className="flex items-center justify-between">
                          <span className="font-medium text-ink">{dim.dimension}</span>
                          <span className="font-mono text-[11px] text-ink-muted">
                            {dim.status === "INSUFFICIENT_DATA" ? "N/A" : `${dim.score_100}/100`} ·{" "}
                            {dim.rationale}
                          </span>
                        </div>
                        <div className="h-1.5 overflow-hidden rounded-full bg-surface-muted">
                          <div
                            className={`h-full rounded-full ${
                              dim.status === "STRONG"
                                ? "bg-bull"
                                : dim.status === "MODERATE"
                                  ? "bg-brand"
                                  : "bg-amber-500"
                            }`}
                            style={{ width: `${dim.score_100}%` }}
                          />
                        </div>
                      </div>
                    ))}
                  </div>
                </Card>
              </div>

              {/* 3. Scenarios (Bullish / Neutral / Bearish) */}
              <div className="space-y-3">
                <h2 className="text-sm font-semibold text-ink">
                  3. Analytical Scenarios (Bullish / Neutral / Bearish with Invalidation Levels)
                </h2>
                <div className="grid gap-4 lg:grid-cols-3">
                  {analysis.scenarios.map((sc) => (
                    <Card key={sc.stance} className="space-y-2.5 text-xs">
                      <div className="flex items-center justify-between">
                        <Badge
                          variant={
                            sc.stance === "BULLISH"
                              ? "bull"
                              : sc.stance === "BEARISH"
                                ? "bear"
                                : "neutral"
                          }
                        >
                          {sc.stance} SCENARIO
                        </Badge>
                        {sc.illustrative_rr_ratio && (
                          <span className="font-mono font-semibold text-brand">
                            Est. R:R {sc.illustrative_rr_ratio}x
                          </span>
                        )}
                      </div>
                      <h3 className="text-sm font-bold text-ink">{sc.title}</h3>
                      <p className="leading-relaxed text-ink-muted">{sc.thesis}</p>
                      <dl className="space-y-1 rounded-lg border border-line bg-surface-muted/30 p-2.5 font-mono text-[11px]">
                        <div>
                          <dt className="inline text-ink-muted">Entry Ref: </dt>
                          <dd className="inline text-ink">{sc.reference_entry_zone}</dd>
                        </div>
                        <div>
                          <dt className="inline text-ink-muted">Target Ref: </dt>
                          <dd className="inline text-ink">{sc.reference_target_zone}</dd>
                        </div>
                        <div>
                          <dt className="inline text-ink-muted">Stop Ref: </dt>
                          <dd className="inline text-ink">{sc.reference_stop_loss}</dd>
                        </div>
                      </dl>
                      <p className="text-[11px] text-amber-500">
                        <strong>Invalidation:</strong> {sc.invalidation_condition}
                      </p>
                      <p className="text-[10px] text-ink-muted">{sc.uncertainty_note}</p>
                    </Card>
                  ))}
                </div>
              </div>

              {/* 4. Interpretations + Illustrative Position Sizing Bridge + Anomalies */}
              <div className="grid gap-5 lg:grid-cols-2">
                <Card className="space-y-3 text-xs">
                  <h2 className="text-sm font-semibold text-ink">
                    4. Grounded Analytical Interpretations &amp; Anomalies
                  </h2>
                  <ul className="list-disc space-y-1.5 pl-4 text-ink-muted">
                    {analysis.interpretations.map((line, idx) => (
                      <li key={idx}>{line}</li>
                    ))}
                  </ul>
                  {analysis.anomalies.length > 0 && (
                    <div className="space-y-2 border-t border-line pt-2.5">
                      <p className="flex items-center gap-1.5 font-semibold text-amber-500">
                        <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />
                        Price &amp; Volume Anomalies Detected
                      </p>
                      {analysis.anomalies.map((an, i) => (
                        <div
                          key={i}
                          className="rounded-lg border border-amber-500/30 bg-amber-500/10 p-2 text-[11px] text-ink"
                        >
                          <strong>{an.anomaly_type.replaceAll("_", " ")}</strong> (z={an.z_score},{" "}
                          {an.observed_date}): {an.description}
                        </div>
                      ))}
                    </div>
                  )}
                </Card>

                {analysis.position_sizing_bridge && (
                  <Card className="space-y-3 text-xs">
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-2">
                        <Calculator className="h-4 w-4 text-brand" aria-hidden="true" />
                        <h2 className="text-sm font-semibold text-ink">
                          Illustrative Position Sizing Bridge
                        </h2>
                      </div>
                      <Link
                        to={`${ROUTES.RISK_CALCULATOR}?market=${analysis.market}&symbol=${analysis.symbol}&entry=${analysis.position_sizing_bridge.entry_price}`}
                        className="font-semibold text-brand hover:underline"
                      >
                        Open Risk Calculator →
                      </Link>
                    </div>
                    <div className="grid grid-cols-2 gap-2 font-mono">
                      <div className="rounded-lg border border-line bg-surface-muted/35 p-2.5">
                        <div className="text-[10px] text-ink-muted">Assumed Capital</div>
                        <div className="font-bold text-ink">
                          {formatCurrency(
                            analysis.position_sizing_bridge.assumed_capital,
                            analysis.position_sizing_bridge.currency,
                          )}
                        </div>
                      </div>
                      <div className="rounded-lg border border-line bg-surface-muted/35 p-2.5">
                        <div className="text-[10px] text-ink-muted">
                          Max Risk ({analysis.position_sizing_bridge.risk_pct}%)
                        </div>
                        <div className="font-bold text-ink">
                          {formatCurrency(
                            analysis.position_sizing_bridge.max_monetary_risk,
                            analysis.position_sizing_bridge.currency,
                          )}
                        </div>
                      </div>
                      <div className="rounded-lg border border-line bg-surface-muted/35 p-2.5">
                        <div className="text-[10px] text-ink-muted">Suggested Whole Shares</div>
                        <div className="font-bold text-brand">
                          {analysis.position_sizing_bridge.suggested_whole_shares} shares
                        </div>
                      </div>
                      <div className="rounded-lg border border-line bg-surface-muted/35 p-2.5">
                        <div className="text-[10px] text-ink-muted">Illustrative R:R</div>
                        <div className="font-bold text-ink">
                          {analysis.position_sizing_bridge.risk_reward_ratio ?? "—"}x
                        </div>
                      </div>
                    </div>
                    <p className="text-[11px] text-ink-muted">
                      {analysis.position_sizing_bridge.disclaimer}
                    </p>
                  </Card>
                )}
              </div>

              <div className="flex items-start gap-2 rounded-xl border border-line bg-surface-muted/40 p-3 text-xs text-ink-muted">
                <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-brand" aria-hidden="true" />
                <div className="space-y-1">
                  <p>{analysis.non_advisory_disclaimer}</p>
                  {analysis.limitations.map((lim, i) => (
                    <p key={i} className="text-[11px]">
                      • {lim}
                    </p>
                  ))}
                </div>
              </div>
            </>
          )}
        </div>
      )}

      {/* TAB 2: MARKET REGIME, ANOMALIES & OPPORTUNITIES */}
      {tab === "market" && marketIntel && (
        <div className="space-y-5 text-xs">
          <div className="grid gap-4 lg:grid-cols-3">
            <Card className="space-y-2">
              <div className="flex items-center justify-between">
                <span className="font-semibold text-ink-muted">
                  {marketIntel.benchmark_symbol} Market Regime
                </span>
                <Badge variant="brand">{marketIntel.market_regime.replace("_", " ")}</Badge>
              </div>
              <p className="text-sm font-semibold text-ink">{marketIntel.regime_explanation}</p>
            </Card>
            <Card className="space-y-1.5">
              <span className="font-semibold text-ink-muted">Sector Leaders</span>
              {marketIntel.sector_leaders.map((s) => (
                <div key={s} className="font-mono text-bull">
                  ▲ {s}
                </div>
              ))}
            </Card>
            <Card className="space-y-1.5">
              <span className="font-semibold text-ink-muted">Sector Laggards</span>
              {marketIntel.sector_laggards.map((s) => (
                <div key={s} className="font-mono text-bear">
                  ▼ {s}
                </div>
              ))}
            </Card>
          </div>

          <Card className="space-y-3">
            <div className="flex items-center gap-2">
              <Activity className="h-4 w-4 text-brand" aria-hidden="true" />
              <h2 className="text-sm font-semibold text-ink">
                Quantitative Research Watchlist Matches ({marketIntel.currency})
              </h2>
            </div>
            <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-3">
              {marketIntel.quantitative_watchlist_ideas.map((idea) => (
                <div
                  key={idea.symbol}
                  className="rounded-xl border border-line bg-surface-muted/35 p-3 space-y-1.5"
                >
                  <div className="flex items-center justify-between">
                    <Link
                      to={buildStockWorkstationPath(idea.symbol, {
                        exchange: idea.exchange,
                        market: marketIntel.market,
                      })}
                      className="font-mono font-bold text-brand hover:underline"
                    >
                      {idea.exchange}:{idea.symbol}
                    </Link>
                    <span className="font-mono text-ink">
                      {formatCurrency(idea.latest_close, marketIntel.currency)}
                    </span>
                  </div>
                  <div className="flex flex-wrap gap-1">
                    {idea.criteria_matched.map((c) => (
                      <Badge key={c} variant="neutral">
                        {c}
                      </Badge>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          </Card>
        </div>
      )}

      {/* TAB 3: PEER COMPARISON */}
      {tab === "compare" && (
        <div className="space-y-4 text-xs">
          <Card>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                void runPeerCompare(compareInput, market);
              }}
              className="flex flex-wrap items-end gap-2"
            >
              <label className="flex-1 space-y-1">
                <span className="font-medium text-ink-muted">
                  Compare 2–4 {market} Symbols (comma-separated)
                </span>
                <input
                  value={compareInput}
                  onChange={(e) => setCompareInput(e.target.value.toUpperCase())}
                  className="w-full rounded-lg border border-line bg-canvas px-3 py-2 font-mono text-ink"
                />
              </label>
              <button
                type="submit"
                disabled={loading}
                className="rounded-lg bg-brand px-4 py-2 font-semibold text-brand-foreground"
              >
                Compare Peers
              </button>
            </form>
          </Card>

          {peerComp && (
            <Card className="space-y-3">
              <h2 className="text-sm font-semibold text-ink">
                Same-Market Peer Synthesis ({peerComp.market} · {peerComp.currency})
              </h2>
              <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
                {Object.entries(peerComp.leaders).map(([k, v]) => (
                  <div key={k} className="rounded-lg border border-line bg-surface-muted/35 p-2.5">
                    <div className="text-[10px] text-ink-muted">{k}</div>
                    <div className="mt-0.5 font-mono font-bold text-brand">{v}</div>
                  </div>
                ))}
              </div>
              <div className="space-y-1.5">
                {peerComp.verified_facts.map((f) => (
                  <div
                    key={f.metric_key}
                    className="flex flex-wrap justify-between rounded-lg border border-line px-3 py-2 font-mono"
                  >
                    <span className="font-semibold text-ink">{f.label}</span>
                    <span className="text-ink-muted">{f.value}</span>
                  </div>
                ))}
              </div>
            </Card>
          )}
        </div>
      )}

      {/* TAB 4: PERSONAL TRADING COACH */}
      {tab === "coach" && coach && (
        <div className="grid gap-5 lg:grid-cols-2 text-xs">
          <Card className="space-y-3">
            <h2 className="text-sm font-semibold text-ink">
              Personal Journal &amp; Paper-Trading Review ({coach.market})
            </h2>
            <div className="flex gap-2">
              <Badge variant="neutral">{coach.journal_entries_reviewed} Journal Entries</Badge>
              <Badge variant="neutral">{coach.paper_trades_reviewed} Paper Trades</Badge>
            </div>
            <div>
              <h3 className="font-semibold text-bull">Observed Strengths</h3>
              <ul className="mt-1 list-disc space-y-1 pl-4 text-ink-muted">
                {coach.observed_strengths.map((s, i) => (
                  <li key={i}>{s}</li>
                ))}
              </ul>
            </div>
            <div>
              <h3 className="font-semibold text-amber-500">Recurring Patterns &amp; Watchpoints</h3>
              <ul className="mt-1 list-disc space-y-1 pl-4 text-ink-muted">
                {coach.recurring_mistakes.map((m, i) => (
                  <li key={i}>{m}</li>
                ))}
              </ul>
            </div>
          </Card>

          <Card className="space-y-3">
            <div className="flex items-center gap-2">
              <BookOpen className="h-4 w-4 text-brand" aria-hidden="true" />
              <h2 className="text-sm font-semibold text-ink">
                Recommended Trading Academy Lessons &amp; Discipline Checklist
              </h2>
            </div>
            <div className="space-y-2">
              {coach.recommended_lessons.map((l) => (
                <Link
                  key={l.lesson_slug}
                  to={`/education/lessons/${encodeURIComponent(l.lesson_slug)}`}
                  className="block rounded-lg border border-line bg-surface-muted/35 p-2.5 hover:border-brand/50"
                >
                  <div className="font-semibold text-brand">{l.lesson_title}</div>
                  <div className="mt-0.5 text-[11px] text-ink-muted">{l.reason}</div>
                </Link>
              ))}
            </div>
            <ul className="list-disc space-y-1 border-t border-line pt-2.5 pl-4 text-ink-muted">
              {coach.discipline_checklist.map((item, i) => (
                <li key={i}>{item}</li>
              ))}
            </ul>
          </Card>
        </div>
      )}

      {/* TAB 5: GROUNDED Q&A CHAT */}
      {tab === "chat" && (
        <Card className="space-y-4 text-xs">
          <div className="space-y-3 max-h-[420px] overflow-y-auto">
            {chatMessages.length === 0 && (
              <p className="py-8 text-center text-ink-muted">
                Ask any analytical question about {symbol || market} fundamentals, technicals,
                scenarios, or market regime. Every answer cites verified platform facts.
              </p>
            )}
            {chatMessages.map((m) => (
              <div
                key={m.id}
                className={`rounded-xl p-3 ${
                  m.role === "USER"
                    ? "ml-10 bg-brand/15 text-ink"
                    : "mr-6 border border-line bg-surface-muted/40 text-ink"
                }`}
              >
                <div className="mb-1 flex items-center justify-between text-[10px] text-ink-muted">
                  <span className="font-semibold">{m.role === "USER" ? "You" : "TRADEWISE AI"}</span>
                  <Badge variant="neutral">{m.data_mode}</Badge>
                </div>
                <p className="whitespace-pre-line leading-relaxed">{m.content}</p>
              </div>
            ))}
          </div>
          <form onSubmit={(e) => void handleSendChat(e)} className="flex gap-2">
            <input
              value={chatPrompt}
              onChange={(e) => setChatPrompt(e.target.value)}
              placeholder={`Ask grounded question about ${symbol || market}…`}
              className="flex-1 rounded-lg border border-line bg-canvas px-3 py-2 text-ink"
            />
            <button
              type="submit"
              disabled={loading || !chatPrompt.trim()}
              className="inline-flex items-center gap-1.5 rounded-lg bg-brand px-4 py-2 font-semibold text-brand-foreground disabled:opacity-50"
            >
              <Send className="h-3.5 w-3.5" aria-hidden="true" />
              Ask AI
            </button>
          </form>
        </Card>
      )}

      {/* TAB 6: SAVED BRIEFS & EXPORT TO JOURNAL */}
      {tab === "briefs" && (
        <Card className="space-y-3 text-xs">
          <h2 className="text-sm font-semibold text-ink">Saved AI Research Briefs</h2>
          {briefs.length === 0 ? (
            <p className="py-6 text-center text-ink-muted">
              No saved research briefs yet. Click &ldquo;Save Research Brief&rdquo; on any Stock
              Deep-Dive to store it and export it to your Trading Journal.
            </p>
          ) : (
            <div className="space-y-2.5">
              {briefs.map((b) => (
                <div
                  key={b.id}
                  className="flex flex-wrap items-start justify-between gap-3 rounded-xl border border-line bg-surface-muted/35 p-3"
                >
                  <div className="space-y-1 max-w-2xl">
                    <div className="flex items-center gap-2">
                      <Badge variant="brand">{b.brief_type.replace("_", " ")}</Badge>
                      <Badge variant="neutral">{b.market}</Badge>
                      {b.symbol && <span className="font-mono font-bold text-ink">{b.symbol}</span>}
                      <span className="font-mono text-[10px] text-ink-muted">
                        {formatHistoricalDate(b.created_at)}
                      </span>
                    </div>
                    <h3 className="text-sm font-semibold text-ink">{b.title}</h3>
                    <p className="text-ink-muted">{b.summary}</p>
                  </div>
                  <div className="flex items-center gap-2">
                    {b.exported_journal_entry_id ? (
                      <Link
                        to={ROUTES.JOURNAL}
                        className="rounded-lg border border-bull/40 bg-bull/10 px-2.5 py-1.5 font-semibold text-bull"
                      >
                        Exported to Journal ✓
                      </Link>
                    ) : (
                      <button
                        type="button"
                        onClick={() => void handleExportBrief(b.id)}
                        className="inline-flex items-center gap-1 rounded-lg border border-brand/40 bg-brand/10 px-2.5 py-1.5 font-semibold text-brand hover:bg-brand/20"
                      >
                        <FileDown className="h-3.5 w-3.5" aria-hidden="true" />
                        Export to Journal
                      </button>
                    )}
                    <button
                      type="button"
                      aria-label={`Delete brief ${b.title}`}
                      onClick={() => void deleteAIBrief(b.id).then(loadHeaderAndBriefs)}
                      className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-line bg-surface text-ink-muted hover:text-bear"
                    >
                      <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </Card>
      )}
    </div>
  );
}
