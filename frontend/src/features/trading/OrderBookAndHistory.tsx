import { useState } from "react";
import { BookOpenCheck, History, ListFilter, RefreshCw, XCircle } from "lucide-react";
import { cn } from "@/lib/cn";
import { formatCurrency } from "@/lib/formatters";
import type { InstrumentSnapshot } from "@/types/market";
import type {
  OrderStatus,
  PaperAccount,
  PaperLedgerResponse,
  PaperOrder,
  PaperTradeExecution,
} from "@/types/trading";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";

type HistoryTab = "orders" | "trades" | "ledger";

interface OrderBookAndHistoryProps {
  account: PaperAccount;
  instruments: InstrumentSnapshot[];
  orders: PaperOrder[];
  trades: PaperTradeExecution[];
  ledger: PaperLedgerResponse | null;
  statusFilter: OrderStatus | "ALL";
  onStatusFilterChange: (next: OrderStatus | "ALL") => void;
  instrumentFilter: string;
  onInstrumentFilterChange: (instrumentId: string) => void;
  dateFrom: string;
  onDateFromChange: (value: string) => void;
  dateTo: string;
  onDateToChange: (value: string) => void;
  onCancelOrder: (orderId: string) => Promise<void>;
  onEvaluatePending: () => Promise<void>;
}

const STATUS_BADGE: Record<OrderStatus, "warning" | "bull" | "neutral" | "brand"> = {
  PENDING: "warning",
  FILLED: "bull",
  CANCELLED: "neutral",
  REJECTED: "neutral",
};

export function OrderBookAndHistory({
  account,
  instruments,
  orders,
  trades,
  ledger,
  statusFilter,
  onStatusFilterChange,
  instrumentFilter,
  onInstrumentFilterChange,
  dateFrom,
  onDateFromChange,
  dateTo,
  onDateToChange,
  onCancelOrder,
  onEvaluatePending,
}: OrderBookAndHistoryProps) {
  const [activeTab, setActiveTab] = useState<HistoryTab>("orders");
  const [evaluating, setEvaluating] = useState(false);

  const handleEvaluate = async () => {
    setEvaluating(true);
    try {
      await onEvaluatePending();
    } finally {
      setEvaluating(false);
    }
  };

  return (
    <Card className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div
          role="tablist"
          aria-label="Order book and history views"
          className="inline-flex rounded-xl border border-line bg-surface-muted p-1"
        >
          {(
            [
              { id: "orders", label: `Order Book (${orders.length})`, icon: ListFilter },
              { id: "trades", label: `Trade History (${trades.length})`, icon: History },
              {
                id: "ledger",
                label: `Transaction Ledger (${ledger?.entries.length ?? 0})`,
                icon: BookOpenCheck,
              },
            ] as const
          ).map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              type="button"
              role="tab"
              aria-selected={activeTab === id}
              onClick={() => setActiveTab(id)}
              className={cn(
                "inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors",
                activeTab === id
                  ? "bg-surface text-ink shadow-sm"
                  : "text-ink-muted hover:text-ink",
              )}
            >
              <Icon className="h-3.5 w-3.5" aria-hidden="true" />
              {label}
            </button>
          ))}
        </div>

        {activeTab === "orders" && (
          <button
            type="button"
            disabled={evaluating}
            onClick={() => void handleEvaluate()}
            className="inline-flex items-center gap-1.5 rounded-lg border border-line bg-surface-muted px-3 py-1.5 text-xs font-semibold text-ink hover:bg-line/40 disabled:opacity-50"
          >
            <RefreshCw className={cn("h-3.5 w-3.5", evaluating && "animate-spin")} />
            Evaluate Pending Limits
          </button>
        )}
      </div>

      {/* Filters bar */}
      <div className="flex flex-wrap items-center gap-3 border-y border-line py-3 text-xs">
        {activeTab === "orders" && (
          <div className="flex flex-wrap items-center gap-1">
            {(["ALL", "PENDING", "FILLED", "CANCELLED", "REJECTED"] as const).map((st) => (
              <button
                key={st}
                type="button"
                onClick={() => onStatusFilterChange(st)}
                aria-pressed={statusFilter === st}
                className={cn(
                  "rounded-md px-2.5 py-1 font-semibold transition-colors",
                  statusFilter === st
                    ? "bg-brand text-brand-foreground"
                    : "bg-surface-muted text-ink-muted hover:text-ink",
                )}
              >
                {st}
              </button>
            ))}
          </div>
        )}

        {activeTab !== "ledger" && (
          <select
            aria-label="Filter by instrument"
            value={instrumentFilter}
            onChange={(e) => onInstrumentFilterChange(e.target.value)}
            className="rounded-lg border border-line bg-canvas px-2.5 py-1.5 text-xs text-ink"
          >
            <option value="">All {account.market} instruments</option>
            {instruments.map((inst) => (
              <option key={inst.id} value={inst.id}>
                {inst.symbol} ({inst.exchange})
              </option>
            ))}
          </select>
        )}

        <div className="flex items-center gap-1.5">
          <label htmlFor="filter-date-from" className="text-ink-muted">
            From:
          </label>
          <input
            id="filter-date-from"
            type="date"
            value={dateFrom}
            onChange={(e) => onDateFromChange(e.target.value)}
            className="rounded-lg border border-line bg-canvas px-2 py-1 text-xs text-ink"
          />
          <label htmlFor="filter-date-to" className="text-ink-muted">
            To:
          </label>
          <input
            id="filter-date-to"
            type="date"
            value={dateTo}
            onChange={(e) => onDateToChange(e.target.value)}
            className="rounded-lg border border-line bg-canvas px-2 py-1 text-xs text-ink"
          />
        </div>
      </div>

      {/* ORDERS TAB */}
      {activeTab === "orders" && (
        <div className="overflow-x-auto">
          {orders.length === 0 ? (
            <p className="py-6 text-center text-xs text-ink-muted">
              No simulated orders match your current filters.
            </p>
          ) : (
            <table className="w-full text-left text-xs">
              <thead className="border-b border-line text-[11px] uppercase tracking-wider text-ink-muted">
                <tr>
                  <th className="py-2 pr-3 font-semibold">Time</th>
                  <th className="py-2 pr-3 font-semibold">Instrument</th>
                  <th className="py-2 pr-3 font-semibold">Side / Type</th>
                  <th className="py-2 pr-3 text-right font-semibold">Qty</th>
                  <th className="py-2 pr-3 text-right font-semibold">Limit / Fill</th>
                  <th className="py-2 pr-3 font-semibold">Status</th>
                  <th className="py-2 text-right font-semibold">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {orders.map((order) => (
                  <tr key={order.id} className="hover:bg-surface-muted/50">
                    <td className="py-2.5 pr-3 font-mono text-[11px] text-ink-muted">
                      {new Date(order.created_at).toLocaleString()}
                    </td>
                    <td className="py-2.5 pr-3">
                      <span className="font-mono font-bold text-ink">{order.symbol}</span>
                      <span className="ml-1.5 text-[11px] text-ink-muted">{order.exchange}</span>
                    </td>
                    <td className="py-2.5 pr-3">
                      <span
                        className={cn(
                          "font-semibold",
                          order.side === "BUY" ? "text-bull" : "text-bear",
                        )}
                      >
                        {order.side}
                      </span>{" "}
                      <span className="text-ink-muted">{order.order_type}</span>
                    </td>
                    <td className="py-2.5 pr-3 text-right font-mono tabular-nums text-ink">
                      {Number(order.quantity)}
                    </td>
                    <td className="py-2.5 pr-3 text-right font-mono tabular-nums text-ink">
                      {order.executed_price
                        ? formatCurrency(order.executed_price, order.currency)
                        : order.limit_price
                          ? formatCurrency(order.limit_price, order.currency)
                          : "—"}
                    </td>
                    <td className="py-2.5 pr-3">
                      <Badge variant={STATUS_BADGE[order.status]}>{order.status}</Badge>
                      {order.rejection_reason && (
                        <p className="mt-1 max-w-xs text-[11px] text-bear">
                          {order.rejection_reason}
                        </p>
                      )}
                    </td>
                    <td className="py-2.5 text-right">
                      {order.status === "PENDING" ? (
                        <button
                          type="button"
                          onClick={() => void onCancelOrder(order.id)}
                          className="inline-flex items-center gap-1 rounded-lg border border-bear/40 bg-bear/10 px-2.5 py-1 text-[11px] font-semibold text-bear hover:bg-bear/15"
                        >
                          <XCircle className="h-3.5 w-3.5" aria-hidden="true" />
                          Cancel
                        </button>
                      ) : (
                        <span className="text-[11px] text-ink-muted">—</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}

      {/* TRADES TAB */}
      {activeTab === "trades" && (
        <div className="overflow-x-auto">
          {trades.length === 0 ? (
            <p className="py-6 text-center text-xs text-ink-muted">
              No simulated trade executions recorded yet.
            </p>
          ) : (
            <table className="w-full text-left text-xs">
              <thead className="border-b border-line text-[11px] uppercase tracking-wider text-ink-muted">
                <tr>
                  <th className="py-2 pr-3 font-semibold">Executed At</th>
                  <th className="py-2 pr-3 font-semibold">Symbol</th>
                  <th className="py-2 pr-3 font-semibold">Side</th>
                  <th className="py-2 pr-3 text-right font-semibold">Qty</th>
                  <th className="py-2 pr-3 text-right font-semibold">Ref Price</th>
                  <th className="py-2 pr-3 text-right font-semibold">Sim. Fill</th>
                  <th className="py-2 pr-3 text-right font-semibold">Sim. Slippage</th>
                  <th className="py-2 pr-3 text-right font-semibold">Sim. Fee</th>
                  <th className="py-2 text-right font-semibold">Realised P&amp;L</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line font-mono tabular-nums">
                {trades.map((trade) => (
                  <tr key={trade.id} className="hover:bg-surface-muted/50">
                    <td className="py-2.5 pr-3 text-[11px] text-ink-muted">
                      {new Date(trade.executed_at).toLocaleString()}
                    </td>
                    <td className="py-2.5 pr-3 font-bold text-ink">{trade.symbol}</td>
                    <td
                      className={cn(
                        "py-2.5 pr-3 font-semibold",
                        trade.side === "BUY" ? "text-bull" : "text-bear",
                      )}
                    >
                      {trade.side}
                    </td>
                    <td className="py-2.5 pr-3 text-right text-ink">
                      {Number(trade.executed_qty)}
                    </td>
                    <td className="py-2.5 pr-3 text-right text-ink-muted">
                      {formatCurrency(trade.reference_price, trade.currency)}
                    </td>
                    <td className="py-2.5 pr-3 text-right font-semibold text-ink">
                      {formatCurrency(trade.executed_price, trade.currency)}
                    </td>
                    <td className="py-2.5 pr-3 text-right text-ink-muted">
                      {formatCurrency(trade.simulated_slippage_total, trade.currency)}
                    </td>
                    <td className="py-2.5 pr-3 text-right text-warning">
                      {formatCurrency(trade.simulated_fee, trade.currency)}
                    </td>
                    <td
                      className={cn(
                        "py-2.5 text-right font-semibold",
                        trade.simulated_realized_pnl === null
                          ? "text-ink-muted"
                          : Number(trade.simulated_realized_pnl) >= 0
                            ? "text-bull"
                            : "text-bear",
                      )}
                    >
                      {trade.simulated_realized_pnl !== null
                        ? formatCurrency(trade.simulated_realized_pnl, trade.currency)
                        : "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}

      {/* IMMUTABLE LEDGER TAB */}
      {activeTab === "ledger" && (
        <div className="space-y-3">
          {ledger && (
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-line bg-surface-muted/60 px-3 py-2 font-mono text-xs">
              <span>
                Ledger Sum:{" "}
                <strong className="text-ink">
                  {formatCurrency(ledger.ledger_balance, ledger.currency)}
                </strong>
              </span>
              <span>
                Account Cash Balance:{" "}
                <strong className="text-ink">
                  {formatCurrency(ledger.cash_balance, ledger.currency)}
                </strong>
              </span>
              <Badge variant={ledger.ledger_reconciled ? "bull" : "warning"}>
                {ledger.ledger_reconciled ? "Reconciled" : "Mismatch"}
              </Badge>
            </div>
          )}

          <div className="overflow-x-auto">
            {!ledger || ledger.entries.length === 0 ? (
              <p className="py-6 text-center text-xs text-ink-muted">No ledger entries found.</p>
            ) : (
              <table className="w-full text-left text-xs">
                <thead className="border-b border-line text-[11px] uppercase tracking-wider text-ink-muted">
                  <tr>
                    <th className="py-2 pr-3 font-semibold">Timestamp</th>
                    <th className="py-2 pr-3 font-semibold">Entry Type</th>
                    <th className="py-2 pr-3 font-semibold">Note</th>
                    <th className="py-2 pr-3 text-right font-semibold">Amount</th>
                    <th className="py-2 text-right font-semibold">Balance After</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line">
                  {ledger.entries.map((entry) => (
                    <tr key={entry.id} className="hover:bg-surface-muted/50">
                      <td className="py-2.5 pr-3 font-mono text-[11px] text-ink-muted">
                        {new Date(entry.created_at).toLocaleString()}
                      </td>
                      <td className="py-2.5 pr-3">
                        <Badge variant="neutral">{entry.entry_type}</Badge>
                      </td>
                      <td className="py-2.5 pr-3 text-ink-muted">{entry.note}</td>
                      <td
                        className={cn(
                          "py-2.5 pr-3 text-right font-mono font-semibold tabular-nums",
                          Number(entry.amount) >= 0 ? "text-bull" : "text-bear",
                        )}
                      >
                        {Number(entry.amount) >= 0 ? "+" : ""}
                        {formatCurrency(entry.amount, entry.currency)}
                      </td>
                      <td className="py-2.5 text-right font-mono tabular-nums text-ink">
                        {formatCurrency(entry.balance_after, entry.currency)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </div>
      )}
    </Card>
  );
}
