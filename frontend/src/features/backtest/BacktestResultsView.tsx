import { AlertTriangle, BookOpen, Info, ShieldAlert } from "lucide-react";
import { Link } from "react-router-dom";
import { cn } from "@/lib/cn";
import { formatCurrency, formatHistoricalDate } from "@/lib/formatters";
import type { BacktestDetail } from "@/types/backtest";
import { Alert } from "@/components/ui/Alert";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";
import { BacktestCharts } from "@/features/backtest/BacktestCharts";

interface BacktestResultsViewProps {
  detail: BacktestDetail;
}

function pnlTone(val: string | number | null | undefined): string {
  const num = Number(val ?? 0);
  if (num > 0) return "text-bull";
  if (num < 0) return "text-bear";
  return "text-ink";
}

function fmt2(val: string | number | null | undefined): string {
  if (val === null || val === undefined) return "N/A";
  const num = Number(val);
  return Number.isFinite(num) ? num.toFixed(2) : String(val);
}

export function BacktestResultsView({ detail }: BacktestResultsViewProps) {
  const cur = detail.currency;

  const summaryCards = [
    {
      label: "Initial -> Final Capital",
      value: formatCurrency(detail.final_capital, cur),
      sub: `Started with ${formatCurrency(detail.initial_capital, cur)}`,
      tone: "text-ink",
    },
    {
      label: "Simulated Net P&L",
      value: `${Number(detail.net_pnl) > 0 ? "+" : ""}${formatCurrency(detail.net_pnl, cur)}`,
      sub: `Total return: ${Number(detail.total_return_percent) > 0 ? "+" : ""}${fmt2(detail.total_return_percent)}%`,
      tone: pnlTone(detail.net_pnl),
    },
    {
      label: detail.benchmark_symbol
        ? `Benchmark (${detail.benchmark_symbol})`
        : "Benchmark Return",
      value:
        detail.benchmark_return_percent !== null
          ? `${Number(detail.benchmark_return_percent) > 0 ? "+" : ""}${fmt2(detail.benchmark_return_percent)}%`
          : "N/A",
      sub: detail.benchmark_symbol
        ? "Buy-and-hold over identical historical dates"
        : "No comparable benchmark data in range",
      tone: pnlTone(detail.benchmark_return_percent),
    },
    {
      label: "Completed Trades",
      value: String(detail.total_trades),
      sub: `${detail.winning_trades}W / ${detail.losing_trades}L / ${detail.breakeven_trades}BE`,
      tone: "text-ink",
    },
    {
      label: "Win Rate",
      value: detail.win_rate_percent !== null ? `${fmt2(detail.win_rate_percent)}%` : "N/A",
      sub: detail.total_trades > 0 ? "From completed simulated trades" : "Zero completed trades",
      tone: "text-ink",
    },
    {
      label: "Maximum Drawdown",
      value: `−${fmt2(detail.max_drawdown_percent)}%`,
      sub: `Market exposure: ${fmt2(detail.exposure_percent)}% of bars`,
      tone: Number(detail.max_drawdown_percent) > 0 ? "text-bear" : "text-ink",
    },
    {
      label: "Profit Factor · Avg R:R",
      value: detail.profit_factor !== null ? fmt2(detail.profit_factor) : "N/A",
      sub: `Avg R:R: ${detail.average_rr !== null ? `1 : ${fmt2(detail.average_rr)}` : "N/A"}`,
      tone: "text-ink",
    },
    {
      label: "Expectancy / Trade",
      value:
        detail.expectancy_per_trade !== null
          ? `${Number(detail.expectancy_per_trade) > 0 ? "+" : ""}${formatCurrency(detail.expectancy_per_trade, cur)}`
          : "N/A",
      sub: `Avg Win: ${detail.average_profit !== null ? formatCurrency(detail.average_profit, cur) : "—"} · Avg Loss: ${detail.average_loss !== null ? formatCurrency(detail.average_loss, cur) : "—"}`,
      tone: pnlTone(detail.expectancy_per_trade),
    },
    {
      label: "Est. Brokerage & Slippage",
      value: formatCurrency(detail.total_fees_and_slippage, cur),
      sub: `${Number(detail.fee_bps)} bps fee · ${Number(detail.flat_fee)} flat · ${Number(detail.slippage_bps)} bps slip`,
      tone: "text-ink",
    },
  ];

  return (
    <div className="space-y-5">
      {/* Mandatory Educational & Simulation Safeguards Banner */}
      <Alert
        variant="warning"
        title="Historical Simulation Only — Not Live Trading or Future Return Guarantee"
      >
        <ul className="mt-1 list-disc space-y-0.5 pl-4 text-xs">
          {detail.provenance.disclaimers.map((line) => (
            <li key={line}>{line}</li>
          ))}
        </ul>
      </Alert>

      {/* Run Header & Dataset Provenance */}
      <Card className="space-y-3 p-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-lg font-bold text-ink">
                {detail.strategy_name} on {detail.symbol} ({detail.exchange})
              </h2>
              <Badge variant="brand">
                {detail.market} · {detail.currency}
              </Badge>
              <Badge variant="neutral">{detail.timeframe.toUpperCase()} Candles</Badge>
              {detail.is_saved && <Badge variant="bull">Saved to History</Badge>}
            </div>
            <p className="font-mono text-xs text-ink-muted">
              Window: {detail.start_date.slice(0, 10)} → {detail.end_date.slice(0, 10)} · Params:{" "}
              {Object.entries(detail.strategy_params)
                .map(([k, v]) => `${k}=${v}`)
                .join(", ")}
            </p>
          </div>
          <div className="text-right font-mono text-[11px] text-ink-muted">
            <span className="block font-semibold text-ink">
              Source: {detail.provenance.data_source}
            </span>
            <span className="block">
              Version: {detail.provenance.dataset_version} · As of{" "}
              {formatHistoricalDate(detail.provenance.data_as_of)}
            </span>
            <span className="block">
              Evaluated {detail.provenance.candles_evaluated} bars (+
              {detail.provenance.warmup_candles} warmup bars)
            </span>
          </div>
        </div>
      </Card>

      {/* Honest Warnings (Zero trades, small sample, forced final exit, etc.) */}
      {detail.warnings.length > 0 && (
        <div className="space-y-1.5 rounded-xl border border-warning/40 bg-warning/10 p-4 text-xs text-ink">
          <p className="flex items-center gap-1.5 font-semibold text-warning">
            <AlertTriangle className="h-4 w-4" aria-hidden="true" />
            Simulation Notices &amp; Statistical Caveats
          </p>
          <ul className="list-disc space-y-1 pl-5 text-ink-muted">
            {detail.warnings.map((w) => (
              <li key={w}>{w}</li>
            ))}
          </ul>
        </div>
      )}

      {/* Performance Metrics Grid */}
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {summaryCards.map((c) => (
          <Card key={c.label} className="space-y-1 p-4">
            <p className="text-[11px] font-medium text-ink-muted">{c.label}</p>
            <p className={cn("font-mono text-xl font-bold tabular-nums", c.tone)}>{c.value}</p>
            <p className="text-[11px] text-ink-muted">{c.sub}</p>
          </Card>
        ))}
      </div>

      {/* Charts: Price + Markers, Equity Curve, Drawdown Chart */}
      <BacktestCharts
        symbol={detail.symbol}
        exchange={detail.exchange}
        currency={detail.currency}
        initialCapital={detail.initial_capital}
        candles={detail.price_candles}
        markers={detail.markers}
        equityCurve={detail.equity_curve}
        provenance={detail.provenance}
      />

      {/* Trade-by-Trade Simulated Execution Table */}
      <Card className="space-y-3 p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-sm font-bold text-ink">
            Trade-by-Trade Simulated Ledger ({detail.trades.length})
          </h3>
          <span className="text-[11px] text-ink-muted">
            Signal on candle close → fills on next candle OPEN with slippage &amp; fees
          </span>
        </div>

        {detail.trades.length === 0 ? (
          <p className="rounded-xl border border-line bg-surface-muted/50 p-4 text-xs text-ink-muted">
            No simulated trades were executed for this strategy, parameter set, and date window.
            Try adjusting parameters or expanding the historical window within available candles.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-line text-[11px] uppercase tracking-wider text-ink-muted">
                <tr>
                  <th className="py-2 pr-3 font-semibold">#</th>
                  <th className="py-2 pr-3 font-semibold">Entry Fill &amp; Reason</th>
                  <th className="py-2 pr-3 font-semibold">Exit Fill &amp; Reason</th>
                  <th className="py-2 pr-3 text-right font-semibold">Qty</th>
                  <th className="py-2 pr-3 text-right font-semibold">Costs</th>
                  <th className="py-2 pr-3 text-right font-semibold">Net P&amp;L</th>
                  <th className="py-2 text-right font-semibold">Return</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {detail.trades.map((t) => {
                  const pnl = Number(t.net_pnl);
                  return (
                    <tr key={t.id} className="align-top hover:bg-surface-muted/40">
                      <td className="py-2.5 pr-3 font-mono font-bold text-ink">
                        #{t.trade_number}
                        <span className="block text-[10px] font-normal text-ink-muted">
                          {t.holding_bars} bars
                        </span>
                      </td>
                      <td className="py-2.5 pr-3">
                        <span className="block font-mono font-semibold text-ink">
                          {t.entry_time.slice(0, 10)} @ {formatCurrency(t.entry_price, cur)}
                        </span>
                        <span className="block text-[11px] text-ink-muted">{t.entry_reason}</span>
                      </td>
                      <td className="py-2.5 pr-3">
                        <span className="block font-mono font-semibold text-ink">
                          {t.exit_time.slice(0, 10)} @ {formatCurrency(t.exit_price, cur)}
                          {t.is_forced_final_exit && (
                            <span className="ml-1.5 rounded bg-warning/20 px-1 py-0.5 text-[10px] text-warning">
                              End-of-Window
                            </span>
                          )}
                        </span>
                        <span className="block text-[11px] text-ink-muted">{t.exit_reason}</span>
                      </td>
                      <td className="py-2.5 pr-3 text-right font-mono text-ink">{t.quantity}</td>
                      <td className="py-2.5 pr-3 text-right font-mono text-[11px] text-ink-muted">
                        <span className="block">Fee: {formatCurrency(t.total_fees, cur)}</span>
                        <span className="block">Slip: {formatCurrency(t.total_slippage, cur)}</span>
                      </td>
                      <td
                        className={cn(
                          "py-2.5 pr-3 text-right font-mono font-bold tabular-nums",
                          pnlTone(pnl),
                        )}
                      >
                        {pnl > 0 ? "+" : ""}
                        {formatCurrency(pnl, cur)}
                      </td>
                      <td
                        className={cn(
                          "py-2.5 text-right font-mono font-semibold tabular-nums",
                          pnlTone(t.return_percent),
                        )}
                      >
                        {Number(t.return_percent) > 0 ? "+" : ""}
                        {fmt2(t.return_percent)}%
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {/* Execution Assumptions & Academy Links */}
      <div className="grid gap-5 lg:grid-cols-2">
        <Card className="space-y-2.5 p-5">
          <h3 className="flex items-center gap-1.5 text-sm font-bold text-ink">
            <Info className="h-4 w-4 text-brand" aria-hidden="true" />
            Documented Execution Assumptions
          </h3>
          <ul className="list-disc space-y-1.5 pl-4 text-xs leading-relaxed text-ink-muted">
            {detail.assumptions.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </Card>

        <Card className="space-y-3 p-5">
          <h3 className="flex items-center gap-1.5 text-sm font-bold text-ink">
            <BookOpen className="h-4 w-4 text-brand" aria-hidden="true" />
            Learn Backtesting Hygiene in Trading Academy
          </h3>
          <p className="text-xs leading-relaxed text-ink-muted">
            Before interpreting any historical simulation, review look-ahead bias, overfitting,
            drawdown psychology, and expectancy mathematics in our structured lessons.
          </p>
          <div className="flex flex-wrap gap-2">
            <Link
              to="/education/lessons/backtesting-concepts"
              className="rounded-lg border border-line bg-surface-muted px-3 py-1.5 text-xs font-semibold text-brand hover:bg-line/40"
            >
              Backtesting Concepts →
            </Link>
            <Link
              to="/education/lessons/strategy-development"
              className="rounded-lg border border-line bg-surface-muted px-3 py-1.5 text-xs font-semibold text-brand hover:bg-line/40"
            >
              Strategy Development →
            </Link>
            <Link
              to="/education/lessons/drawdown-and-expectancy"
              className="rounded-lg border border-line bg-surface-muted px-3 py-1.5 text-xs font-semibold text-brand hover:bg-line/40"
            >
              Drawdown &amp; Expectancy →
            </Link>
          </div>
          <p className="flex items-center gap-1.5 pt-1 text-[11px] text-ink-muted">
            <ShieldAlert className="h-3.5 w-3.5 shrink-0 text-warning" aria-hidden="true" />
            Educational simulation only — no strategy is guaranteed profitable in live markets.
          </p>
        </Card>
      </div>
    </div>
  );
}
