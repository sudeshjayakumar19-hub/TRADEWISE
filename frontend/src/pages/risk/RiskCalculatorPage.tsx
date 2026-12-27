import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  ArrowLeft,
  ArrowRight,
  BookOpen,
  Calculator,
  Info,
  Scale,
  ShieldAlert,
  Sparkles,
  Wallet,
} from "lucide-react";
import { Link, useSearchParams } from "react-router-dom";
import { MARKETS, type MarketCode } from "@/config/markets";
import { ROUTES } from "@/config/routes";
import { useAuth } from "@/context/AuthContext";
import {
  ApiRequestError,
  calculateRiskPosition,
  fetchMarketInstruments,
  fetchPaperAccounts,
  fetchRiskWorkedExamples,
} from "@/lib/api-client";
import { cn } from "@/lib/cn";
import { formatCurrency } from "@/lib/formatters";
import type { InstrumentSnapshot } from "@/types/market";
import type { RiskCalculationResult, RiskWorkedExample } from "@/types/risk";
import type { PaperAccount } from "@/types/trading";
import { Alert } from "@/components/ui/Alert";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";

const DEFAULT_INPUTS: Record<
  MarketCode,
  {
    symbol: string;
    capital: string;
    riskPct: string;
    entry: string;
    stop: string;
    target: string;
    feeBps: string;
    flatFee: string;
    otherFees: string;
  }
> = {
  IN: {
    symbol: "RELIANCE",
    capital: "500000",
    riskPct: "1.0",
    entry: "1280.00",
    stop: "1235.00",
    target: "1370.00",
    feeBps: "10",
    flatFee: "20",
    otherFees: "25",
  },
  US: {
    symbol: "AAPL",
    capital: "25000",
    riskPct: "1.5",
    entry: "225.00",
    stop: "218.50",
    target: "241.25",
    feeBps: "2",
    flatFee: "1",
    otherFees: "0",
  },
};

function roundPriceStr(val: number): string {
  return Math.max(0.01, val).toFixed(2);
}

export function RiskCalculatorPage() {
  const { isAuthenticated } = useAuth();
  const [searchParams] = useSearchParams();

  const paramMarket = searchParams.get("market")?.toUpperCase();
  const initialMarket: MarketCode =
    paramMarket === "US" || paramMarket === "IN" ? paramMarket : "IN";
  const fromPaperTrading = searchParams.get("from") === "paper-trading";
  const paramSymbol = searchParams.get("symbol")?.toUpperCase() ?? "";
  const paramEntry = searchParams.get("entry") ?? "";
  const paramCapital = searchParams.get("capital") ?? "";
  const paramFeeBps = searchParams.get("feeBps") ?? "";
  const paramFlatFee = searchParams.get("flatFee") ?? "";

  const baseDefaults = DEFAULT_INPUTS[initialMarket];
  const parsedParamEntry = Number(paramEntry);
  const hasPrefillEntry = Number.isFinite(parsedParamEntry) && parsedParamEntry > 0;

  const [market, setMarket] = useState<MarketCode>(initialMarket);
  const [symbol, setSymbol] = useState(paramSymbol || baseDefaults.symbol);
  const [accountCapital, setAccountCapital] = useState(paramCapital || baseDefaults.capital);
  const [riskPercent, setRiskPercent] = useState(baseDefaults.riskPct);
  const [entryPrice, setEntryPrice] = useState(
    hasPrefillEntry ? roundPriceStr(parsedParamEntry) : baseDefaults.entry,
  );
  const [stopLossPrice, setStopLossPrice] = useState(
    hasPrefillEntry ? roundPriceStr(parsedParamEntry * 0.96) : baseDefaults.stop,
  );
  const [targetPrice, setTargetPrice] = useState(
    hasPrefillEntry ? roundPriceStr(parsedParamEntry * 1.08) : baseDefaults.target,
  );
  const [brokerageFeeBps, setBrokerageFeeBps] = useState(paramFeeBps || baseDefaults.feeBps);
  const [flatFeePerOrder, setFlatFeePerOrder] = useState(paramFlatFee || baseDefaults.flatFee);
  const [otherFees, setOtherFees] = useState(baseDefaults.otherFees);

  const [instruments, setInstruments] = useState<InstrumentSnapshot[]>([]);
  const [paperAccount, setPaperAccount] = useState<PaperAccount | null>(null);
  const [examples, setExamples] = useState<RiskWorkedExample[]>([]);

  const [result, setResult] = useState<RiskCalculationResult | null>(null);
  const [calculating, setCalculating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const marketMeta = MARKETS[market];

  const runCalculation = useCallback(
    async (overrides?: {
      market?: MarketCode;
      symbol?: string;
      account_capital?: string;
      risk_percent?: string;
      entry_price?: string;
      stop_loss_price?: string;
      target_price?: string;
      brokerage_fee_bps?: string;
      flat_fee_per_order?: string;
      other_fees?: string;
    }) => {
      setCalculating(true);
      setError(null);
      try {
        const res = await calculateRiskPosition({
          market: overrides?.market ?? market,
          symbol: (overrides?.symbol ?? symbol).trim() || undefined,
          account_capital: overrides?.account_capital ?? accountCapital,
          risk_percent: overrides?.risk_percent ?? riskPercent,
          entry_price: overrides?.entry_price ?? entryPrice,
          stop_loss_price: overrides?.stop_loss_price ?? stopLossPrice,
          target_price: overrides?.target_price ?? targetPrice,
          brokerage_fee_bps: overrides?.brokerage_fee_bps ?? (brokerageFeeBps || "0"),
          flat_fee_per_order: overrides?.flat_fee_per_order ?? (flatFeePerOrder || "0"),
          other_fees: overrides?.other_fees ?? (otherFees || "0"),
        });
        setResult(res);
      } catch (err) {
        setResult(null);
        setError(
          err instanceof ApiRequestError
            ? err.message
            : "Please check your inputs and try calculating again.",
        );
      } finally {
        setCalculating(false);
      }
    },
    [
      market,
      symbol,
      accountCapital,
      riskPercent,
      entryPrice,
      stopLossPrice,
      targetPrice,
      brokerageFeeBps,
      flatFeePerOrder,
      otherFees,
    ],
  );

  // Run initial calculation once on mount with initial/prefilled inputs
  useEffect(() => {
    void runCalculation();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Load worked examples once
  useEffect(() => {
    const controller = new AbortController();
    fetchRiskWorkedExamples(controller.signal)
      .then((list) => setExamples(list))
      .catch(() => {
        if (!controller.signal.aborted) setExamples([]);
      });
    return () => controller.abort();
  }, []);

  // Load market equity instruments & optional user paper account for active market
  useEffect(() => {
    const controller = new AbortController();
    fetchMarketInstruments(market, { assetClass: "EQUITY" }, controller.signal)
      .then((list) => setInstruments(list))
      .catch(() => {
        if (!controller.signal.aborted) setInstruments([]);
      });

    if (isAuthenticated) {
      fetchPaperAccounts(market, controller.signal)
        .then((accounts) => setPaperAccount(accounts[0] ?? null))
        .catch(() => {
          if (!controller.signal.aborted) setPaperAccount(null);
        });
    } else {
      setPaperAccount(null);
    }

    return () => controller.abort();
  }, [market, isAuthenticated]);

  const handleSwitchMarket = (nextMarket: MarketCode) => {
    if (nextMarket === market) return;
    const d = DEFAULT_INPUTS[nextMarket];
    setMarket(nextMarket);
    setSymbol(d.symbol);
    setAccountCapital(d.capital);
    setRiskPercent(d.riskPct);
    setEntryPrice(d.entry);
    setStopLossPrice(d.stop);
    setTargetPrice(d.target);
    setBrokerageFeeBps(d.feeBps);
    setFlatFeePerOrder(d.flatFee);
    setOtherFees(d.otherFees);
    void runCalculation({
      market: nextMarket,
      symbol: d.symbol,
      account_capital: d.capital,
      risk_percent: d.riskPct,
      entry_price: d.entry,
      stop_loss_price: d.stop,
      target_price: d.target,
      brokerage_fee_bps: d.feeBps,
      flat_fee_per_order: d.flatFee,
      other_fees: d.otherFees,
    });
  };

  const handleSelectInstrument = (selectedSymbol: string) => {
    setSymbol(selectedSymbol);
    const match = instruments.find((i) => i.symbol === selectedSymbol);
    if (match?.latest_close) {
      const px = Number(match.latest_close);
      if (Number.isFinite(px) && px > 0) {
        const nextEntry = roundPriceStr(px);
        const nextStop = roundPriceStr(px * 0.96);
        const nextTarget = roundPriceStr(px * 1.08);
        setEntryPrice(nextEntry);
        setStopLossPrice(nextStop);
        setTargetPrice(nextTarget);
      }
    }
  };

  const handlePrefillFromPaperAccount = () => {
    if (!paperAccount) return;
    setAccountCapital(Number(paperAccount.available_cash).toFixed(2));
    setBrokerageFeeBps(paperAccount.simulated_fee_bps);
    setFlatFeePerOrder(paperAccount.simulated_flat_fee);
  };

  const handleApplyWorkedExample = (example: RiskWorkedExample) => {
    const inp = example.inputs;
    setMarket(inp.market);
    setSymbol(inp.symbol ?? "");
    setAccountCapital(inp.account_capital);
    setRiskPercent(inp.risk_percent);
    setEntryPrice(inp.entry_price);
    setStopLossPrice(inp.stop_loss_price);
    setTargetPrice(inp.target_price);
    setBrokerageFeeBps(inp.brokerage_fee_bps ?? "0");
    setFlatFeePerOrder(inp.flat_fee_per_order ?? "0");
    setOtherFees(inp.other_fees ?? "0");
    setError(null);
    setResult(example.result);
  };

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    void runCalculation();
  };

  const paperOrderReturnUrl = result
    ? `${ROUTES.PAPER_TRADING}?market=${result.market}&symbol=${encodeURIComponent(
        result.symbol || symbol || "",
      )}&qty=${result.suggested_quantity}&riskEst=${encodeURIComponent(result.estimated_max_loss)}`
    : ROUTES.PAPER_TRADING;

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="space-y-1.5">
          {fromPaperTrading && (
            <Link
              to={`${ROUTES.PAPER_TRADING}?market=${market}${symbol ? `&symbol=${encodeURIComponent(symbol)}` : ""}`}
              className="inline-flex items-center gap-1.5 text-xs font-semibold text-brand hover:underline"
            >
              <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
              Back to Paper Trading Simulator
            </Link>
          )}
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant="brand">
              <Calculator className="h-3.5 w-3.5" aria-hidden="true" />
              Position Sizing &amp; Risk Control
            </Badge>
            <Badge variant="warning">Hypothetical Estimate Only</Badge>
            <Badge variant="neutral">Long-Only Equity · Decimal Precision</Badge>
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-ink sm:text-3xl">
            Risk Management Calculator ({marketMeta.currency} {marketMeta.currencySymbol})
          </h1>
          <p className="max-w-2xl text-sm text-ink-muted">
            Size long-only equity trades deterministically in Indian Rupees (INR) or US Dollars
            (USD). Position sizing is a <strong className="text-ink">risk-control discipline</strong>{" "}
            — never a price forecast or guarantee of profit.
          </p>
        </div>

        {/* Strict India / US Market Switcher */}
        <div
          role="group"
          aria-label="Calculator market currency"
          className="inline-flex rounded-xl border border-line bg-surface p-1 shadow-sm"
        >
          {(["IN", "US"] as const).map((code) => {
            const info = MARKETS[code];
            const active = market === code;
            return (
              <button
                key={code}
                type="button"
                aria-pressed={active}
                onClick={() => handleSwitchMarket(code)}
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

      <Alert variant="info" title="Risk Control, Not a Prediction">
        Outputs are mathematical estimates derived from your inputs using exact Decimal arithmetic.
        Real markets experience overnight gaps, slippage, and liquidity shifts that can exceed
        planned stop-loss levels.
      </Alert>

      {/* Main Split: Form Inputs + Calculated Results */}
      <div className="grid gap-6 lg:grid-cols-12">
        {/* Left: Inputs */}
        <Card className="space-y-4 p-5 lg:col-span-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-bold text-ink">Trade &amp; Risk Parameters</h2>
              <p className="text-[11px] text-ink-muted">
                All monetary values in {marketMeta.currency} ({marketMeta.currencySymbol})
              </p>
            </div>
            {paperAccount && (
              <button
                type="button"
                onClick={handlePrefillFromPaperAccount}
                className="inline-flex items-center gap-1.5 rounded-lg border border-brand/40 bg-brand/10 px-2.5 py-1.5 text-[11px] font-semibold text-brand hover:bg-brand/15"
              >
                <Wallet className="h-3.5 w-3.5" aria-hidden="true" />
                Use {marketMeta.currency} Paper Account
              </button>
            )}
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            {/* Optional Instrument picker */}
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="space-y-1">
                <label htmlFor="risk-instrument-select" className="block text-xs font-medium text-ink">
                  Sample Instrument (optional)
                </label>
                <select
                  id="risk-instrument-select"
                  value={instruments.some((i) => i.symbol === symbol) ? symbol : ""}
                  onChange={(e) => {
                    if (e.target.value) handleSelectInstrument(e.target.value);
                  }}
                  className="w-full rounded-lg border border-line bg-canvas px-2.5 py-2 font-mono text-xs text-ink"
                >
                  <option value="">Custom ticker…</option>
                  {instruments.map((inst) => (
                    <option key={inst.id} value={inst.symbol}>
                      {inst.symbol} · {inst.exchange}
                    </option>
                  ))}
                </select>
              </div>
              <div className="space-y-1">
                <label htmlFor="risk-symbol" className="block text-xs font-medium text-ink">
                  Symbol / Ticker
                </label>
                <input
                  id="risk-symbol"
                  type="text"
                  maxLength={24}
                  value={symbol}
                  onChange={(e) => setSymbol(e.target.value.toUpperCase())}
                  placeholder={market === "IN" ? "RELIANCE" : "AAPL"}
                  className="w-full rounded-lg border border-line bg-canvas px-3 py-2 font-mono text-xs text-ink"
                />
              </div>
            </div>

            {/* Virtual Capital & Risk % */}
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="space-y-1">
                <label htmlFor="risk-capital" className="block text-xs font-medium text-ink">
                  Account Virtual Capital ({marketMeta.currency})
                </label>
                <input
                  id="risk-capital"
                  type="number"
                  min="1"
                  step="any"
                  required
                  value={accountCapital}
                  onChange={(e) => setAccountCapital(e.target.value)}
                  className="w-full rounded-lg border border-line bg-canvas px-3 py-2 font-mono text-sm text-ink"
                />
              </div>

              <div className="space-y-1">
                <label htmlFor="risk-percent" className="block text-xs font-medium text-ink">
                  Risk per Trade (%)
                </label>
                <input
                  id="risk-percent"
                  type="number"
                  min="0.01"
                  max="100"
                  step="0.01"
                  required
                  value={riskPercent}
                  onChange={(e) => setRiskPercent(e.target.value)}
                  className="w-full rounded-lg border border-line bg-canvas px-3 py-2 font-mono text-sm text-ink"
                />
                <div className="flex gap-1 pt-0.5">
                  {["0.5", "1.0", "1.5", "2.0"].map((preset) => (
                    <button
                      key={preset}
                      type="button"
                      onClick={() => setRiskPercent(preset)}
                      className={cn(
                        "rounded border px-1.5 py-0.5 font-mono text-[10px] font-semibold",
                        riskPercent === preset
                          ? "border-brand bg-brand/15 text-brand"
                          : "border-line bg-surface-muted text-ink-muted hover:text-ink",
                      )}
                    >
                      {preset}%
                    </button>
                  ))}
                </div>
              </div>
            </div>

            {/* Entry, Stop-Loss, Target */}
            <div className="grid gap-3 sm:grid-cols-3">
              <div className="space-y-1">
                <label htmlFor="risk-entry" className="block text-xs font-medium text-ink">
                  Entry Price ({marketMeta.currencySymbol})
                </label>
                <input
                  id="risk-entry"
                  type="number"
                  min="0.01"
                  step="any"
                  required
                  value={entryPrice}
                  onChange={(e) => setEntryPrice(e.target.value)}
                  className="w-full rounded-lg border border-line bg-canvas px-2.5 py-2 font-mono text-sm text-ink"
                />
              </div>
              <div className="space-y-1">
                <label htmlFor="risk-stop" className="block text-xs font-medium text-ink">
                  Stop-Loss ({marketMeta.currencySymbol})
                </label>
                <input
                  id="risk-stop"
                  type="number"
                  min="0.01"
                  step="any"
                  required
                  value={stopLossPrice}
                  onChange={(e) => setStopLossPrice(e.target.value)}
                  className="w-full rounded-lg border border-line bg-canvas px-2.5 py-2 font-mono text-sm text-ink"
                />
              </div>
              <div className="space-y-1">
                <label htmlFor="risk-target" className="block text-xs font-medium text-ink">
                  Target Price ({marketMeta.currencySymbol})
                </label>
                <input
                  id="risk-target"
                  type="number"
                  min="0.01"
                  step="any"
                  required
                  value={targetPrice}
                  onChange={(e) => setTargetPrice(e.target.value)}
                  className="w-full rounded-lg border border-line bg-canvas px-2.5 py-2 font-mono text-sm text-ink"
                />
              </div>
            </div>

            {/* Optional Estimated Brokerage & Fees */}
            <div className="space-y-2 rounded-xl border border-line bg-surface-muted/50 p-3">
              <p className="text-[11px] font-semibold uppercase tracking-wider text-ink-muted">
                Optional Estimated Brokerage &amp; Fees
              </p>
              <div className="grid gap-2.5 sm:grid-cols-3">
                <div className="space-y-1">
                  <label htmlFor="risk-fee-bps" className="block text-[11px] text-ink-muted">
                    Brokerage (bps/side)
                  </label>
                  <input
                    id="risk-fee-bps"
                    type="number"
                    min="0"
                    max="500"
                    step="any"
                    value={brokerageFeeBps}
                    onChange={(e) => setBrokerageFeeBps(e.target.value)}
                    className="w-full rounded-lg border border-line bg-canvas px-2 py-1.5 font-mono text-xs text-ink"
                  />
                </div>
                <div className="space-y-1">
                  <label htmlFor="risk-flat-fee" className="block text-[11px] text-ink-muted">
                    Flat Fee / Order ({marketMeta.currencySymbol})
                  </label>
                  <input
                    id="risk-flat-fee"
                    type="number"
                    min="0"
                    step="any"
                    value={flatFeePerOrder}
                    onChange={(e) => setFlatFeePerOrder(e.target.value)}
                    className="w-full rounded-lg border border-line bg-canvas px-2 py-1.5 font-mono text-xs text-ink"
                  />
                </div>
                <div className="space-y-1">
                  <label htmlFor="risk-other-fees" className="block text-[11px] text-ink-muted">
                    Other Fees ({marketMeta.currencySymbol})
                  </label>
                  <input
                    id="risk-other-fees"
                    type="number"
                    min="0"
                    step="any"
                    value={otherFees}
                    onChange={(e) => setOtherFees(e.target.value)}
                    className="w-full rounded-lg border border-line bg-canvas px-2 py-1.5 font-mono text-xs text-ink"
                  />
                </div>
              </div>
            </div>

            <button
              type="submit"
              disabled={calculating}
              className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-brand px-4 py-2.5 text-sm font-semibold text-brand-foreground hover:opacity-90 disabled:opacity-60"
            >
              <Calculator className="h-4 w-4" aria-hidden="true" />
              {calculating ? "Calculating…" : "Calculate Position Size & Risk"}
            </button>
          </form>
        </Card>

        {/* Right: Results Dashboard */}
        <div className="space-y-4 lg:col-span-7">
          {error && (
            <Alert variant="error" title="Invalid Risk Parameters">
              {error}
            </Alert>
          )}

          {result && (
            <>
              <Card className="space-y-4 p-5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <h2 className="text-base font-bold text-ink">
                      Hypothetical Sizing Output
                      {result.symbol ? ` — ${result.symbol}` : ""}
                    </h2>
                    <p className="text-xs text-ink-muted">
                      {result.market === "IN" ? "Indian Equity (INR ₹)" : "US Equity (USD $)"} ·{" "}
                      Estimated values only (distinct from paper executions)
                    </p>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge variant={result.constrained_by === "CAPITAL_LIMIT" ? "warning" : "bull"}>
                      {result.constrained_by === "CAPITAL_LIMIT"
                        ? "Capped by Cash Capital"
                        : "Sized to Risk Budget"}
                    </Badge>
                    <Badge variant="neutral">ESTIMATE</Badge>
                  </div>
                </div>

                {/* Primary KPI Grid */}
                <div className="grid gap-3 sm:grid-cols-3">
                  <div className="rounded-xl border border-brand/30 bg-brand/10 p-3.5">
                    <p className="text-[11px] font-medium text-ink-muted">
                      Suggested Whole-Share Qty
                    </p>
                    <p className="mt-1 font-mono text-2xl font-bold text-brand tabular-nums">
                      {result.suggested_quantity.toLocaleString()}
                    </p>
                    <p className="text-[11px] text-ink-muted">
                      shares (max affordable: {result.max_affordable_quantity.toLocaleString()})
                    </p>
                  </div>

                  <div className="rounded-xl border border-line bg-surface-muted/60 p-3.5">
                    <p className="text-[11px] font-medium text-ink-muted">
                      Max Acceptable Risk ({result.risk_percent}%)
                    </p>
                    <p className="mt-1 font-mono text-xl font-bold text-ink tabular-nums">
                      {formatCurrency(result.max_risk_amount, result.currency)}
                    </p>
                    <p className="text-[11px] text-ink-muted">
                      Risk/share: {formatCurrency(result.risk_per_share, result.currency)}
                    </p>
                  </div>

                  <div className="rounded-xl border border-line bg-surface-muted/60 p-3.5">
                    <p className="text-[11px] font-medium text-ink-muted">Risk / Reward Ratio</p>
                    <p className="mt-1 font-mono text-xl font-bold text-ink tabular-nums">
                      1 : {result.risk_reward_ratio}
                    </p>
                    <p className="text-[11px] text-ink-muted">
                      Net after est. fees: 1 : {result.net_risk_reward_ratio}
                    </p>
                  </div>
                </div>

                {/* Secondary Breakdown Grid */}
                <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                  <div className="rounded-xl border border-line bg-canvas p-3">
                    <p className="text-[11px] text-ink-muted">Total Position Value</p>
                    <p className="font-mono text-sm font-bold text-ink tabular-nums">
                      {formatCurrency(result.total_position_value, result.currency)}
                    </p>
                    <p className="text-[11px] text-ink-muted">
                      {result.capital_exposed_percent}% of capital exposed
                    </p>
                  </div>

                  <div className="rounded-xl border border-line bg-canvas p-3">
                    <p className="text-[11px] text-ink-muted">Est. Max Loss (incl. Fees)</p>
                    <p className="font-mono text-sm font-bold text-bear tabular-nums">
                      −{formatCurrency(result.estimated_max_loss, result.currency)}
                    </p>
                    <p className="text-[11px] text-ink-muted">
                      Est. stop fees: {formatCurrency(result.estimated_total_fees_at_stop, result.currency)}
                    </p>
                  </div>

                  <div className="rounded-xl border border-line bg-canvas p-3">
                    <p className="text-[11px] text-ink-muted">Potential Profit at Target</p>
                    <p
                      className={cn(
                        "font-mono text-sm font-bold tabular-nums",
                        Number(result.potential_profit_at_target) > 0 ? "text-bull" : "text-bear",
                      )}
                    >
                      {Number(result.potential_profit_at_target) > 0 ? "+" : ""}
                      {formatCurrency(result.potential_profit_at_target, result.currency)}
                    </p>
                    <p className="text-[11px] text-ink-muted">
                      Gross: {formatCurrency(result.gross_potential_profit, result.currency)} · Fees:{" "}
                      {formatCurrency(result.estimated_total_fees_at_target, result.currency)}
                    </p>
                  </div>

                  <div className="rounded-xl border border-line bg-canvas p-3 sm:col-span-2 lg:col-span-3">
                    <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                      <span className="text-ink-muted">
                        Remaining Virtual Capital After Hypothetical Entry + Entry Fees:
                      </span>
                      <span className="font-mono text-sm font-bold text-ink tabular-nums">
                        {formatCurrency(result.remaining_capital, result.currency)}
                      </span>
                    </div>
                  </div>
                </div>

                {/* Risk Warnings */}
                {result.warnings.length > 0 && (
                  <div className="space-y-1.5 rounded-xl border border-warning/40 bg-warning/10 p-3 text-xs text-ink">
                    <p className="flex items-center gap-1.5 font-semibold text-warning">
                      <ShieldAlert className="h-4 w-4" aria-hidden="true" />
                      Risk Discipline Checks
                    </p>
                    <ul className="list-disc space-y-1 pl-5 text-ink-muted">
                      {result.warnings.map((w) => (
                        <li key={w}>{w}</li>
                      ))}
                    </ul>
                  </div>
                )}

                {/* Send Sized Quantity back to Paper Trading (manual confirmation only) */}
                <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line pt-4">
                  <p className="text-[11px] text-ink-muted">
                    Review in Paper Simulator — orders are never submitted automatically.
                  </p>
                  <div className="flex flex-wrap gap-2">
                    <Link
                      to="/education/lessons/position-sizing"
                      className="inline-flex items-center gap-1.5 rounded-lg border border-line bg-surface-muted px-3 py-2 text-xs font-semibold text-ink hover:bg-line/40"
                    >
                      <BookOpen className="h-3.5 w-3.5 text-brand" aria-hidden="true" />
                      Position Sizing Lesson
                    </Link>
                    <Link
                      to={paperOrderReturnUrl}
                      className="inline-flex items-center gap-1.5 rounded-lg bg-brand px-4 py-2 text-xs font-semibold text-brand-foreground hover:opacity-90"
                    >
                      Review {result.suggested_quantity} Share(s) in Paper Simulator
                      <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                    </Link>
                  </div>
                </div>
              </Card>

              {/* Step-by-Step Formula Explanations */}
              <Card className="space-y-3 p-5">
                <div className="flex items-center gap-2">
                  <Info className="h-4 w-4 text-brand" aria-hidden="true" />
                  <h2 className="text-sm font-bold text-ink">
                    Beginner-Friendly Formula Breakdown
                  </h2>
                </div>
                <div className="grid gap-3 sm:grid-cols-2">
                  {result.explanations.map((item) => (
                    <div
                      key={item.label}
                      className="space-y-1 rounded-xl border border-line bg-surface-muted/50 p-3"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-xs font-bold text-ink">{item.label}</span>
                        <span className="font-mono text-xs font-semibold text-brand">
                          {item.value}
                        </span>
                      </div>
                      <p className="font-mono text-[11px] text-ink-muted">{item.formula}</p>
                      <p className="text-[11px] leading-relaxed text-ink-muted">{item.meaning}</p>
                    </div>
                  ))}
                </div>
                <p className="text-[11px] text-ink-muted">{result.disclaimer}</p>
              </Card>
            </>
          )}
        </div>
      </div>

      {/* Worked India & US Practical Examples */}
      {examples.length > 0 && (
        <section className="space-y-3">
          <div className="flex items-center gap-2">
            <Scale className="h-4 w-4 text-brand" aria-hidden="true" />
            <h2 className="text-base font-bold text-ink">
              Worked Examples (India INR &amp; US USD)
            </h2>
          </div>
          <div className="grid gap-4 md:grid-cols-2">
            {examples.map((ex) => (
              <Card key={ex.id} className="flex flex-col justify-between space-y-3 p-5">
                <div className="space-y-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <Badge variant={ex.market === "IN" ? "bull" : "brand"}>
                      {ex.market === "IN" ? "India · INR ₹" : "US · USD $"}
                    </Badge>
                    <span className="font-mono text-xs font-semibold text-ink-muted">
                      {ex.symbol} · R:R 1:{ex.result.risk_reward_ratio}
                    </span>
                  </div>
                  <h3 className="text-sm font-bold text-ink">{ex.title}</h3>
                  <p className="text-xs leading-relaxed text-ink-muted">{ex.scenario_summary}</p>
                  <div className="grid grid-cols-3 gap-2 rounded-lg border border-line bg-surface-muted/50 p-2.5 font-mono text-[11px]">
                    <div>
                      <span className="block text-ink-muted">Suggested Qty</span>
                      <strong className="text-ink">{ex.result.suggested_quantity} sh</strong>
                    </div>
                    <div>
                      <span className="block text-ink-muted">Est. Max Loss</span>
                      <strong className="text-bear">
                        {formatCurrency(ex.result.estimated_max_loss, ex.currency)}
                      </strong>
                    </div>
                    <div>
                      <span className="block text-ink-muted">Target Net</span>
                      <strong className="text-bull">
                        +{formatCurrency(ex.result.potential_profit_at_target, ex.currency)}
                      </strong>
                    </div>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => handleApplyWorkedExample(ex)}
                  className="inline-flex items-center justify-center gap-1.5 rounded-lg border border-line bg-surface-muted px-3 py-2 text-xs font-semibold text-ink hover:bg-line/40"
                >
                  <Sparkles className="h-3.5 w-3.5 text-brand" aria-hidden="true" />
                  Load Example into Calculator
                </button>
              </Card>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
