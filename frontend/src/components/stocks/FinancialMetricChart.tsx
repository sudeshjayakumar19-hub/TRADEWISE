import type { CurrencyCode } from "@/config/markets";
import { formatCompactMonetary, formatCurrency } from "@/lib/formatters";
import { Card } from "@/components/ui/Card";

export interface MetricSeriesSpec {
  key: string;
  label: string;
  colorClass: string;
  fill: string;
  values: (number | null)[];
}

interface FinancialMetricChartProps {
  title: string;
  subtitle?: string;
  labels: string[];
  series: MetricSeriesSpec[];
  unitKind: "monetary" | "per_share" | "percent";
  currency: CurrencyCode;
}

function formatAxisValue(
  val: number | null,
  unitKind: "monetary" | "per_share" | "percent",
  currency: CurrencyCode,
): string {
  if (val === null || !Number.isFinite(val)) return "N/A";
  if (unitKind === "percent") return `${val.toFixed(1)}%`;
  if (unitKind === "per_share") return formatCurrency(val.toFixed(2), currency);
  return formatCompactMonetary(val.toFixed(2), currency);
}

export function FinancialMetricChart({
  title,
  subtitle,
  labels,
  series,
  unitKind,
  currency,
}: FinancialMetricChartProps) {
  const numericValues = series.flatMap((s) =>
    s.values.filter((v): v is number => v !== null && Number.isFinite(v)),
  );
  const hasData = labels.length > 0 && numericValues.length > 0;

  if (!hasData) {
    return (
      <Card className="flex flex-col justify-between space-y-2 p-4">
        <div>
          <h4 className="text-xs font-semibold text-ink">{title}</h4>
          {subtitle && <p className="text-[11px] text-ink-muted">{subtitle}</p>}
        </div>
        <div className="flex h-36 items-center justify-center rounded-lg border border-dashed border-line bg-surface-muted/30 text-xs text-ink-muted">
          Data unavailable for selected period
        </div>
      </Card>
    );
  }

  const maxAbs = Math.max(
    ...numericValues.map((v) => Math.abs(v)),
    1,
  );
  const hasNegative = numericValues.some((v) => v < 0);
  const chartHeight = 128;
  const zeroY = hasNegative ? Math.round(chartHeight * 0.68) : chartHeight - 8;
  const usableTop = zeroY - 12;
  const usableBottom = chartHeight - zeroY - 8;
  const groupWidth = 100 / Math.max(labels.length, 1);
  const barCount = Math.max(series.length, 1);

  return (
    <Card className="space-y-3 p-4">
      <div className="flex items-start justify-between gap-2">
        <div>
          <h4 className="text-xs font-semibold text-ink">{title}</h4>
          {subtitle && <p className="text-[11px] text-ink-muted">{subtitle}</p>}
        </div>
        <div className="flex flex-wrap items-center justify-end gap-2">
          {series.map((s) => (
            <span key={s.key} className="inline-flex items-center gap-1 text-[10px] text-ink-muted">
              <span
                className="h-2 w-2 rounded-sm"
                style={{ backgroundColor: s.fill }}
                aria-hidden="true"
              />
              {s.label}
            </span>
          ))}
        </div>
      </div>

      <div className="w-full overflow-hidden">
        <svg
          viewBox={`0 0 320 ${chartHeight + 26}`}
          className="h-40 w-full"
          role="img"
          aria-label={`${title} historical bar chart`}
        >
          {/* Baseline / zero axis */}
          <line
            x1="0"
            y1={zeroY}
            x2="320"
            y2={zeroY}
            stroke="currentColor"
            strokeOpacity="0.18"
            strokeWidth="1"
          />

          {labels.map((lbl, groupIdx) => {
            const groupLeft = (groupIdx * groupWidth * 320) / 100;
            const groupW = (groupWidth * 320) / 100;
            const innerPad = Math.max(4, groupW * 0.14);
            const availW = Math.max(8, groupW - innerPad * 2);
            const singleBarW = Math.max(4, (availW - (barCount - 1) * 3) / barCount);

            return (
              <g key={lbl}>
                {series.map((s, sIdx) => {
                  const val = s.values[groupIdx] ?? null;
                  if (val === null || !Number.isFinite(val)) return null;
                  const x = groupLeft + innerPad + sIdx * (singleBarW + 3);
                  if (val >= 0) {
                    const h = Math.max(2, (val / maxAbs) * usableTop);
                    const y = zeroY - h;
                    return (
                      <rect
                        key={s.key}
                        x={x}
                        y={y}
                        width={singleBarW}
                        height={h}
                        rx="2"
                        fill={s.fill}
                        fillOpacity="0.9"
                      >
                        <title>
                          {`${lbl} · ${s.label}: ${formatAxisValue(val, unitKind, currency)}`}
                        </title>
                      </rect>
                    );
                  }
                  const h = Math.max(2, (Math.abs(val) / maxAbs) * Math.max(usableBottom, 16));
                  return (
                    <rect
                      key={s.key}
                      x={x}
                      y={zeroY}
                      width={singleBarW}
                      height={h}
                      rx="2"
                      fill="#F43F5E"
                      fillOpacity="0.85"
                    >
                      <title>
                        {`${lbl} · ${s.label}: ${formatAxisValue(val, unitKind, currency)}`}
                      </title>
                    </rect>
                  );
                })}
                <text
                  x={groupLeft + groupW / 2}
                  y={chartHeight + 18}
                  textAnchor="middle"
                  className="fill-ink-muted text-[9px] font-mono"
                >
                  {lbl.replace("FY20", "FY").replace(" ", "\u00A0")}
                </text>
              </g>
            );
          })}
        </svg>
      </div>

      {/* Latest value readout footer */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-line/70 pt-2 text-[11px]">
        <span className="text-ink-muted">Latest ({labels[labels.length - 1]})</span>
        <div className="flex flex-wrap items-center gap-3 font-mono font-semibold tabular-nums text-ink">
          {series.map((s) => (
            <span key={s.key}>
              {s.label}: {formatAxisValue(s.values[s.values.length - 1] ?? null, unitKind, currency)}
            </span>
          ))}
        </div>
      </div>
    </Card>
  );
}
