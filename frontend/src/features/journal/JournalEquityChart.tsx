import type { CurrencyCode } from "@/config/markets";
import { formatCurrency } from "@/lib/formatters";
import type { EquityCurvePoint } from "@/types/journal";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";

interface JournalEquityChartProps {
  points: EquityCurvePoint[];
  currency: CurrencyCode | null;
  note: string | null;
}

export function JournalEquityChart({ points, currency, note }: JournalEquityChartProps) {
  if (!currency || points.length === 0) {
    return (
      <Card className="space-y-2 p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-sm font-bold text-ink">Recorded Performance Curve</h2>
          <Badge variant="neutral">Completed Trades Only</Badge>
        </div>
        <p className="rounded-xl border border-line bg-surface-muted/50 p-4 text-xs leading-relaxed text-ink-muted">
          {note ??
            "No completed trades with recorded P&L in a single currency yet. Select India (INR) or US (USD) and record completed trades to plot your cumulative journal curve."}
        </p>
      </Card>
    );
  }

  const width = 680;
  const height = 220;
  const padX = 56;
  const padY = 24;

  const series = [
    { label: "Start", value: 0, symbol: "Start", source: "START" as const },
    ...points.map((pt) => ({
      label: new Date(pt.recorded_at).toLocaleDateString(undefined, {
        month: "short",
        day: "numeric",
      }),
      value: Number(pt.cumulative_pnl),
      symbol: pt.symbol,
      source: pt.source_type,
    })),
  ];

  const values = series.map((s) => s.value);
  const rawMin = Math.min(...values, 0);
  const rawMax = Math.max(...values, 0);
  const span = rawMax - rawMin || 1;
  const minVal = rawMin - span * 0.1;
  const maxVal = rawMax + span * 0.1;

  const xFor = (idx: number) =>
    padX + (idx / Math.max(1, series.length - 1)) * (width - padX * 2);
  const yFor = (val: number) =>
    height - padY - ((val - minVal) / (maxVal - minVal || 1)) * (height - padY * 2);

  const zeroY = yFor(0);
  const pathD = series
    .map((pt, idx) => `${idx === 0 ? "M" : "L"} ${xFor(idx).toFixed(1)} ${yFor(pt.value).toFixed(1)}`)
    .join(" ");

  const latestVal = series[series.length - 1]?.value ?? 0;
  const strokeColor = latestVal >= 0 ? "var(--color-bull, #10b981)" : "var(--color-bear, #ef4444)";

  return (
    <Card className="space-y-3 p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-sm font-bold text-ink">
            Cumulative Recorded P&amp;L Curve ({currency})
          </h2>
          <p className="text-[11px] text-ink-muted">
            Built strictly from {points.length} completed journal record
            {points.length === 1 ? "" : "s"} with valid P&amp;L · Open entries excluded
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Badge variant={latestVal >= 0 ? "bull" : "warning"}>
            Net: {latestVal > 0 ? "+" : ""}
            {formatCurrency(latestVal, currency)}
          </Badge>
          <Badge variant="neutral">{currency} Only</Badge>
        </div>
      </div>

      <div className="w-full overflow-x-auto">
        <svg
          role="img"
          aria-label={`Cumulative recorded P&L chart in ${currency}`}
          viewBox={`0 0 ${width} ${height}`}
          className="h-52 w-full min-w-[420px]"
        >
          {/* Zero baseline */}
          <line
            x1={padX}
            y1={zeroY}
            x2={width - padX}
            y2={zeroY}
            stroke="currentColor"
            strokeOpacity={0.25}
            strokeDasharray="4 4"
          />
          <text
            x={padX - 6}
            y={zeroY + 4}
            textAnchor="end"
            fontSize="10"
            fill="currentColor"
            fillOpacity={0.6}
          >
            0
          </text>
          <text
            x={padX - 6}
            y={padY + 4}
            textAnchor="end"
            fontSize="10"
            fill="currentColor"
            fillOpacity={0.6}
          >
            {Math.round(maxVal)}
          </text>
          <text
            x={padX - 6}
            y={height - padY + 4}
            textAnchor="end"
            fontSize="10"
            fill="currentColor"
            fillOpacity={0.6}
          >
            {Math.round(minVal)}
          </text>

          {/* Cumulative line */}
          <path
            d={pathD}
            fill="none"
            stroke={strokeColor}
            strokeWidth={2.5}
            strokeLinejoin="round"
            strokeLinecap="round"
          />

          {/* Recorded points */}
          {series.map((pt, idx) => (
            <g key={`${pt.symbol}-${idx}`}>
              <circle
                cx={xFor(idx)}
                cy={yFor(pt.value)}
                r={idx === 0 ? 3 : 4.5}
                fill={pt.source === "PAPER_TRADE" ? "#0ea5e9" : strokeColor}
                stroke="white"
                strokeWidth={1.5}
              >
                <title>
                  {pt.symbol} ({pt.label}): {formatCurrency(pt.value, currency)}
                </title>
              </circle>
            </g>
          ))}
        </svg>
      </div>

      <div className="flex flex-wrap items-center gap-4 text-[11px] text-ink-muted">
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-full bg-bull" />
          Manual recorded point
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-full bg-sky-500" />
          Linked simulated paper execution
        </span>
      </div>
    </Card>
  );
}
