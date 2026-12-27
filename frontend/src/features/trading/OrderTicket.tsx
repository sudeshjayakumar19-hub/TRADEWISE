import { useEffect, useMemo, useState, type FormEvent } from "react";
import { BookOpen, Calculator, CheckCircle2, ShieldAlert } from "lucide-react";
import { Link } from "react-router-dom";
import { ROUTES } from "@/config/routes";
import { cn } from "@/lib/cn";
import { formatCurrency, formatHistoricalDate } from "@/lib/formatters";
import type { InstrumentSnapshot } from "@/types/market";
import type {
  OrderSide,
  OrderType,
  PaperAccount,
  PaperHolding,
  PaperOrder,
} from "@/types/trading";
import { Alert } from "@/components/ui/Alert";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";

interface OrderTicketProps {
  account: PaperAccount;
  instrument: InstrumentSnapshot | null;
  holding: PaperHolding | null;
  prefillQuantity?: string | null;
  prefillRiskEstimate?: string | null;
  onSubmitOrder: (payload: {
    instrument_id: string;
    side: OrderSide;
    order_type: OrderType;
    quantity: string;
    limit_price?: string;
    client_order_id: string;
    confirmed: true;
  }) => Promise<PaperOrder>;
}

function makeClientOrderId(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return `pw-${crypto.randomUUID()}`;
  }
  return `pw-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
}

export function OrderTicket({
  account,
  instrument,
  holding,
  prefillQuantity,
  prefillRiskEstimate,
  onSubmitOrder,
}: OrderTicketProps) {
  const [side, setSide] = useState<OrderSide>("BUY");
  const [orderType, setOrderType] = useState<OrderType>("MARKET");
  const [quantity, setQuantity] = useState(prefillQuantity || "1");
  const [limitPrice, setLimitPrice] = useState("");
  const [reviewing, setReviewing] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [lastResult, setLastResult] = useState<PaperOrder | null>(null);
  const [pendingClientOrderId, setPendingClientOrderId] = useState<string>("");

  useEffect(() => {
    if (prefillQuantity && Number.isInteger(Number(prefillQuantity)) && Number(prefillQuantity) > 0) {
      setQuantity(prefillQuantity);
      setSide("BUY");
      setReviewing(false);
    }
  }, [prefillQuantity]);

  useEffect(() => {
    setReviewing(false);
    setError(null);
    if (instrument?.latest_close) {
      setLimitPrice(Number(instrument.latest_close).toFixed(2));
    } else {
      setLimitPrice("");
    }
  }, [instrument?.id, instrument?.latest_close]);

  const refPrice = instrument?.latest_close ? Number(instrument.latest_close) : 0;
  const parsedQty = Number(quantity);
  const parsedLimit = Number(limitPrice);
  const feeBps = Number(account.simulated_fee_bps);
  const flatFee = Number(account.simulated_flat_fee);
  const slippageBps = Number(account.simulated_slippage_bps);

  const estimate = useMemo(() => {
    if (!Number.isInteger(parsedQty) || parsedQty <= 0) return null;
    const basePrice = orderType === "LIMIT" ? parsedLimit : refPrice;
    if (!Number.isFinite(basePrice) || basePrice <= 0) return null;

    const slipPerUnit = orderType === "MARKET" ? basePrice * (slippageBps / 10000) : 0;
    const estPrice =
      orderType === "MARKET"
        ? side === "BUY"
          ? basePrice + slipPerUnit
          : Math.max(0.01, basePrice - slipPerUnit)
        : basePrice;
    const gross = estPrice * parsedQty;
    const fee = flatFee + gross * (feeBps / 10000);
    const total = side === "BUY" ? gross + fee : Math.max(0, gross - fee);

    return {
      estPrice,
      slipTotal: slipPerUnit * parsedQty,
      gross,
      fee,
      total,
    };
  }, [parsedQty, parsedLimit, orderType, refPrice, side, feeBps, flatFee, slippageBps]);

  const availableCash = Number(account.available_cash);
  const initialCapital = Number(account.initial_capital);
  const availableShares = holding ? Number(holding.available_quantity) : 0;
  const positionAllocationPct =
    estimate && initialCapital > 0 ? ((estimate.gross / initialCapital) * 100).toFixed(1) : null;

  const handleBeginReview = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError(null);
    setLastResult(null);

    if (!instrument) {
      setError("Select a stock before submitting a paper order.");
      return;
    }
    if (!Number.isInteger(parsedQty) || parsedQty < 1) {
      setError("Quantity must be a whole number of at least 1 share.");
      return;
    }
    if (orderType === "LIMIT" && (!Number.isFinite(parsedLimit) || parsedLimit <= 0)) {
      setError("Enter a valid positive limit price.");
      return;
    }

    setPendingClientOrderId(makeClientOrderId());
    setReviewing(true);
  };

  const handleConfirmSubmit = async () => {
    if (!instrument || !pendingClientOrderId) return;
    setSubmitting(true);
    setError(null);
    try {
      const order = await onSubmitOrder({
        instrument_id: instrument.id,
        side,
        order_type: orderType,
        quantity: String(parsedQty),
        limit_price: orderType === "LIMIT" ? limitPrice : undefined,
        client_order_id: pendingClientOrderId,
        confirmed: true,
      });
      setLastResult(order);
      setReviewing(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not submit simulated order.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Card className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-sm font-bold text-ink">Simulated Order Ticket</h2>
          <p className="text-[11px] text-ink-muted">Long-only equity paper trading · Virtual money</p>
        </div>
        <Badge variant="warning">PAPER ONLY</Badge>
      </div>

      {!instrument ? (
        <p className="text-xs text-ink-muted">
          Choose an equity instrument from the market selector to configure a simulated order.
        </p>
      ) : (
        <>
          <div className="rounded-xl border border-line bg-surface-muted/70 p-3">
            <div className="flex items-center justify-between gap-2">
              <div>
                <p className="font-mono text-sm font-bold text-ink">
                  {instrument.symbol}{" "}
                  <span className="text-xs font-normal text-ink-muted">
                    ({instrument.exchange} · {instrument.currency})
                  </span>
                </p>
                <p className="text-xs text-ink-muted">{instrument.name}</p>
              </div>
              <div className="text-right font-mono tabular-nums">
                <p className="text-sm font-bold text-ink">
                  {formatCurrency(instrument.latest_close, instrument.currency)}
                </p>
                <p className="text-[10px] text-ink-muted">
                  Sample close · {formatHistoricalDate(instrument.provenance.as_of)}
                </p>
              </div>
            </div>
          </div>

          {prefillQuantity && (
            <Alert variant="info" title="Quantity Prefilled from Risk Calculator">
              Loaded suggested size of <strong>{prefillQuantity} share(s)</strong>
              {prefillRiskEstimate
                ? ` (est. max risk ${formatCurrency(prefillRiskEstimate, account.currency)})`
                : ""}
              . Review all figures carefully before manually confirming your simulated order.
            </Alert>
          )}

          {error && <Alert variant="error">{error}</Alert>}

          {lastResult && (
            <Alert
              variant={
                lastResult.status === "FILLED"
                  ? "success"
                  : lastResult.status === "PENDING"
                    ? "info"
                    : "error"
              }
              title={`Simulated Order ${lastResult.status}`}
            >
              {lastResult.status === "FILLED" && lastResult.execution ? (
                <div className="space-y-1 text-xs">
                  <p>
                    {lastResult.side} {Number(lastResult.quantity)} {lastResult.symbol} filled at{" "}
                    <strong className="font-mono text-ink">
                      {formatCurrency(lastResult.executed_price, lastResult.currency)}
                    </strong>{" "}
                    (simulated fee:{" "}
                    <span className="font-mono">
                      {formatCurrency(lastResult.execution.simulated_fee, lastResult.currency)}
                    </span>
                    ).
                  </p>
                  {lastResult.executed_at && (
                    <p className="font-mono text-[11px]">
                      Simulated timestamp: {new Date(lastResult.executed_at).toLocaleString()}
                    </p>
                  )}
                </div>
              ) : lastResult.status === "PENDING" ? (
                <p className="text-xs">
                  Limit {lastResult.side} order queued as PENDING at{" "}
                  <span className="font-mono font-semibold text-ink">
                    {formatCurrency(lastResult.limit_price, lastResult.currency)}
                  </span>
                  . Funds/shares have been reserved until filled or cancelled.
                </p>
              ) : (
                <p className="text-xs">{lastResult.rejection_reason}</p>
              )}
            </Alert>
          )}

          <form onSubmit={handleBeginReview} className="space-y-4">
            {/* BUY / SELL tabs */}
            <div
              role="group"
              aria-label="Order side"
              className="grid grid-cols-2 gap-1 rounded-xl border border-line bg-surface-muted p-1"
            >
              {(["BUY", "SELL"] as const).map((option) => (
                <button
                  key={option}
                  type="button"
                  onClick={() => {
                    setSide(option);
                    setReviewing(false);
                  }}
                  aria-pressed={side === option}
                  className={cn(
                    "rounded-lg py-2 text-xs font-bold transition-colors",
                    side === option
                      ? option === "BUY"
                        ? "bg-bull text-white shadow-sm"
                        : "bg-bear text-white shadow-sm"
                      : "text-ink-muted hover:text-ink",
                  )}
                >
                  {option}
                </button>
              ))}
            </div>

            {/* MARKET / LIMIT tabs */}
            <div
              role="group"
              aria-label="Order type"
              className="grid grid-cols-2 gap-1 rounded-lg border border-line bg-surface-muted p-0.5"
            >
              {(["MARKET", "LIMIT"] as const).map((option) => (
                <button
                  key={option}
                  type="button"
                  onClick={() => {
                    setOrderType(option);
                    setReviewing(false);
                  }}
                  aria-pressed={orderType === option}
                  className={cn(
                    "rounded-md py-1.5 text-xs font-semibold transition-colors",
                    orderType === option
                      ? "bg-surface text-ink shadow-sm"
                      : "text-ink-muted hover:text-ink",
                  )}
                >
                  {option === "MARKET" ? "Market Order" : "Limit Order"}
                </button>
              ))}
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              <div className="space-y-1">
                <div className="flex items-center justify-between gap-2">
                  <label htmlFor="order-qty" className="block text-xs font-medium text-ink">
                    Quantity (shares)
                  </label>
                  <Link
                    to={`${ROUTES.RISK_CALCULATOR}?market=${account.market}&symbol=${encodeURIComponent(
                      instrument.symbol,
                    )}&entry=${encodeURIComponent(
                      orderType === "LIMIT" && limitPrice
                        ? limitPrice
                        : String(instrument.latest_close ?? ""),
                    )}&capital=${encodeURIComponent(
                      String(account.available_cash),
                    )}&feeBps=${encodeURIComponent(
                      account.simulated_fee_bps,
                    )}&flatFee=${encodeURIComponent(
                      account.simulated_flat_fee,
                    )}&from=paper-trading`}
                    className="inline-flex items-center gap-1 text-[11px] font-semibold text-brand hover:underline"
                  >
                    <Calculator className="h-3 w-3" aria-hidden="true" />
                    Risk Calculator
                  </Link>
                </div>
                <input
                  id="order-qty"
                  type="number"
                  min={1}
                  step={1}
                  required
                  value={quantity}
                  onChange={(e) => {
                    setQuantity(e.target.value);
                    setReviewing(false);
                  }}
                  className="w-full rounded-lg border border-line bg-canvas px-3 py-2 font-mono text-sm text-ink focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand/30"
                />
              </div>

              {orderType === "LIMIT" && (
                <div className="space-y-1">
                  <label htmlFor="order-limit-price" className="block text-xs font-medium text-ink">
                    Limit price ({account.currency})
                  </label>
                  <input
                    id="order-limit-price"
                    type="number"
                    min="0.01"
                    step="0.01"
                    required
                    value={limitPrice}
                    onChange={(e) => {
                      setLimitPrice(e.target.value);
                      setReviewing(false);
                    }}
                    className="w-full rounded-lg border border-line bg-canvas px-3 py-2 font-mono text-sm text-ink focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand/30"
                  />
                </div>
              )}
            </div>

            {/* Balance & Cost Breakdown */}
            <div className="space-y-1.5 rounded-xl border border-line bg-surface-muted/60 p-3 font-mono text-xs tabular-nums">
              <div className="flex justify-between text-ink-muted">
                <span>Available virtual cash</span>
                <span className="font-semibold text-ink">
                  {formatCurrency(availableCash, account.currency)}
                </span>
              </div>
              <div className="flex justify-between text-ink-muted">
                <span>Available {instrument.symbol} shares</span>
                <span className="font-semibold text-ink">{availableShares}</span>
              </div>
              {estimate && (
                <>
                  <div className="my-1.5 border-t border-line" />
                  <div className="flex justify-between text-ink-muted">
                    <span>
                      Est. {orderType === "MARKET" ? "simulated fill" : "limit"} price
                    </span>
                    <span className="text-ink">
                      {formatCurrency(estimate.estPrice, account.currency)}
                    </span>
                  </div>
                  {orderType === "MARKET" && (
                    <div className="flex justify-between text-ink-muted">
                      <span>Est. simulated slippage ({account.simulated_slippage_bps} bps)</span>
                      <span className="text-ink">
                        {formatCurrency(estimate.slipTotal, account.currency)}
                      </span>
                    </div>
                  )}
                  <div className="flex justify-between text-ink-muted">
                    <span>Est. simulated brokerage fee</span>
                    <span className="text-ink">
                      {formatCurrency(estimate.fee, account.currency)}
                    </span>
                  </div>
                  <div className="flex justify-between pt-1 font-bold text-ink">
                    <span>{side === "BUY" ? "Est. total debit" : "Est. net proceeds"}</span>
                    <span>{formatCurrency(estimate.total, account.currency)}</span>
                  </div>
                  {positionAllocationPct && (
                    <div className="flex justify-between pt-1 text-[11px] text-ink-muted">
                      <span>Est. capital allocation</span>
                      <span className="font-semibold text-ink">{positionAllocationPct}% of start capital</span>
                    </div>
                  )}
                </>
              )}
            </div>

            {/* Educational Guidance connected to Trading Academy */}
            <div className="space-y-1.5 rounded-xl border border-line bg-surface-muted/40 p-3 text-[11px] text-ink-muted">
              <p className="flex items-center gap-1.5 font-semibold text-ink">
                <BookOpen className="h-3.5 w-3.5 text-brand" aria-hidden="true" />
                Learning Guide ({orderType === "MARKET" ? "Market Order" : "Limit Order"})
              </p>
              <p>
                {orderType === "MARKET"
                  ? "Market orders prioritize immediate execution using the historical sample reference price plus configurable simulated slippage."
                  : "Limit orders protect your price (Buy <= Limit, Sell >= Limit) and reserve virtual funds or shares while PENDING."}
              </p>
              <div className="flex flex-wrap gap-x-3 gap-y-1 pt-0.5">
                <Link
                  to="/education/lessons/market-orders-and-limit-orders"
                  className="font-semibold text-brand hover:underline"
                >
                  Market vs. Limit →
                </Link>
                <Link
                  to="/education/lessons/position-sizing"
                  className="font-semibold text-brand hover:underline"
                >
                  Position Sizing →
                </Link>
                <Link
                  to="/education/lessons/basic-risk-management"
                  className="font-semibold text-brand hover:underline"
                >
                  Risk Basics →
                </Link>
              </div>
            </div>

            {!reviewing ? (
              <button
                type="submit"
                className={cn(
                  "w-full rounded-lg px-4 py-2.5 text-sm font-semibold text-white transition-opacity hover:opacity-90",
                  side === "BUY" ? "bg-bull" : "bg-bear",
                )}
              >
                Review Simulated {side} Order
              </button>
            ) : (
              <div className="space-y-3 rounded-xl border border-brand/40 bg-brand/10 p-3.5">
                <div className="flex items-start gap-2 text-xs text-ink">
                  <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-brand" aria-hidden="true" />
                  <div>
                    <p className="font-bold">Confirm Simulated Paper Order</p>
                    <p className="mt-0.5 text-ink-muted">
                      {side} <strong>{parsedQty}</strong> share(s) of{" "}
                      <strong className="font-mono text-ink">{instrument.symbol}</strong> via{" "}
                      <strong>{orderType}</strong>
                      {orderType === "LIMIT"
                        ? ` @ ${formatCurrency(parsedLimit, account.currency)}`
                        : " using historical sample reference price"}
                      . No real money or broker execution is involved.
                    </p>
                  </div>
                </div>
                <div className="flex gap-2">
                  <button
                    type="button"
                    disabled={submitting}
                    onClick={() => setReviewing(false)}
                    className="flex-1 rounded-lg border border-line bg-surface px-3 py-2 text-xs font-semibold text-ink"
                  >
                    Edit
                  </button>
                  <button
                    type="button"
                    disabled={submitting}
                    onClick={() => void handleConfirmSubmit()}
                    className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-lg bg-brand px-3 py-2 text-xs font-semibold text-brand-foreground hover:opacity-90 disabled:opacity-60"
                  >
                    <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                    {submitting ? "Submitting…" : "Confirm Simulated Order"}
                  </button>
                </div>
              </div>
            )}
          </form>
        </>
      )}
    </Card>
  );
}
