import { useEffect, useState } from "react";
import { ArrowUpRight, Filter, Layers } from "lucide-react";
import { Link } from "react-router-dom";
import type { MarketCode } from "@/config/markets";
import { buildStockWorkstationPath } from "@/config/routes";
import { fetchMarketScreener } from "@/lib/api-client";
import { formatCompactMonetary, formatCurrency } from "@/lib/formatters";
import type { MarketScreenerResponse } from "@/types/stocks";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";

interface MarketScreenerPanelProps {
  market: MarketCode;
}

export function MarketScreenerPanel({ market }: MarketScreenerPanelProps) {
  const [sector, setSector] = useState("ALL");
  const [maxPe, setMaxPe] = useState("");
  const [minRoe, setMinRoe] = useState("");
  const [sortBy, setSortBy] = useState("market_cap");
  const [data, setData] = useState<MarketScreenerResponse | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setSector("ALL");
  }, [market]);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    fetchMarketScreener(
      market,
      {
        sector,
        max_pe: maxPe.trim() || undefined,
        min_roe: minRoe.trim() || undefined,
        sort_by: sortBy,
        sort_dir: "desc",
      },
      controller.signal,
    )
      .then((res) => {
        if (!controller.signal.aborted) {
          setData(
            res && Array.isArray(res.items) && Array.isArray(res.sector_breadth) ? res : null,
          );
        }
      })
      .catch(() => {
        if (!controller.signal.aborted) setData(null);
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [market, sector, maxPe, minRoe, sortBy]);

  return (
    <div className="space-y-4">
      {/* Sector Performance & Breadth Grid */}
      {data && Array.isArray(data.sector_breadth) && data.sector_breadth.length > 0 && (
        <Card className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Layers className="h-4 w-4 text-brand" aria-hidden="true" />
              <h2 className="text-sm font-semibold text-ink">
                Sector Breadth &amp; Performance ({market} · {data.currency})
              </h2>
            </div>
            <Badge variant={data.provenance.is_sample ? "warning" : "bull"}>
              {data.provenance.is_sample ? "SAMPLE" : data.provenance.data_mode}
            </Badge>
          </div>
          <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-4">
            {data.sector_breadth.map((sb) => {
              const avg = sb.avg_change_percent ? Number(sb.avg_change_percent) : 0;
              return (
                <button
                  key={sb.sector}
                  type="button"
                  onClick={() => setSector((prev) => (prev === sb.sector ? "ALL" : sb.sector))}
                  className={`rounded-xl border p-3 text-left transition-colors ${
                    sector === sb.sector
                      ? "border-brand bg-brand/10"
                      : "border-line bg-surface-muted/30 hover:border-brand/40"
                  }`}
                >
                  <div className="flex items-center justify-between gap-1">
                    <span className="truncate text-xs font-semibold text-ink">{sb.sector}</span>
                    <span
                      className={`font-mono text-xs font-semibold tabular-nums ${
                        avg > 0 ? "text-bull" : avg < 0 ? "text-bear" : "text-ink-muted"
                      }`}
                    >
                      {sb.avg_change_percent !== null
                        ? `${avg > 0 ? "+" : ""}${avg.toFixed(2)}%`
                        : "—"}
                    </span>
                  </div>
                  <div className="mt-1 flex items-center justify-between text-[10px] text-ink-muted">
                    <span>{sb.count} equities</span>
                    <span className="font-mono">
                      <span className="text-bull">▲{sb.advancers}</span> /{" "}
                      <span className="text-bear">▼{sb.decliners}</span>
                    </span>
                  </div>
                </button>
              );
            })}
          </div>
        </Card>
      )}

      {/* Market-Scoped Stock Screener */}
      <Card className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <Filter className="h-4 w-4 text-brand" aria-hidden="true" />
            <h2 className="text-sm font-semibold text-ink">
              Stock Screener ({market === "IN" ? "India · INR ₹" : "US · USD $"})
            </h2>
          </div>
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <label className="flex items-center gap-1.5">
              <span className="text-ink-muted">Sector</span>
              <select
                value={sector}
                onChange={(e) => setSector(e.target.value)}
                className="rounded-lg border border-line bg-surface px-2 py-1 text-xs text-ink"
              >
                <option value="ALL">All Sectors</option>
                {(data?.available_sectors ?? []).map((sec) => (
                  <option key={sec} value={sec}>
                    {sec}
                  </option>
                ))}
              </select>
            </label>
            <label className="flex items-center gap-1.5">
              <span className="text-ink-muted">Max P/E</span>
              <input
                type="number"
                min="1"
                step="1"
                value={maxPe}
                onChange={(e) => setMaxPe(e.target.value)}
                placeholder="Any"
                className="w-16 rounded-lg border border-line bg-surface px-2 py-1 font-mono text-xs text-ink"
              />
            </label>
            <label className="flex items-center gap-1.5">
              <span className="text-ink-muted">Min ROE %</span>
              <input
                type="number"
                step="1"
                value={minRoe}
                onChange={(e) => setMinRoe(e.target.value)}
                placeholder="Any"
                className="w-16 rounded-lg border border-line bg-surface px-2 py-1 font-mono text-xs text-ink"
              />
            </label>
            <label className="flex items-center gap-1.5">
              <span className="text-ink-muted">Sort</span>
              <select
                value={sortBy}
                onChange={(e) => setSortBy(e.target.value)}
                className="rounded-lg border border-line bg-surface px-2 py-1 text-xs text-ink"
              >
                <option value="market_cap">Market Cap</option>
                <option value="change_percent">Daily %</option>
                <option value="roe_pct">ROE %</option>
                <option value="pe_ratio">P/E Ratio</option>
                <option value="revenue_growth_yoy_pct">Rev Growth %</option>
              </select>
            </label>
          </div>
        </div>

        {loading && !data ? (
          <p className="text-xs text-ink-muted">Running {market} equity screen…</p>
        ) : !data || data.items.length === 0 ? (
          <p className="rounded-lg border border-dashed border-line py-6 text-center text-xs text-ink-muted">
            No {market} equities matched the selected screener criteria.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-left text-xs">
              <thead>
                <tr className="border-b border-line text-[11px] text-ink-muted">
                  <th className="py-2 pr-3 font-semibold text-ink">Symbol</th>
                  <th className="px-2.5 py-2 font-semibold">Sector</th>
                  <th className="px-2.5 py-2 text-right font-semibold">Price</th>
                  <th className="px-2.5 py-2 text-right font-semibold">Change</th>
                  <th className="px-2.5 py-2 text-right font-semibold">Market Cap</th>
                  <th className="px-2.5 py-2 text-right font-semibold">P/E</th>
                  <th className="px-2.5 py-2 text-right font-semibold">ROE %</th>
                  <th className="pl-2.5 py-2 text-right font-semibold">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line/60 font-mono tabular-nums">
                {data.items.map((item) => {
                  const chg = item.change_percent ? Number(item.change_percent) : 0;
                  return (
                    <tr key={item.instrument_id} className="hover:bg-surface-muted/30">
                      <td className="py-2.5 pr-3 font-sans">
                        <div className="font-semibold text-ink">
                          {item.symbol}{" "}
                          <span className="font-mono text-[10px] text-ink-muted">
                            {item.exchange}
                          </span>
                        </div>
                        <div className="max-w-[180px] truncate text-[11px] text-ink-muted">
                          {item.name}
                        </div>
                      </td>
                      <td className="px-2.5 py-2.5 font-sans text-ink-muted">
                        {item.sector ?? "—"}
                      </td>
                      <td className="px-2.5 py-2.5 text-right font-semibold text-ink">
                        {formatCurrency(item.latest_close, item.currency)}
                      </td>
                      <td
                        className={`px-2.5 py-2.5 text-right font-semibold ${
                          chg > 0 ? "text-bull" : chg < 0 ? "text-bear" : "text-ink-muted"
                        }`}
                      >
                        {item.change_percent !== null
                          ? `${chg > 0 ? "+" : ""}${chg.toFixed(2)}%`
                          : "—"}
                      </td>
                      <td className="px-2.5 py-2.5 text-right">
                        {formatCompactMonetary(item.market_cap, item.currency)}
                      </td>
                      <td className="px-2.5 py-2.5 text-right">
                        {item.pe_ratio ? `${Number(item.pe_ratio).toFixed(1)}x` : "N/A"}
                      </td>
                      <td className="px-2.5 py-2.5 text-right">
                        {item.roe_pct ? `${Number(item.roe_pct).toFixed(1)}%` : "N/A"}
                      </td>
                      <td className="pl-2.5 py-2.5 text-right font-sans">
                        <Link
                          to={buildStockWorkstationPath(item.symbol, {
                            exchange: item.exchange,
                            market: item.market,
                          })}
                          className="inline-flex items-center gap-1 rounded-lg border border-brand/40 bg-brand/10 px-2.5 py-1 text-[11px] font-semibold text-brand hover:bg-brand/20"
                        >
                          Research
                          <ArrowUpRight className="h-3 w-3" aria-hidden="true" />
                        </Link>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
}
