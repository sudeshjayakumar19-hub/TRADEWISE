import {
  ArrowRight,
  FlaskConical,
  Lock,
  NotebookPen,
  Star,
  Wallet,
} from "lucide-react";
import { Link } from "react-router-dom";
import { ROUTES } from "@/config/routes";
import { cn } from "@/lib/cn";
import { formatCurrency, formatHistoricalDate } from "@/lib/formatters";
import type { StockMyActivity, StockWorkstationOverview } from "@/types/stocks";
import { Alert } from "@/components/ui/Alert";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";

interface StockMyActivityTabProps {
  overview: StockWorkstationOverview;
  isAuthenticated: boolean;
  activity: StockMyActivity | null;
  loading: boolean;
  error: string | null;
  watchlistBusy: boolean;
  onToggleWatchlistMembership: (watchlistId: string, currentlyIncluded: boolean) => void;
  onQuickAddWatchlist: () => void;
}

export function StockMyActivityTab({
  overview,
  isAuthenticated,
  activity,
  loading,
  error,
  watchlistBusy,
  onToggleWatchlistMembership,
  onQuickAddWatchlist,
}: StockMyActivityTabProps) {
  if (!isAuthenticated) {
    return (
      <Card className="space-y-4">
        <div className="flex items-start gap-3">
          <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-brand/30 bg-brand/10 text-brand">
            <Lock className="h-5 w-5" aria-hidden="true" />
          </span>
          <div className="space-y-1">
            <h2 className="text-base font-semibold text-ink">
              Sign in to view your isolated activity for {overview.symbol}
            </h2>
            <p className="text-sm text-ink-muted">
              Watchlists, simulated {overview.currency} paper trading positions, order history,
              personal trading journal notes, and saved backtests are strictly scoped to your
              authenticated TRADEWISE account.
            </p>
          </div>
        </div>
        <div className="flex flex-wrap gap-3">
          <Link
            to={ROUTES.LOGIN}
            className="inline-flex items-center gap-1.5 rounded-lg bg-brand px-4 py-2 text-xs font-semibold text-brand-foreground hover:opacity-90"
          >
            Sign in
            <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
          </Link>
          <Link
            to={ROUTES.REGISTER}
            className="inline-flex items-center gap-1.5 rounded-lg border border-line bg-surface-muted px-4 py-2 text-xs font-semibold text-ink hover:border-brand/50"
          >
            Create account
          </Link>
        </div>
      </Card>
    );
  }

  if (loading) {
    return (
      <div className="grid gap-5 lg:grid-cols-2">
        {[1, 2, 3, 4].map((idx) => (
          <Card key={idx} className="h-44 animate-pulse bg-surface-muted/50">
            <span className="sr-only">Loading personal activity…</span>
          </Card>
        ))}
      </div>
    );
  }

  if (error) {
    return <Alert variant="error" title="Could not load personal activity">{error}</Alert>;
  }

  if (!activity) {
    return null;
  }

  const paperTradeHref = `${ROUTES.PAPER_TRADING}?market=${encodeURIComponent(overview.market)}&symbol=${encodeURIComponent(overview.symbol)}`;

  return (
    <div className="space-y-5">
      <Alert variant="info" title="Tenant-Isolated Virtual Activity">
        <p className="text-xs">{activity.disclaimer}</p>
      </Alert>

      <div className="grid gap-5 lg:grid-cols-2">
        {/* 1. Watchlist Memberships */}
        <Card className="min-w-0 space-y-4">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Star className="h-4 w-4 text-brand" aria-hidden="true" />
              <h2 className="text-sm font-semibold text-ink">
                {overview.market} Watchlists ({overview.currency})
              </h2>
            </div>
            <Badge variant={activity.is_watchlisted ? "bull" : "neutral"}>
              {activity.is_watchlisted ? "Tracked" : "Not Tracked"}
            </Badge>
          </div>

          {activity.watchlists.length === 0 ? (
            <div className="space-y-3 rounded-xl border border-line bg-surface-muted/40 p-4 text-xs text-ink-muted">
              <p>You do not have a {overview.market} watchlist yet.</p>
              <button
                type="button"
                disabled={watchlistBusy}
                onClick={onQuickAddWatchlist}
                className="inline-flex items-center gap-1.5 rounded-lg bg-brand px-3 py-1.5 text-xs font-semibold text-brand-foreground hover:opacity-90 disabled:opacity-50"
              >
                <Star className="h-3.5 w-3.5" aria-hidden="true" />
                Create {overview.market} Watchlist &amp; Add {overview.symbol}
              </button>
            </div>
          ) : (
            <ul className="divide-y divide-line rounded-xl border border-line">
              {activity.watchlists.map((wl) => (
                <li
                  key={wl.watchlist_id}
                  className="flex items-center justify-between gap-3 px-3.5 py-2.5 text-xs"
                >
                  <div className="min-w-0">
                    <p className="truncate font-semibold text-ink">{wl.watchlist_name}</p>
                    {wl.is_default && <span className="text-[11px] text-ink-muted">Default</span>}
                  </div>
                  <button
                    type="button"
                    disabled={watchlistBusy}
                    onClick={() =>
                      onToggleWatchlistMembership(wl.watchlist_id, wl.contains_instrument)
                    }
                    className={cn(
                      "shrink-0 rounded-lg border px-2.5 py-1 text-[11px] font-semibold transition-colors disabled:opacity-50",
                      wl.contains_instrument
                        ? "border-brand bg-brand/15 text-brand hover:bg-brand/25"
                        : "border-line bg-surface-muted text-ink hover:border-brand/50",
                    )}
                  >
                    {wl.contains_instrument ? "Remove" : "Add"}
                  </button>
                </li>
              ))}
            </ul>
          )}
        </Card>

        {/* 2. Simulated Paper Account & Position */}
        <Card className="min-w-0 space-y-4">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Wallet className="h-4 w-4 text-brand" aria-hidden="true" />
              <h2 className="text-sm font-semibold text-ink">
                Simulated Paper Position ({overview.currency})
              </h2>
            </div>
            <Badge variant="warning">Virtual Money</Badge>
          </div>

          {!activity.paper_account ? (
            <div className="space-y-3 rounded-xl border border-line bg-surface-muted/40 p-4 text-xs text-ink-muted">
              <p>
                No active {overview.market} ({overview.currency}) paper trading account exists yet.
                India (INR) and US (USD) accounts are strictly separated.
              </p>
              <Link
                to={paperTradeHref}
                className="inline-flex items-center gap-1.5 font-semibold text-brand hover:underline"
              >
                Set up {overview.currency} Paper Account
                <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
              </Link>
            </div>
          ) : (
            <div className="space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-line bg-surface-muted/40 px-3.5 py-2.5 text-xs">
                <span className="font-medium text-ink">{activity.paper_account.account_name}</span>
                <span className="font-mono tabular-nums text-ink-muted">
                  Available Cash:{" "}
                  <strong className="text-ink">
                    {formatCurrency(activity.paper_account.available_cash, overview.currency)}
                  </strong>
                </span>
              </div>

              {activity.paper_position ? (
                <dl className="grid grid-cols-2 gap-3 rounded-xl border border-line p-3.5 text-xs sm:grid-cols-3">
                  <div>
                    <dt className="text-ink-muted">Qty Held</dt>
                    <dd className="mt-0.5 font-mono font-semibold tabular-nums text-ink">
                      {Number(activity.paper_position.quantity).toLocaleString()}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-ink-muted">Avg Cost</dt>
                    <dd className="mt-0.5 font-mono font-semibold tabular-nums text-ink">
                      {formatCurrency(activity.paper_position.average_cost, overview.currency)}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-ink-muted">Reference Price</dt>
                    <dd className="mt-0.5 font-mono font-semibold tabular-nums text-ink">
                      {activity.paper_position.reference_price
                        ? formatCurrency(activity.paper_position.reference_price, overview.currency)
                        : "Stale / N/A"}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-ink-muted">Simulated Value</dt>
                    <dd className="mt-0.5 font-mono font-semibold tabular-nums text-ink">
                      {activity.paper_position.market_value
                        ? formatCurrency(activity.paper_position.market_value, overview.currency)
                        : "—"}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-ink-muted">Unrealized P&amp;L</dt>
                    <dd
                      className={cn(
                        "mt-0.5 font-mono font-semibold tabular-nums",
                        activity.paper_position.unrealized_pnl === null
                          ? "text-ink-muted"
                          : Number(activity.paper_position.unrealized_pnl) >= 0
                            ? "text-bull"
                            : "text-bear",
                      )}
                    >
                      {activity.paper_position.unrealized_pnl !== null
                        ? formatCurrency(activity.paper_position.unrealized_pnl, overview.currency)
                        : "—"}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-ink-muted">Realized P&amp;L</dt>
                    <dd
                      className={cn(
                        "mt-0.5 font-mono font-semibold tabular-nums",
                        Number(activity.paper_position.realized_pnl) >= 0
                          ? "text-bull"
                          : "text-bear",
                      )}
                    >
                      {formatCurrency(activity.paper_position.realized_pnl, overview.currency)}
                    </dd>
                  </div>
                </dl>
              ) : (
                <p className="rounded-xl border border-line bg-surface-muted/30 p-3.5 text-xs text-ink-muted">
                  No open simulated position in {overview.symbol}.
                </p>
              )}

              {overview.asset_class === "EQUITY" && (
                <Link
                  to={paperTradeHref}
                  className="inline-flex items-center gap-1.5 text-xs font-semibold text-brand hover:underline"
                >
                  Open {overview.symbol} in Paper Trading Simulator
                  <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                </Link>
              )}
            </div>
          )}
        </Card>
      </div>

      {/* 3. Recent Simulated Orders & Executions */}
      <Card className="min-w-0 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-sm font-semibold text-ink">
            Recent Simulated Orders ({activity.recent_orders.length}) &amp; Executions (
            {activity.recent_trades.length})
          </h2>
          <Link to={paperTradeHref} className="text-xs font-semibold text-brand hover:underline">
            Full Order Book →
          </Link>
        </div>

        {activity.recent_orders.length === 0 ? (
          <p className="text-xs text-ink-muted">
            No simulated paper orders placed for {overview.symbol} yet.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-line text-[11px] uppercase tracking-wider text-ink-muted">
                <tr>
                  <th className="py-2 pr-3 font-semibold">Date</th>
                  <th className="py-2 pr-3 font-semibold">Side</th>
                  <th className="py-2 pr-3 font-semibold">Type</th>
                  <th className="py-2 pr-3 text-right font-semibold">Qty</th>
                  <th className="py-2 pr-3 text-right font-semibold">Price</th>
                  <th className="py-2 text-right font-semibold">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {activity.recent_orders.map((order) => (
                  <tr key={order.id}>
                    <td className="py-2 pr-3 font-mono text-ink-muted">
                      {formatHistoricalDate(order.created_at)}
                    </td>
                    <td className="py-2 pr-3">
                      <Badge variant={order.side === "BUY" ? "bull" : "bear"}>{order.side}</Badge>
                    </td>
                    <td className="py-2 pr-3 font-mono text-ink">{order.order_type}</td>
                    <td className="py-2 pr-3 text-right font-mono tabular-nums text-ink">
                      {Number(order.quantity).toLocaleString()}
                    </td>
                    <td className="py-2 pr-3 text-right font-mono tabular-nums text-ink">
                      {formatCurrency(
                        order.executed_price ?? order.limit_price,
                        overview.currency,
                      )}
                    </td>
                    <td className="py-2 text-right">
                      <Badge
                        variant={
                          order.status === "FILLED"
                            ? "bull"
                            : order.status === "REJECTED"
                              ? "bear"
                              : "neutral"
                        }
                      >
                        {order.status}
                      </Badge>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {/* 4. Personal Trading Journal & Saved Backtests */}
      <div className="grid gap-5 lg:grid-cols-2">
        <Card className="min-w-0 space-y-4">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <NotebookPen className="h-4 w-4 text-brand" aria-hidden="true" />
              <h2 className="text-sm font-semibold text-ink">
                Trading Journal Notes ({activity.journal_entries.length})
              </h2>
            </div>
            <Link to={ROUTES.JOURNAL} className="text-xs font-semibold text-brand hover:underline">
              Open Journal →
            </Link>
          </div>

          {activity.journal_entries.length === 0 ? (
            <p className="text-xs text-ink-muted">
              No journal records logged for {overview.symbol} in {overview.market}.
            </p>
          ) : (
            <ul className="space-y-2.5">
              {activity.journal_entries.map((entry) => (
                <li
                  key={entry.id}
                  className="rounded-xl border border-line bg-surface-muted/35 p-3 text-xs"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-1.5">
                      <Badge variant="neutral">{entry.source_type}</Badge>
                      <Badge variant={entry.status === "COMPLETED" ? "bull" : "warning"}>
                        {entry.status}
                      </Badge>
                      {entry.strategy_name && (
                        <span className="font-semibold text-ink">{entry.strategy_name}</span>
                      )}
                    </div>
                    <span className="font-mono text-[11px] text-ink-muted">
                      {formatHistoricalDate(entry.entry_date)}
                    </span>
                  </div>
                  <div className="mt-1.5 flex flex-wrap gap-x-4 gap-y-1 font-mono text-[11px] text-ink-muted">
                    <span>Entry: {formatCurrency(entry.entry_price, overview.currency)}</span>
                    {entry.exit_price && (
                      <span>Exit: {formatCurrency(entry.exit_price, overview.currency)}</span>
                    )}
                    <span>Qty: {Number(entry.quantity).toLocaleString()}</span>
                    {entry.actual_pnl !== null && (
                      <span
                        className={cn(
                          "font-semibold",
                          Number(entry.actual_pnl) >= 0 ? "text-bull" : "text-bear",
                        )}
                      >
                        P&amp;L: {formatCurrency(entry.actual_pnl, overview.currency)}
                      </span>
                    )}
                  </div>
                  {entry.notes_preview && (
                    <p className="mt-1.5 text-ink-muted">{entry.notes_preview}</p>
                  )}
                </li>
              ))}
            </ul>
          )}
        </Card>

        <Card className="min-w-0 space-y-4">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <FlaskConical className="h-4 w-4 text-brand" aria-hidden="true" />
              <h2 className="text-sm font-semibold text-ink">
                Saved Backtests ({activity.backtest_runs.length})
              </h2>
            </div>
            <Link to={ROUTES.BACKTEST} className="text-xs font-semibold text-brand hover:underline">
              Open Backtester →
            </Link>
          </div>

          {activity.backtest_runs.length === 0 ? (
            <p className="text-xs text-ink-muted">
              No saved historical backtests for {overview.symbol} yet.
            </p>
          ) : (
            <ul className="space-y-2.5">
              {activity.backtest_runs.map((run) => (
                <li
                  key={run.id}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-line bg-surface-muted/35 p-3 text-xs"
                >
                  <div className="min-w-0">
                    <p className="truncate font-semibold text-ink">{run.strategy_name}</p>
                    <p className="font-mono text-[11px] text-ink-muted">
                      {run.timeframe.toUpperCase()} · {run.total_trades} trades ·{" "}
                      {formatHistoricalDate(run.created_at)}
                    </p>
                  </div>
                  <div className="text-right font-mono tabular-nums">
                    <span
                      className={cn(
                        "font-semibold",
                        run.total_return_percent === null
                          ? "text-ink-muted"
                          : Number(run.total_return_percent) >= 0
                            ? "text-bull"
                            : "text-bear",
                      )}
                    >
                      {run.total_return_percent !== null
                        ? `${Number(run.total_return_percent) >= 0 ? "+" : ""}${Number(run.total_return_percent).toFixed(2)}%`
                        : "—"}
                    </span>
                    <p className="text-[10px] text-ink-muted">Simulated</p>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>
    </div>
  );
}
