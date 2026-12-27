import { BookOpen, CheckCircle2, PieChart, ShieldAlert, TrendingUp } from "lucide-react";
import { Link } from "react-router-dom";
import { cn } from "@/lib/cn";
import { formatCurrency } from "@/lib/formatters";
import type { PaperHolding, PortfolioSummary } from "@/types/trading";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";

interface PortfolioDashboardProps {
  portfolio: PortfolioSummary;
  onSelectHolding: (holding: PaperHolding) => void;
}

function pnlColor(value: string | number | null | undefined): string {
  const num = Number(value ?? 0);
  if (num > 0) return "text-bull";
  if (num < 0) return "text-bear";
  return "text-ink";
}

export function PortfolioDashboard({ portfolio, onSelectHolding }: PortfolioDashboardProps) {
  const currency = portfolio.account.currency;

  const metrics = [
    {
      label: "Simulated Portfolio Value",
      value: formatCurrency(portfolio.total_portfolio_value, currency),
      sub: `Starting capital: ${formatCurrency(portfolio.total_virtual_capital, currency)}`,
      tone: "text-ink",
    },
    {
      label: "Available Virtual Cash",
      value: formatCurrency(portfolio.available_cash, currency),
      sub: `Reserved for open limits: ${formatCurrency(portfolio.reserved_cash, currency)}`,
      tone: "text-ink",
    },
    {
      label: "Invested Value (Cost Basis)",
      value: formatCurrency(portfolio.invested_value, currency),
      sub: `Sample ref value: ${formatCurrency(portfolio.holdings_market_value, currency)}`,
      tone: "text-ink",
    },
    {
      label: "Simulated Unrealised P&L",
      value: formatCurrency(portfolio.unrealized_pnl, currency),
      sub: `Realised P&L: ${formatCurrency(portfolio.realized_pnl, currency)}`,
      tone: pnlColor(portfolio.unrealized_pnl),
    },
    {
      label: "Total Simulated P&L",
      value: formatCurrency(portfolio.total_pnl, currency),
      sub: `${Number(portfolio.total_pnl_percent) > 0 ? "+" : ""}${portfolio.total_pnl_percent}% on virtual capital`,
      tone: pnlColor(portfolio.total_pnl),
    },
  ];

  const cashPct = Math.min(100, Math.max(0, Number(portfolio.cash_allocation_percent)));
  const holdingsPct = Math.min(100, Math.max(0, Number(portfolio.holdings_allocation_percent)));

  return (
    <div className="space-y-5">
      {/* KPI Cards */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
        {metrics.map((metric) => (
          <Card key={metric.label} className="space-y-1.5 p-4">
            <p className="text-[11px] font-medium text-ink-muted">{metric.label}</p>
            <p className={cn("font-mono text-lg font-bold tabular-nums", metric.tone)}>
              {metric.value}
            </p>
            <p className="text-[11px] text-ink-muted">{metric.sub}</p>
          </Card>
        ))}
      </div>

      {/* Allocation & Ledger Reconciliation */}
      <Card className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2 text-sm font-semibold text-ink">
            <PieChart className="h-4 w-4 text-brand" aria-hidden="true" />
            Simulated Portfolio Allocation ({currency})
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant={portfolio.ledger_reconciled ? "bull" : "warning"}>
              {portfolio.ledger_reconciled ? (
                <>
                  <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
                  Ledger Reconciled
                </>
              ) : (
                <>
                  <ShieldAlert className="h-3 w-3" aria-hidden="true" />
                  Ledger Discrepancy
                </>
              )}
            </Badge>
            <Badge variant="warning">Simulated Values</Badge>
          </div>
        </div>

        <div className="h-3 w-full overflow-hidden rounded-full bg-surface-muted">
          <div className="flex h-full w-full">
            <div
              style={{ width: `${holdingsPct}%` }}
              className="bg-brand transition-all"
              title={`Holdings ${holdingsPct.toFixed(2)}%`}
            />
            <div
              style={{ width: `${cashPct}%` }}
              className="bg-line transition-all"
              title={`Cash ${cashPct.toFixed(2)}%`}
            />
          </div>
        </div>

        <div className="flex flex-wrap gap-4 font-mono text-xs text-ink-muted">
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-sm bg-brand" />
            Equities: <strong className="text-ink">{holdingsPct.toFixed(2)}%</strong>
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-sm bg-line" />
            Virtual Cash: <strong className="text-ink">{cashPct.toFixed(2)}%</strong>
          </span>
        </div>
        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line pt-2.5 text-[11px] text-ink-muted">
          <span className="flex items-center gap-1.5">
            <BookOpen className="h-3.5 w-3.5 text-brand" aria-hidden="true" />
            <span>
              <strong className="text-ink">Realised P&amp;L</strong> locks in on closed sells (net
              of simulated fees); <strong className="text-ink">Unrealised P&amp;L</strong> reflects
              open holdings at sample reference prices.
            </span>
          </span>
          <div className="flex flex-wrap gap-3">
            <Link
              to="/education/lessons/performance-evaluation"
              className="font-semibold text-brand hover:underline"
            >
              Realised vs. Unrealised P&amp;L →
            </Link>
            <Link
              to="/education/lessons/portfolio-risk"
              className="font-semibold text-brand hover:underline"
            >
              Portfolio Risk →
            </Link>
          </div>
        </div>
      </Card>

      {/* Holdings Table */}
      <Card className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <TrendingUp className="h-4 w-4 text-brand" aria-hidden="true" />
            <h3 className="text-sm font-semibold text-ink">
              Current Simulated Holdings ({portfolio.holdings.length})
            </h3>
          </div>
          <span className="text-[11px] text-ink-muted">
            Marked against historical sample close prices · Not live quotes
          </span>
        </div>

        {portfolio.holdings.length === 0 ? (
          <p className="rounded-xl border border-line bg-surface-muted/50 p-4 text-xs text-ink-muted">
            No equity holdings yet in this {portfolio.account.market} ({currency}) paper account.
            Place a simulated Buy order using the Order Ticket to start tracking holdings and P&amp;L.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-line text-[11px] uppercase tracking-wider text-ink-muted">
                <tr>
                  <th className="py-2 pr-3 font-semibold">Instrument</th>
                  <th className="py-2 pr-3 text-right font-semibold">Qty Held</th>
                  <th className="py-2 pr-3 text-right font-semibold">Avg Buy Price</th>
                  <th className="py-2 pr-3 text-right font-semibold">Sample Ref Price</th>
                  <th className="py-2 pr-3 text-right font-semibold">Invested</th>
                  <th className="py-2 pr-3 text-right font-semibold">Unrealised P&amp;L</th>
                  <th className="py-2 pr-3 text-right font-semibold">Alloc %</th>
                  <th className="py-2 text-right font-semibold">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line font-mono tabular-nums">
                {portfolio.holdings.map((holding) => (
                  <tr key={holding.id} className="hover:bg-surface-muted/60">
                    <td className="py-2.5 pr-3 font-sans">
                      <span className="block font-mono font-bold text-ink">{holding.symbol}</span>
                      <span className="block text-[11px] text-ink-muted">
                        {holding.exchange} · {holding.name}
                      </span>
                    </td>
                    <td className="py-2.5 pr-3 text-right text-ink">
                      {Number(holding.quantity)}
                      {Number(holding.reserved_quantity) > 0 && (
                        <span className="block text-[10px] text-ink-muted">
                          ({Number(holding.reserved_quantity)} locked)
                        </span>
                      )}
                    </td>
                    <td className="py-2.5 pr-3 text-right text-ink">
                      {formatCurrency(holding.avg_cost_price, holding.currency)}
                    </td>
                    <td className="py-2.5 pr-3 text-right text-ink">
                      {formatCurrency(holding.reference_price, holding.currency)}
                    </td>
                    <td className="py-2.5 pr-3 text-right text-ink">
                      {formatCurrency(holding.invested_value, holding.currency)}
                    </td>
                    <td className={cn("py-2.5 pr-3 text-right font-semibold", pnlColor(holding.unrealized_pnl))}>
                      {formatCurrency(holding.unrealized_pnl, holding.currency)}
                      {holding.unrealized_pnl_percent !== null && (
                        <span className="block text-[10px]">
                          ({Number(holding.unrealized_pnl_percent) > 0 ? "+" : ""}
                          {holding.unrealized_pnl_percent}%)
                        </span>
                      )}
                    </td>
                    <td className="py-2.5 pr-3 text-right text-ink-muted">
                      {holding.allocation_percent}%
                    </td>
                    <td className="py-2.5 text-right font-sans">
                      <button
                        type="button"
                        onClick={() => onSelectHolding(holding)}
                        className="rounded-lg border border-line bg-surface-muted px-2.5 py-1 text-[11px] font-semibold text-ink hover:bg-line/40"
                      >
                        Trade
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
}
