import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  BookOpen,
  Eye,
  FlaskConical,
  GitCompare,
  History,
  Play,
  Trash2,
} from "lucide-react";
import { Link } from "react-router-dom";
import { MARKETS, type MarketCode } from "@/config/markets";
import {
  ApiRequestError,
  compareBacktestStrategies,
  deleteSavedBacktestRun,
  fetchBacktestInstruments,
  fetchBacktestStrategies,
  fetchSavedBacktestDetail,
  fetchSavedBacktestRuns,
  runHistoricalBacktest,
} from "@/lib/api-client";
import { cn } from "@/lib/cn";
import { formatCurrency } from "@/lib/formatters";
import type {
  BacktestDetail,
  BacktestInstrumentOption,
  BacktestSummary,
  BacktestTimeframe,
  CompareStrategiesResponse,
  StrategyDefinition,
  StrategyKey,
} from "@/types/backtest";
import { Alert } from "@/components/ui/Alert";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";
import { BacktestResultsView } from "@/features/backtest/BacktestResultsView";

type ActiveTab = "configure" | "compare" | "history";

function defaultParamsFor(strategy: StrategyDefinition): Record<string, number | string> {
  const out: Record<string, number | string> = {};
  for (const p of strategy.parameters) {
    out[p.name] = p.default;
  }
  return out;
}

export function BacktestPage() {
  const [activeTab, setActiveTab] = useState<ActiveTab>("configure");
  const [market, setMarket] = useState<MarketCode>("IN");

  const [instruments, setInstruments] = useState<BacktestInstrumentOption[]>([]);
  const [strategies, setStrategies] = useState<StrategyDefinition[]>([]);
  const [savedRuns, setSavedRuns] = useState<BacktestSummary[]>([]);
  const [loadingInit, setLoadingInit] = useState(true);

  // Configuration form state
  const [selectedInstrumentId, setSelectedInstrumentId] = useState<string>("");
  const [selectedStrategyKey, setSelectedStrategyKey] = useState<StrategyKey>("sma_crossover");
  const [strategyParams, setStrategyParams] = useState<Record<string, number | string>>({});
  const [timeframe, setTimeframe] = useState<BacktestTimeframe>("1d");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [initialCapital, setInitialCapital] = useState("500000");
  const [feeBps, setFeeBps] = useState("10");
  const [flatFee, setFlatFee] = useState("20");
  const [slippageBps, setSlippageBps] = useState("5");
  const [saveRun, setSaveRun] = useState(true);

  // Comparison state
  const [compareKeys, setCompareKeys] = useState<StrategyKey[]>([
    "sma_crossover",
    "ema_crossover",
    "rsi_threshold",
  ]);
  const [compareResult, setCompareResult] = useState<CompareStrategiesResponse | null>(null);

  // Active result & status
  const [activeResult, setActiveResult] = useState<BacktestDetail | null>(null);
  const [running, setRunning] = useState(false);
  const [comparing, setComparing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const selectedInstrument =
    instruments.find((i) => i.id === selectedInstrumentId) ?? instruments[0] ?? null;
  const selectedStrategy =
    strategies.find((s) => s.key === selectedStrategyKey) ?? strategies[0] ?? null;
  const marketMeta = MARKETS[market];

  const loadHistory = useCallback(async () => {
    try {
      const list = await fetchSavedBacktestRuns();
      setSavedRuns(list);
    } catch {
      // handled silently if empty
    }
  }, []);

  // Load strategies + saved runs once
  useEffect(() => {
    const controller = new AbortController();
    Promise.all([
      fetchBacktestStrategies(controller.signal),
      fetchSavedBacktestRuns(undefined, controller.signal),
    ])
      .then(([stratList, runsList]) => {
        setStrategies(stratList);
        setSavedRuns(runsList);
        if (stratList.length > 0) {
          setSelectedStrategyKey(stratList[0].key);
          setStrategyParams(defaultParamsFor(stratList[0]));
        }
      })
      .catch((err: unknown) => {
        if (!controller.signal.aborted) {
          setError(
            err instanceof ApiRequestError ? err.message : "Could not load backtest strategies.",
          );
        }
      });
    return () => controller.abort();
  }, []);

  // Load instruments whenever market changes
  useEffect(() => {
    const controller = new AbortController();
    setLoadingInit(true);
    setError(null);

    fetchBacktestInstruments(market, controller.signal)
      .then((list) => {
        setInstruments(list);
        if (list.length > 0) {
          const first = list[0];
          setSelectedInstrumentId(first.id);
          setStartDate(first.available_start_date);
          setEndDate(first.available_end_date);
          setTimeframe("1d");
        } else {
          setSelectedInstrumentId("");
        }
      })
      .catch((err: unknown) => {
        if (!controller.signal.aborted) {
          setError(
            err instanceof ApiRequestError ? err.message : "Could not load historical instruments.",
          );
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoadingInit(false);
      });

    setInitialCapital(market === "IN" ? "500000" : "25000");
    setFeeBps(market === "IN" ? "10" : "2");
    setFlatFee(market === "IN" ? "20" : "1");
    setSlippageBps("5");
    setCompareResult(null);

    return () => controller.abort();
  }, [market]);

  const handleInstrumentChange = (instId: string) => {
    setSelectedInstrumentId(instId);
    const match = instruments.find((i) => i.id === instId);
    if (match) {
      setStartDate(match.available_start_date);
      setEndDate(match.available_end_date);
      if (!match.supported_timeframes.includes(timeframe)) {
        setTimeframe("1d");
      }
    }
  };

  const handleSelectStrategy = (key: StrategyKey) => {
    setSelectedStrategyKey(key);
    const defn = strategies.find((s) => s.key === key);
    if (defn) {
      setStrategyParams(defaultParamsFor(defn));
    }
  };

  const handleRunBacktest = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!selectedInstrument) return;
    setRunning(true);
    setError(null);
    setNotice(null);

    try {
      const detail = await runHistoricalBacktest({
        instrument_id: selectedInstrument.id,
        strategy_key: selectedStrategyKey,
        strategy_params: strategyParams,
        timeframe,
        start_date: startDate,
        end_date: endDate,
        initial_capital: initialCapital,
        fee_bps: feeBps || "0",
        flat_fee: flatFee || "0",
        slippage_bps: slippageBps || "0",
        save_run: saveRun,
      });
      setActiveResult(detail);
      if (saveRun) {
        setNotice("Backtest completed and saved to your personal history.");
        await loadHistory();
      } else {
        setNotice("Backtest completed (preview only — not saved to history).");
      }
    } catch (err) {
      setError(
        err instanceof ApiRequestError ? err.message : "Backtest failed. Please verify inputs.",
      );
    } finally {
      setRunning(false);
    }
  };

  const toggleCompareStrategy = (key: StrategyKey) => {
    setCompareKeys((prev) =>
      prev.includes(key) ? prev.filter((k) => k !== key) : [...prev, key],
    );
  };

  const handleRunComparison = async () => {
    if (!selectedInstrument) return;
    if (compareKeys.length < 2) {
      setError("Select at least 2 strategies to run a side-by-side comparison.");
      return;
    }
    setComparing(true);
    setError(null);
    setNotice(null);

    try {
      const res = await compareBacktestStrategies({
        instrument_id: selectedInstrument.id,
        timeframe,
        start_date: startDate,
        end_date: endDate,
        initial_capital: initialCapital,
        fee_bps: feeBps || "0",
        flat_fee: flatFee || "0",
        slippage_bps: slippageBps || "0",
        strategies: compareKeys.map((k) => {
          const defn = strategies.find((s) => s.key === k);
          return {
            strategy_key: k,
            strategy_params: defn ? defaultParamsFor(defn) : {},
          };
        }),
      });
      setCompareResult(res);
    } catch (err) {
      setError(
        err instanceof ApiRequestError
          ? err.message
          : "Strategy comparison failed. Check date range and parameters.",
      );
    } finally {
      setComparing(false);
    }
  };

  const handleOpenSavedRun = async (runId: string) => {
    setError(null);
    setNotice(null);
    try {
      const detail = await fetchSavedBacktestDetail(runId);
      setActiveResult(detail);
      setActiveTab("configure");
      setNotice(`Loaded saved backtest: ${detail.strategy_name} on ${detail.symbol}.`);
    } catch (err) {
      setError(
        err instanceof ApiRequestError ? err.message : "Could not load saved backtest run.",
      );
    }
  };

  const handleDeleteSavedRun = async (runId: string) => {
    setError(null);
    try {
      await deleteSavedBacktestRun(runId);
      setSavedRuns((prev) => prev.filter((r) => r.id !== runId));
      if (activeResult?.id === runId) {
        setActiveResult(null);
      }
      setNotice("Saved backtest deleted.");
    } catch (err) {
      setError(
        err instanceof ApiRequestError ? err.message : "Could not delete saved backtest.",
      );
    }
  };

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="space-y-1.5">
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant="brand">
              <FlaskConical className="h-3.5 w-3.5" aria-hidden="true" />
              Historical Strategy Backtesting
            </Badge>
            <Badge variant="warning">Historical Sample Data · Next-Bar Open Execution</Badge>
            <Badge variant="neutral">Long-Only · Zero Look-Ahead</Badge>
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-ink sm:text-3xl">
            Strategy Backtesting &amp; Performance Evaluation
          </h1>
          <p className="max-w-2xl text-sm text-ink-muted">
            Test deterministic technical strategies on India (NSE/BSE · INR) and US (NYSE/NASDAQ ·
            USD) historical sample candles with explicit fees, slippage, and zero look-ahead bias.
          </p>
        </div>

        {/* Market Switcher */}
        <div
          role="group"
          aria-label="Backtest market selector"
          className="inline-flex rounded-xl border border-line bg-surface p-1 shadow-sm"
        >
          {(["IN", "US"] as const).map((code) => {
            const info = MARKETS[code];
            return (
              <button
                key={code}
                type="button"
                aria-pressed={market === code}
                onClick={() => setMarket(code)}
                className={cn(
                  "rounded-lg px-4 py-2 text-xs font-semibold transition-colors",
                  market === code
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

      {/* Workspace Tabs */}
      <div
        role="tablist"
        aria-label="Backtesting workspace tabs"
        className="inline-flex flex-wrap gap-1 rounded-xl border border-line bg-surface p-1"
      >
        {(
          [
            { id: "configure", label: "Configure & Run", icon: Play },
            { id: "compare", label: "Compare Strategies", icon: GitCompare },
            { id: "history", label: `Saved History (${savedRuns.length})`, icon: History },
          ] as const
        ).map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            type="button"
            role="tab"
            aria-selected={activeTab === id}
            onClick={() => {
              setActiveTab(id);
              setError(null);
            }}
            className={cn(
              "inline-flex items-center gap-1.5 rounded-lg px-4 py-2 text-xs font-semibold transition-colors",
              activeTab === id
                ? "bg-brand text-brand-foreground shadow-sm"
                : "text-ink-muted hover:text-ink",
            )}
          >
            <Icon className="h-3.5 w-3.5" aria-hidden="true" />
            {label}
          </button>
        ))}
      </div>

      {error && <Alert variant="error">{error}</Alert>}
      {notice && <Alert variant="success">{notice}</Alert>}

      {/* Shared Instrument / Date Range / Costs Card (shown for Configure & Compare tabs) */}
      {(activeTab === "configure" || activeTab === "compare") && (
        <Card className="space-y-4 p-5">
          {loadingInit ? (
            <p className="text-xs text-ink-muted">Loading historical sample instruments…</p>
          ) : !selectedInstrument ? (
            <p className="text-xs text-ink-muted">
              No historical sample equities available for {marketMeta.name}.
            </p>
          ) : (
            <form onSubmit={handleRunBacktest} className="space-y-5">
              {/* Row 1: Instrument, Timeframe, Date Range */}
              <div className="grid gap-3 md:grid-cols-4">
                <div className="space-y-1 md:col-span-2">
                  <label htmlFor="bt-instrument" className="block text-xs font-medium text-ink">
                    Historical Sample Equity ({marketMeta.currency})
                  </label>
                  <select
                    id="bt-instrument"
                    value={selectedInstrument.id}
                    onChange={(e) => handleInstrumentChange(e.target.value)}
                    className="w-full rounded-lg border border-line bg-canvas px-3 py-2 font-mono text-xs font-semibold text-ink"
                  >
                    {instruments.map((inst) => (
                      <option key={inst.id} value={inst.id}>
                        {inst.symbol} · {inst.exchange} — {inst.name} ({inst.total_daily_candles}{" "}
                        bars)
                      </option>
                    ))}
                  </select>
                  <p className="font-mono text-[11px] text-ink-muted">
                    Available sample dataset window:{" "}
                    <strong className="text-ink">
                      {selectedInstrument.available_start_date} to{" "}
                      {selectedInstrument.available_end_date}
                    </strong>{" "}
                    (out-of-range dates are rejected)
                  </p>
                </div>

                <div className="space-y-1">
                  <label htmlFor="bt-start-date" className="block text-xs font-medium text-ink">
                    Start Date
                  </label>
                  <input
                    id="bt-start-date"
                    type="date"
                    required
                    min={selectedInstrument.available_start_date}
                    max={selectedInstrument.available_end_date}
                    value={startDate}
                    onChange={(e) => setStartDate(e.target.value)}
                    className="w-full rounded-lg border border-line bg-canvas px-3 py-2 font-mono text-xs text-ink"
                  />
                </div>

                <div className="space-y-1">
                  <label htmlFor="bt-end-date" className="block text-xs font-medium text-ink">
                    End Date
                  </label>
                  <input
                    id="bt-end-date"
                    type="date"
                    required
                    min={selectedInstrument.available_start_date}
                    max={selectedInstrument.available_end_date}
                    value={endDate}
                    onChange={(e) => setEndDate(e.target.value)}
                    className="w-full rounded-lg border border-line bg-canvas px-3 py-2 font-mono text-xs text-ink"
                  />
                </div>
              </div>

              {/* Row 2: Timeframe, Capital, Fees & Slippage */}
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
                <div className="space-y-1">
                  <label htmlFor="bt-timeframe" className="block text-xs font-medium text-ink">
                    Timeframe
                  </label>
                  <select
                    id="bt-timeframe"
                    value={timeframe}
                    onChange={(e) => setTimeframe(e.target.value as BacktestTimeframe)}
                    className="w-full rounded-lg border border-line bg-canvas px-3 py-2 font-mono text-xs text-ink"
                  >
                    {selectedInstrument.supported_timeframes.map((tf) => (
                      <option key={tf} value={tf}>
                        {tf === "1d" ? "1D (Daily Candles)" : "1W (Weekly Resampled)"}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="space-y-1">
                  <label htmlFor="bt-capital" className="block text-xs font-medium text-ink">
                    Starting Capital ({marketMeta.currency})
                  </label>
                  <input
                    id="bt-capital"
                    type="number"
                    min="100"
                    step="any"
                    required
                    value={initialCapital}
                    onChange={(e) => setInitialCapital(e.target.value)}
                    className="w-full rounded-lg border border-line bg-canvas px-3 py-2 font-mono text-xs text-ink"
                  />
                </div>

                <div className="space-y-1">
                  <label htmlFor="bt-fee-bps" className="block text-xs font-medium text-ink">
                    Brokerage (bps)
                  </label>
                  <input
                    id="bt-fee-bps"
                    type="number"
                    min="0"
                    max="500"
                    step="any"
                    value={feeBps}
                    onChange={(e) => setFeeBps(e.target.value)}
                    className="w-full rounded-lg border border-line bg-canvas px-3 py-2 font-mono text-xs text-ink"
                  />
                </div>

                <div className="space-y-1">
                  <label htmlFor="bt-flat-fee" className="block text-xs font-medium text-ink">
                    Flat Fee / Leg ({marketMeta.currencySymbol})
                  </label>
                  <input
                    id="bt-flat-fee"
                    type="number"
                    min="0"
                    max="10000"
                    step="any"
                    value={flatFee}
                    onChange={(e) => setFlatFee(e.target.value)}
                    className="w-full rounded-lg border border-line bg-canvas px-3 py-2 font-mono text-xs text-ink"
                  />
                </div>

                <div className="space-y-1">
                  <label htmlFor="bt-slip-bps" className="block text-xs font-medium text-ink">
                    Slippage (bps)
                  </label>
                  <input
                    id="bt-slip-bps"
                    type="number"
                    min="0"
                    max="500"
                    step="any"
                    value={slippageBps}
                    onChange={(e) => setSlippageBps(e.target.value)}
                    className="w-full rounded-lg border border-line bg-canvas px-3 py-2 font-mono text-xs text-ink"
                  />
                </div>
              </div>

              {/* Tab-specific Strategy Section */}
              {activeTab === "configure" ? (
                <div className="space-y-4 border-t border-line pt-4">
                  <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                    {strategies.map((strat) => {
                      const active = strat.key === selectedStrategyKey;
                      return (
                        <button
                          key={strat.key}
                          type="button"
                          onClick={() => handleSelectStrategy(strat.key)}
                          className={cn(
                            "rounded-xl border p-3.5 text-left transition-colors",
                            active
                              ? "border-brand bg-brand/10"
                              : "border-line bg-surface-muted/40 hover:bg-surface-muted",
                          )}
                        >
                          <p className="text-xs font-bold text-ink">{strat.name}</p>
                          <p className="mt-1 text-[11px] leading-snug text-ink-muted">
                            {strat.summary}
                          </p>
                        </button>
                      );
                    })}
                  </div>

                  {selectedStrategy && (
                    <div className="grid gap-4 rounded-xl border border-line bg-surface-muted/40 p-4 lg:grid-cols-12">
                      <div className="space-y-2 text-xs lg:col-span-7">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <h2 className="font-bold text-ink">{selectedStrategy.name}</h2>
                          <Link
                            to={`/education/lessons/${selectedStrategy.academy_lesson_slug}`}
                            className="inline-flex items-center gap-1 text-[11px] font-semibold text-brand hover:underline"
                          >
                            <BookOpen className="h-3.5 w-3.5" aria-hidden="true" />
                            Learn: {selectedStrategy.academy_lesson_title} →
                          </Link>
                        </div>
                        <p className="leading-relaxed text-ink-muted">
                          {selectedStrategy.beginner_explanation}
                        </p>
                        <div className="grid gap-2 pt-1 sm:grid-cols-2">
                          <div className="rounded-lg border border-line bg-surface p-2.5 text-[11px]">
                            <span className="font-bold text-bull">Entry Rule: </span>
                            <span className="text-ink-muted">{selectedStrategy.entry_rule}</span>
                          </div>
                          <div className="rounded-lg border border-line bg-surface p-2.5 text-[11px]">
                            <span className="font-bold text-bear">Exit Rule: </span>
                            <span className="text-ink-muted">{selectedStrategy.exit_rule}</span>
                          </div>
                        </div>
                      </div>

                      <div className="space-y-3 lg:col-span-5">
                        <p className="text-xs font-bold text-ink">Strategy Parameters</p>
                        <div className="grid gap-2.5 sm:grid-cols-2">
                          {selectedStrategy.parameters.map((p) => (
                            <div key={p.name} className="space-y-1">
                              <label
                                htmlFor={`bt-param-${p.name}`}
                                className="block text-[11px] font-semibold text-ink"
                              >
                                {p.label}
                              </label>
                              {p.param_type === "choice" ? (
                                <select
                                  id={`bt-param-${p.name}`}
                                  value={String(strategyParams[p.name] ?? p.default)}
                                  onChange={(e) =>
                                    setStrategyParams((prev) => ({
                                      ...prev,
                                      [p.name]: e.target.value,
                                    }))
                                  }
                                  className="w-full rounded-lg border border-line bg-canvas px-2.5 py-1.5 text-xs text-ink"
                                >
                                  {p.choices.map((ch) => (
                                    <option key={ch} value={ch}>
                                      {ch === "middle_band"
                                        ? "Middle SMA Band"
                                        : ch === "upper_band"
                                          ? "Upper Bollinger Band"
                                          : ch}
                                    </option>
                                  ))}
                                </select>
                              ) : (
                                <input
                                  id={`bt-param-${p.name}`}
                                  type="number"
                                  min={p.min_value ?? undefined}
                                  max={p.max_value ?? undefined}
                                  step="any"
                                  required
                                  value={String(strategyParams[p.name] ?? p.default)}
                                  onChange={(e) =>
                                    setStrategyParams((prev) => ({
                                      ...prev,
                                      [p.name]:
                                        p.param_type === "int"
                                          ? Number(e.target.value)
                                          : Number(e.target.value),
                                    }))
                                  }
                                  className="w-full rounded-lg border border-line bg-canvas px-2.5 py-1.5 font-mono text-xs text-ink"
                                />
                              )}
                              <p className="text-[10px] text-ink-muted">{p.description}</p>
                            </div>
                          ))}
                        </div>
                      </div>
                    </div>
                  )}

                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <label className="inline-flex cursor-pointer items-center gap-2 text-xs text-ink">
                      <input
                        type="checkbox"
                        checked={saveRun}
                        onChange={(e) => setSaveRun(e.target.checked)}
                      />
                      Save configuration &amp; results to my personal backtest history
                    </label>

                    <button
                      type="submit"
                      disabled={running}
                      className="inline-flex items-center gap-2 rounded-lg bg-brand px-5 py-2.5 text-xs font-semibold text-brand-foreground hover:opacity-90 disabled:opacity-60"
                    >
                      <Play className="h-3.5 w-3.5" aria-hidden="true" />
                      {running ? "Running Historical Simulation…" : "Run Historical Backtest"}
                    </button>
                  </div>
                </div>
              ) : (
                <div className="space-y-4 border-t border-line pt-4">
                  <p className="text-xs font-semibold text-ink">
                    Select 2–4 strategies to compare on {selectedInstrument.symbol} ({startDate} →{" "}
                    {endDate}) with identical capital, fees, and slippage:
                  </p>
                  <div className="flex flex-wrap gap-2">
                    {strategies.map((strat) => {
                      const selected = compareKeys.includes(strat.key);
                      return (
                        <button
                          key={strat.key}
                          type="button"
                          aria-pressed={selected}
                          onClick={() => toggleCompareStrategy(strat.key)}
                          className={cn(
                            "rounded-lg border px-3 py-2 text-xs font-semibold transition-colors",
                            selected
                              ? "border-brand bg-brand/15 text-brand"
                              : "border-line bg-surface-muted text-ink-muted hover:text-ink",
                          )}
                        >
                          {strat.name}
                        </button>
                      );
                    })}
                  </div>
                  <button
                    type="button"
                    disabled={comparing || compareKeys.length < 2}
                    onClick={() => void handleRunComparison()}
                    className="inline-flex items-center gap-2 rounded-lg bg-brand px-5 py-2.5 text-xs font-semibold text-brand-foreground hover:opacity-90 disabled:opacity-60"
                  >
                    <GitCompare className="h-3.5 w-3.5" aria-hidden="true" />
                    {comparing ? "Comparing Strategies…" : "Compare Selected Strategies"}
                  </button>
                </div>
              )}
            </form>
          )}
        </Card>
      )}

      {/* Results View on Configure Tab */}
      {activeTab === "configure" && activeResult && <BacktestResultsView detail={activeResult} />}

      {/* Comparison Matrix on Compare Tab */}
      {activeTab === "compare" && compareResult && (
        <Card className="space-y-4 p-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-base font-bold text-ink">
                Strategy Comparison — {compareResult.symbol} ({compareResult.exchange} ·{" "}
                {compareResult.currency})
              </h2>
              <p className="font-mono text-xs text-ink-muted">
                Window: {compareResult.start_date} → {compareResult.end_date} ·{" "}
                {compareResult.timeframe.toUpperCase()} candles
                {compareResult.benchmark_symbol && compareResult.benchmark_return_percent !== null
                  ? ` · Benchmark (${compareResult.benchmark_symbol}): ${compareResult.benchmark_return_percent}%`
                  : ""}
              </p>
            </div>
            <Badge variant="warning">HISTORICAL SAMPLE SIMULATION ONLY</Badge>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-line text-[11px] uppercase tracking-wider text-ink-muted">
                <tr>
                  <th className="py-2 pr-3 font-semibold">Strategy</th>
                  <th className="py-2 pr-3 text-right font-semibold">Final Capital</th>
                  <th className="py-2 pr-3 text-right font-semibold">Total Return</th>
                  <th className="py-2 pr-3 text-right font-semibold">Trades (W/L)</th>
                  <th className="py-2 pr-3 text-right font-semibold">Win Rate</th>
                  <th className="py-2 pr-3 text-right font-semibold">Profit Factor</th>
                  <th className="py-2 pr-3 text-right font-semibold">Max DD</th>
                  <th className="py-2 pr-3 text-right font-semibold">Expectancy</th>
                  <th className="py-2 text-right font-semibold">Exposure</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line font-mono tabular-nums">
                {compareResult.results.map((row) => (
                  <tr key={row.strategy_key}>
                    <td className="py-2.5 pr-3 font-sans font-semibold text-ink">
                      {row.strategy_name}
                    </td>
                    <td className="py-2.5 pr-3 text-right text-ink">
                      {formatCurrency(row.final_capital, row.currency)}
                    </td>
                    <td
                      className={cn(
                        "py-2.5 pr-3 text-right font-bold",
                        Number(row.total_return_percent) > 0
                          ? "text-bull"
                          : Number(row.total_return_percent) < 0
                            ? "text-bear"
                            : "text-ink",
                      )}
                    >
                      {Number(row.total_return_percent) > 0 ? "+" : ""}
                      {row.total_return_percent}%
                    </td>
                    <td className="py-2.5 pr-3 text-right text-ink">
                      {row.total_trades} ({row.winning_trades}/{row.losing_trades})
                    </td>
                    <td className="py-2.5 pr-3 text-right text-ink">
                      {row.win_rate_percent !== null ? `${row.win_rate_percent}%` : "N/A"}
                    </td>
                    <td className="py-2.5 pr-3 text-right text-ink">
                      {row.profit_factor ?? "N/A"}
                    </td>
                    <td className="py-2.5 pr-3 text-right text-bear">
                      −{row.max_drawdown_percent}%
                    </td>
                    <td className="py-2.5 pr-3 text-right text-ink">
                      {row.expectancy_per_trade !== null
                        ? formatCurrency(row.expectancy_per_trade, row.currency)
                        : "N/A"}
                    </td>
                    <td className="py-2.5 text-right text-ink-muted">{row.exposure_percent}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="text-[11px] text-ink-muted">
            Past simulated performance on historical sample data never predicts future returns or
            suitability for live trading.
          </p>
        </Card>
      )}

      {/* Saved History Tab */}
      {activeTab === "history" && (
        <Card className="space-y-4 p-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-base font-bold text-ink">Your Saved Backtest History</h2>
              <p className="text-xs text-ink-muted">
                Strictly isolated to your account. Inspect full trade ledgers, charts, and dataset
                provenance for any saved run.
              </p>
            </div>
            <Badge variant="neutral">{savedRuns.length} Saved Run(s)</Badge>
          </div>

          {savedRuns.length === 0 ? (
            <p className="rounded-xl border border-line bg-surface-muted/40 p-6 text-center text-xs text-ink-muted">
              No saved backtests yet. Run a strategy from the Configure &amp; Run tab with &ldquo;Save
              configuration &amp; results&rdquo; enabled.
            </p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-line text-[11px] uppercase tracking-wider text-ink-muted">
                  <tr>
                    <th className="py-2 pr-3 font-semibold">Run Date &amp; Instrument</th>
                    <th className="py-2 pr-3 font-semibold">Strategy &amp; Window</th>
                    <th className="py-2 pr-3 text-right font-semibold">Return</th>
                    <th className="py-2 pr-3 text-right font-semibold">Trades / Win Rate</th>
                    <th className="py-2 pr-3 text-right font-semibold">Max DD</th>
                    <th className="py-2 text-right font-semibold">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line">
                  {savedRuns.map((run) => (
                    <tr key={run.id} className="hover:bg-surface-muted/40">
                      <td className="py-2.5 pr-3">
                        <span className="block font-mono font-bold text-ink">
                          {run.symbol}{" "}
                          <span className="text-[10px] font-normal text-ink-muted">
                            ({run.market} · {run.currency})
                          </span>
                        </span>
                        <span className="block font-mono text-[11px] text-ink-muted">
                          {new Date(run.created_at).toLocaleString()}
                        </span>
                      </td>
                      <td className="py-2.5 pr-3">
                        <span className="block font-semibold text-ink">{run.strategy_name}</span>
                        <span className="block font-mono text-[11px] text-ink-muted">
                          {run.start_date.slice(0, 10)} → {run.end_date.slice(0, 10)} (
                          {run.timeframe.toUpperCase()})
                        </span>
                      </td>
                      <td
                        className={cn(
                          "py-2.5 pr-3 text-right font-mono font-bold tabular-nums",
                          Number(run.total_return_percent) > 0
                            ? "text-bull"
                            : Number(run.total_return_percent) < 0
                              ? "text-bear"
                              : "text-ink",
                        )}
                      >
                        {Number(run.total_return_percent) > 0 ? "+" : ""}
                        {Number(run.total_return_percent).toFixed(2)}%
                      </td>
                      <td className="py-2.5 pr-3 text-right font-mono text-ink">
                        {run.total_trades} ·{" "}
                        {run.win_rate_percent !== null
                          ? `${Number(run.win_rate_percent).toFixed(2)}%`
                          : "N/A"}
                      </td>
                      <td className="py-2.5 pr-3 text-right font-mono text-bear">
                        −{Number(run.max_drawdown_percent).toFixed(2)}%
                      </td>
                      <td className="py-2.5 text-right">
                        <div className="inline-flex gap-1.5">
                          <button
                            type="button"
                            onClick={() => void handleOpenSavedRun(run.id)}
                            className="inline-flex items-center gap-1 rounded-lg border border-line bg-surface-muted px-2.5 py-1 text-[11px] font-semibold text-ink hover:bg-line/40"
                          >
                            <Eye className="h-3 w-3" aria-hidden="true" />
                            Inspect
                          </button>
                          <button
                            type="button"
                            aria-label={`Delete backtest ${run.symbol}`}
                            onClick={() => void handleDeleteSavedRun(run.id)}
                            className="inline-flex items-center gap-1 rounded-lg border border-bear/40 bg-bear/10 px-2 py-1 text-[11px] font-semibold text-bear hover:bg-bear/15"
                          >
                            <Trash2 className="h-3 w-3" aria-hidden="true" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      )}
    </div>
  );
}
