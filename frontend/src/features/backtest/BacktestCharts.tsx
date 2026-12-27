import { useEffect, useRef } from "react";
import {
  createChart,
  type IChartApi,
  type SeriesMarker,
  type Time,
  type UTCTimestamp,
} from "lightweight-charts";
import type { CurrencyCode } from "@/config/markets";
import { useTheme } from "@/context/ThemeContext";
import { formatCurrency, formatHistoricalDate } from "@/lib/formatters";
import { CHART_PALETTES } from "@/styles/chart-themes";
import type {
  BacktestChartMarker,
  BacktestEquityPoint,
  BacktestPriceCandle,
  BacktestProvenance,
} from "@/types/backtest";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";

interface BacktestChartsProps {
  symbol: string;
  exchange: string;
  currency: CurrencyCode;
  initialCapital: string;
  candles: BacktestPriceCandle[];
  markers: BacktestChartMarker[];
  equityCurve: BacktestEquityPoint[];
  provenance: BacktestProvenance;
}

export function BacktestCharts({
  symbol,
  exchange,
  currency,
  initialCapital,
  candles,
  markers,
  equityCurve,
  provenance,
}: BacktestChartsProps) {
  const { resolvedTheme } = useTheme();
  const priceContainerRef = useRef<HTMLDivElement | null>(null);

  // Historical Candlestick Price Chart with Entry/Exit Markers (TradingView Lightweight Charts)
  useEffect(() => {
    const container = priceContainerRef.current;
    if (!container || candles.length === 0) return;

    const palette = CHART_PALETTES[resolvedTheme];
    let chart: IChartApi | null = null;
    try {
      chart = createChart(container, {
        ...palette.options,
        width: container.clientWidth || 640,
        height: 320,
      });

      const series = chart.addCandlestickSeries({
        upColor: palette.upColor,
        downColor: palette.downColor,
        borderUpColor: palette.upColor,
        borderDownColor: palette.downColor,
        wickUpColor: palette.upColor,
        wickDownColor: palette.downColor,
      });

      series.setData(
        candles.map((c) => ({
          time: c.time as UTCTimestamp,
          open: Number(c.open),
          high: Number(c.high),
          low: Number(c.low),
          close: Number(c.close),
        })),
      );

      if (markers.length > 0 && typeof series.setMarkers === "function") {
        const lwMarkers: SeriesMarker<Time>[] = markers.map((m) => ({
          time: m.time as UTCTimestamp,
          position: m.position,
          color: m.action === "BUY" ? "#10b981" : "#ef4444",
          shape: m.action === "BUY" ? "arrowUp" : "arrowDown",
          text: m.label,
        }));
        series.setMarkers(lwMarkers);
      }

      chart.timeScale().fitContent();

      const observer = new ResizeObserver(() => {
        if (chart && container) {
          chart.applyOptions({ width: container.clientWidth || 640 });
        }
      });
      observer.observe(container);

      return () => {
        observer.disconnect();
        chart?.remove();
      };
    } catch {
      return undefined;
    }
  }, [candles, markers, resolvedTheme]);

  // SVG Equity & Drawdown geometry
  const svgW = 640;
  const svgH = 200;
  const padX = 58;
  const padY = 22;

  const initCapNum = Number(initialCapital);
  const eqValues = equityCurve.map((p) => Number(p.equity));
  const eqMinRaw = Math.min(...eqValues, initCapNum);
  const eqMaxRaw = Math.max(...eqValues, initCapNum);
  const eqSpan = eqMaxRaw - eqMinRaw || 1;
  const eqMin = eqMinRaw - eqSpan * 0.08;
  const eqMax = eqMaxRaw + eqSpan * 0.08;

  const xFor = (idx: number) =>
    padX + (idx / Math.max(1, equityCurve.length - 1)) * (svgW - padX * 2);
  const yForEq = (val: number) =>
    svgH - padY - ((val - eqMin) / (eqMax - eqMin || 1)) * (svgH - padY * 2);

  const eqPath = equityCurve
    .map((pt, idx) => `${idx === 0 ? "M" : "L"} ${xFor(idx).toFixed(1)} ${yForEq(Number(pt.equity)).toFixed(1)}`)
    .join(" ");

  const finalEq = eqValues[eqValues.length - 1] ?? initCapNum;
  const eqColor = finalEq >= initCapNum ? "#10b981" : "#ef4444";

  const ddValues = equityCurve.map((p) => Number(p.drawdown_percent));
  const maxDdVal = Math.max(...ddValues, 1);
  const yForDd = (dd: number) => padY + (dd / maxDdVal) * (svgH - padY * 2);
  const ddLinePath = equityCurve
    .map((pt, idx) => `${idx === 0 ? "M" : "L"} ${xFor(idx).toFixed(1)} ${yForDd(Number(pt.drawdown_percent)).toFixed(1)}`)
    .join(" ");
  const ddAreaPath =
    equityCurve.length > 1
      ? `${ddLinePath} L ${xFor(equityCurve.length - 1).toFixed(1)} ${padY} L ${xFor(0).toFixed(1)} ${padY} Z`
      : "";

  return (
    <div className="space-y-5">
      {/* 1. Price Chart with Entry / Exit Markers */}
      <Card className="space-y-3 p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="text-sm font-bold text-ink">
              Historical Price Chart &amp; Entry/Exit Markers — {symbol} ({exchange} · {currency})
            </h3>
            <p className="text-[11px] text-ink-muted">
              Green up-arrows mark simulated BUY fills (next-candle open); red down-arrows mark
              simulated SELL / end-of-window exits.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant="warning">
              HISTORICAL SAMPLE DATA · As of {formatHistoricalDate(provenance.data_as_of)}
            </Badge>
            <Badge variant="neutral">{markers.length / 2} Round-Trip Trade(s)</Badge>
          </div>
        </div>

        <div
          ref={priceContainerRef}
          aria-label={`Historical candlestick chart with entry and exit markers for ${symbol}`}
          className="h-[320px] w-full overflow-hidden rounded-xl border border-line"
        />
      </Card>

      {/* 2. Equity Curve & Drawdown Chart side-by-side */}
      <div className="grid gap-5 lg:grid-cols-2">
        <Card className="space-y-3 p-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="text-sm font-bold text-ink">Portfolio Equity Curve ({currency})</h3>
              <p className="text-[11px] text-ink-muted">
                Mark-to-market simulated cash + equity value across {equityCurve.length} candles
              </p>
            </div>
            <Badge variant={finalEq >= initCapNum ? "bull" : "warning"}>
              Final: {formatCurrency(finalEq, currency)}
            </Badge>
          </div>

          {equityCurve.length > 0 ? (
            <svg
              role="img"
              aria-label={`Simulated portfolio equity curve in ${currency}`}
              viewBox={`0 0 ${svgW} ${svgH}`}
              className="h-48 w-full"
            >
              {/* Initial capital dashed baseline */}
              <line
                x1={padX}
                y1={yForEq(initCapNum)}
                x2={svgW - padX}
                y2={yForEq(initCapNum)}
                stroke="currentColor"
                strokeOpacity={0.25}
                strokeDasharray="4 4"
              />
              <text
                x={padX - 6}
                y={padY + 4}
                textAnchor="end"
                fontSize="10"
                fill="currentColor"
                fillOpacity={0.65}
              >
                {Math.round(eqMax).toLocaleString()}
              </text>
              <text
                x={padX - 6}
                y={svgH - padY + 4}
                textAnchor="end"
                fontSize="10"
                fill="currentColor"
                fillOpacity={0.65}
              >
                {Math.round(eqMin).toLocaleString()}
              </text>
              <path
                d={eqPath}
                fill="none"
                stroke={eqColor}
                strokeWidth={2.25}
                strokeLinejoin="round"
                strokeLinecap="round"
              />
            </svg>
          ) : (
            <p className="text-xs text-ink-muted">No equity curve points available.</p>
          )}
        </Card>

        <Card className="space-y-3 p-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="text-sm font-bold text-ink">Portfolio Drawdown Curve (%)</h3>
              <p className="text-[11px] text-ink-muted">
                Percentage decline from prior equity peak during the historical window
              </p>
            </div>
            <Badge variant="warning">Max DD: −{maxDdVal.toFixed(2)}%</Badge>
          </div>

          {equityCurve.length > 0 ? (
            <svg
              role="img"
              aria-label="Simulated portfolio drawdown chart"
              viewBox={`0 0 ${svgW} ${svgH}`}
              className="h-48 w-full"
            >
              <line
                x1={padX}
                y1={padY}
                x2={svgW - padX}
                y2={padY}
                stroke="currentColor"
                strokeOpacity={0.25}
              />
              <text
                x={padX - 6}
                y={padY + 4}
                textAnchor="end"
                fontSize="10"
                fill="currentColor"
                fillOpacity={0.65}
              >
                0%
              </text>
              <text
                x={padX - 6}
                y={svgH - padY + 4}
                textAnchor="end"
                fontSize="10"
                fill="currentColor"
                fillOpacity={0.65}
              >
                -{maxDdVal.toFixed(1)}%
              </text>
              {ddAreaPath && <path d={ddAreaPath} fill="#ef4444" fillOpacity={0.18} />}
              <path
                d={ddLinePath}
                fill="none"
                stroke="#ef4444"
                strokeWidth={2}
                strokeLinejoin="round"
                strokeLinecap="round"
              />
            </svg>
          ) : (
            <p className="text-xs text-ink-muted">No drawdown points available.</p>
          )}
        </Card>
      </div>
    </div>
  );
}
