import { useEffect, useMemo, useRef, useState } from "react";
import {
  createChart,
  LineStyle,
  type IChartApi,
  type UTCTimestamp,
} from "lightweight-charts";
import { BarChart3, CandlestickChart as CandlestickIcon, Info, LineChart, Lock } from "lucide-react";
import { useTheme } from "@/context/ThemeContext";
import type { StreamTransportMode } from "@/hooks/useMarketStream";
import { cn } from "@/lib/cn";
import { formatCurrency, formatHistoricalDate, formatVolume } from "@/lib/formatters";
import { CHART_PALETTES } from "@/styles/chart-themes";
import type {
  CandleInterval,
  CandlePoint,
  CandleRange,
  CandleSeriesResponse,
  IndicatorKey,
  IndicatorSeries,
  QuoteSnapshotResponse,
} from "@/types/market";
import { DataSourceBadge } from "@/components/charts/DataSourceBadge";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";

type ChartStyle = "candlestick" | "line";

const INTERVALS: { value: CandleInterval; label: string; isIntraday: boolean }[] = [
  { value: "1m", label: "1m", isIntraday: true },
  { value: "5m", label: "5m", isIntraday: true },
  { value: "15m", label: "15m", isIntraday: true },
  { value: "1h", label: "1h", isIntraday: true },
  { value: "1d", label: "1D", isIntraday: false },
  { value: "1w", label: "1W", isIntraday: false },
  { value: "1mo", label: "1M", isIntraday: false },
];

const RANGES: { value: CandleRange; label: string }[] = [
  { value: "1m", label: "1M" },
  { value: "3m", label: "3M" },
  { value: "6m", label: "6M" },
  { value: "1y", label: "1Y" },
  { value: "all", label: "ALL" },
];

const INDICATOR_TOGGLES: { key: IndicatorKey; label: string; group: "overlay" | "oscillator" }[] = [
  { key: "sma", label: "SMA (20)", group: "overlay" },
  { key: "ema", label: "EMA (20)", group: "overlay" },
  { key: "bbands", label: "Bollinger Bands", group: "overlay" },
  { key: "vwap", label: "VWAP", group: "overlay" },
  { key: "rsi", label: "RSI (14)", group: "oscillator" },
  { key: "macd", label: "MACD (12,26,9)", group: "oscillator" },
  { key: "atr", label: "ATR (14)", group: "oscillator" },
];

interface InteractiveChartProps {
  instrumentName: string;
  candleData: CandleSeriesResponse | null;
  indicators: IndicatorSeries[];
  enabledIndicators: IndicatorKey[];
  onToggleIndicator: (key: IndicatorKey) => void;
  interval: CandleInterval;
  onIntervalChange: (interval: CandleInterval) => void;
  range: CandleRange;
  onRangeChange: (range: CandleRange) => void;
  loading: boolean;
  supportsIntraday?: boolean;
  streamTransportMode?: StreamTransportMode;
  liveQuote?: QuoteSnapshotResponse | null;
}

function toUtcTime(unixSeconds: number): UTCTimestamp {
  return unixSeconds as UTCTimestamp;
}

export function InteractiveChart({
  instrumentName,
  candleData,
  indicators,
  enabledIndicators,
  onToggleIndicator,
  interval,
  onIntervalChange,
  range,
  onRangeChange,
  loading,
  supportsIntraday = false,
  streamTransportMode,
  liveQuote = null,
}: InteractiveChartProps) {
  const { resolvedTheme } = useTheme();
  const [chartStyle, setChartStyle] = useState<ChartStyle>("candlestick");
  const [showVolume, setShowVolume] = useState(true);
  const [hoveredCandle, setHoveredCandle] = useState<CandlePoint | null>(null);

  const mainContainerRef = useRef<HTMLDivElement | null>(null);
  const rsiContainerRef = useRef<HTMLDivElement | null>(null);
  const macdContainerRef = useRef<HTMLDivElement | null>(null);

  const candleByTime = useMemo(() => {
    const map = new Map<number, CandlePoint>();
    for (const c of candleData?.candles ?? []) {
      map.set(c.time, c);
    }
    return map;
  }, [candleData]);

  const indicatorByKey = useMemo(() => {
    const map = new Map<IndicatorKey, IndicatorSeries>();
    for (const ind of indicators) {
      map.set(ind.key, ind);
    }
    return map;
  }, [indicators]);

  const activeBar = hoveredCandle ?? candleData?.candles[candleData.candles.length - 1] ?? null;

  // Main Candlestick / Line + Volume + Overlay Indicators chart
  useEffect(() => {
    const container = mainContainerRef.current;
    if (!container || !candleData || candleData.candles.length === 0) {
      return;
    }

    const palette = CHART_PALETTES[resolvedTheme];
    const isIntraday = ["1m", "5m", "15m", "1h"].includes(interval);
    let chart: IChartApi | null = null;
    try {
      chart = createChart(container, {
        ...palette.options,
        timeScale: {
          ...palette.options.timeScale,
          timeVisible: isIntraday,
        },
        width: container.clientWidth || 640,
        height: 370,
      });
    } catch {
      // Canvas context may be unavailable in headless test environments (jsdom).
      return;
    }

    if (chartStyle === "candlestick") {
      const series = chart.addCandlestickSeries({
        upColor: palette.upColor,
        downColor: palette.downColor,
        borderVisible: false,
        wickUpColor: palette.upColor,
        wickDownColor: palette.downColor,
      });
      series.setData(
        candleData.candles.map((c) => ({
          time: toUtcTime(c.time),
          open: Number(c.open),
          high: Number(c.high),
          low: Number(c.low),
          close: Number(c.close),
        })),
      );
    } else {
      const lineSeries = chart.addLineSeries({
        color: palette.lineColor,
        lineWidth: 2,
      });
      lineSeries.setData(
        candleData.candles.map((c) => ({
          time: toUtcTime(c.time),
          value: Number(c.close),
        })),
      );
    }

    if (showVolume) {
      const volumeSeries = chart.addHistogramSeries({
        priceFormat: { type: "volume" },
        priceScaleId: "volume",
      });
      chart.priceScale("volume").applyOptions({
        scaleMargins: { top: 0.78, bottom: 0 },
      });
      volumeSeries.setData(
        candleData.candles.map((c) => ({
          time: toUtcTime(c.time),
          value: c.volume,
          color: Number(c.close) >= Number(c.open) ? palette.volumeUp : palette.volumeDown,
        })),
      );
    }

    // Plot enabled overlay indicators
    if (enabledIndicators.includes("sma")) {
      const sma = indicatorByKey.get("sma");
      if (sma) {
        const line = chart.addLineSeries({
          color: palette.smaColor,
          lineWidth: 2,
          priceLineVisible: false,
        });
        line.setData(
          sma.series
            .filter((p) => p.values.value !== null && p.values.value !== undefined)
            .map((p) => ({ time: toUtcTime(p.time), value: p.values.value as number })),
        );
      }
    }

    if (enabledIndicators.includes("ema")) {
      const ema = indicatorByKey.get("ema");
      if (ema) {
        const line = chart.addLineSeries({
          color: palette.emaColor,
          lineWidth: 2,
          priceLineVisible: false,
        });
        line.setData(
          ema.series
            .filter((p) => p.values.value !== null && p.values.value !== undefined)
            .map((p) => ({ time: toUtcTime(p.time), value: p.values.value as number })),
        );
      }
    }

    if (enabledIndicators.includes("bbands")) {
      const bb = indicatorByKey.get("bbands");
      if (bb) {
        const upper = chart.addLineSeries({
          color: palette.bbUpperColor,
          lineWidth: 1,
          priceLineVisible: false,
        });
        const middle = chart.addLineSeries({
          color: palette.bbMiddleColor,
          lineWidth: 1,
          lineStyle: LineStyle.Dashed,
          priceLineVisible: false,
        });
        const lower = chart.addLineSeries({
          color: palette.bbLowerColor,
          lineWidth: 1,
          priceLineVisible: false,
        });
        upper.setData(
          bb.series
            .filter((p) => p.values.upper !== null && p.values.upper !== undefined)
            .map((p) => ({ time: toUtcTime(p.time), value: p.values.upper as number })),
        );
        middle.setData(
          bb.series
            .filter((p) => p.values.middle !== null && p.values.middle !== undefined)
            .map((p) => ({ time: toUtcTime(p.time), value: p.values.middle as number })),
        );
        lower.setData(
          bb.series
            .filter((p) => p.values.lower !== null && p.values.lower !== undefined)
            .map((p) => ({ time: toUtcTime(p.time), value: p.values.lower as number })),
        );
      }
    }

    if (enabledIndicators.includes("vwap")) {
      const vwap = indicatorByKey.get("vwap");
      if (vwap) {
        const line = chart.addLineSeries({
          color: palette.vwapColor,
          lineWidth: 2,
          lineStyle: LineStyle.Dotted,
          priceLineVisible: false,
        });
        line.setData(
          vwap.series
            .filter((p) => p.values.value !== null && p.values.value !== undefined)
            .map((p) => ({ time: toUtcTime(p.time), value: p.values.value as number })),
        );
      }
    }

    chart.subscribeCrosshairMove((param) => {
      if (!param.time || typeof param.time !== "number") {
        setHoveredCandle(null);
        return;
      }
      const match = candleByTime.get(param.time);
      setHoveredCandle(match ?? null);
    });

    chart.timeScale().fitContent();

    let resizeObserver: ResizeObserver | null = null;
    if (typeof ResizeObserver !== "undefined") {
      resizeObserver = new ResizeObserver((entries) => {
        for (const entry of entries) {
          if (chart && entry.contentRect.width > 0) {
            chart.applyOptions({ width: Math.floor(entry.contentRect.width) });
          }
        }
      });
      resizeObserver.observe(container);
    }

    return () => {
      resizeObserver?.disconnect();
      chart?.remove();
    };
  }, [
    candleData,
    candleByTime,
    chartStyle,
    showVolume,
    enabledIndicators,
    indicatorByKey,
    resolvedTheme,
    interval,
  ]);

  // RSI Oscillator sub-chart
  const rsiSeries = enabledIndicators.includes("rsi") ? indicatorByKey.get("rsi") : undefined;
  useEffect(() => {
    const container = rsiContainerRef.current;
    if (!container || !rsiSeries) return;

    const palette = CHART_PALETTES[resolvedTheme];
    let chart: IChartApi | null = null;
    try {
      chart = createChart(container, {
        ...palette.options,
        width: container.clientWidth || 640,
        height: 140,
      });
    } catch {
      return;
    }

    const line = chart.addLineSeries({
      color: palette.rsiColor,
      lineWidth: 2,
      priceLineVisible: false,
    });
    const points = rsiSeries.series
      .filter((p) => p.values.value !== null && p.values.value !== undefined)
      .map((p) => ({ time: toUtcTime(p.time), value: p.values.value as number }));
    line.setData(points);

    if (points.length > 0) {
      line.createPriceLine({
        price: 70,
        color: palette.downColor,
        lineWidth: 1,
        lineStyle: LineStyle.Dashed,
        axisLabelVisible: true,
        title: "70",
      });
      line.createPriceLine({
        price: 30,
        color: palette.upColor,
        lineWidth: 1,
        lineStyle: LineStyle.Dashed,
        axisLabelVisible: true,
        title: "30",
      });
    }

    chart.timeScale().fitContent();

    let resizeObserver: ResizeObserver | null = null;
    if (typeof ResizeObserver !== "undefined") {
      resizeObserver = new ResizeObserver((entries) => {
        for (const entry of entries) {
          if (chart && entry.contentRect.width > 0) {
            chart.applyOptions({ width: Math.floor(entry.contentRect.width) });
          }
        }
      });
      resizeObserver.observe(container);
    }

    return () => {
      resizeObserver?.disconnect();
      chart?.remove();
    };
  }, [rsiSeries, resolvedTheme]);

  // MACD Oscillator sub-chart
  const macdSeries = enabledIndicators.includes("macd") ? indicatorByKey.get("macd") : undefined;
  useEffect(() => {
    const container = macdContainerRef.current;
    if (!container || !macdSeries) return;

    const palette = CHART_PALETTES[resolvedTheme];
    let chart: IChartApi | null = null;
    try {
      chart = createChart(container, {
        ...palette.options,
        width: container.clientWidth || 640,
        height: 150,
      });
    } catch {
      return;
    }

    const histSeries = chart.addHistogramSeries({ priceLineVisible: false });
    histSeries.setData(
      macdSeries.series
        .filter((p) => p.values.histogram !== null && p.values.histogram !== undefined)
        .map((p) => ({
          time: toUtcTime(p.time),
          value: p.values.histogram as number,
          color: (p.values.histogram as number) >= 0 ? palette.volumeUp : palette.volumeDown,
        })),
    );

    const macdLine = chart.addLineSeries({
      color: palette.macdColor,
      lineWidth: 2,
      priceLineVisible: false,
    });
    macdLine.setData(
      macdSeries.series
        .filter((p) => p.values.macd !== null && p.values.macd !== undefined)
        .map((p) => ({ time: toUtcTime(p.time), value: p.values.macd as number })),
    );

    const signalLine = chart.addLineSeries({
      color: palette.signalColor,
      lineWidth: 1,
      priceLineVisible: false,
    });
    signalLine.setData(
      macdSeries.series
        .filter((p) => p.values.signal !== null && p.values.signal !== undefined)
        .map((p) => ({ time: toUtcTime(p.time), value: p.values.signal as number })),
    );

    chart.timeScale().fitContent();

    let resizeObserver: ResizeObserver | null = null;
    if (typeof ResizeObserver !== "undefined") {
      resizeObserver = new ResizeObserver((entries) => {
        for (const entry of entries) {
          if (chart && entry.contentRect.width > 0) {
            chart.applyOptions({ width: Math.floor(entry.contentRect.width) });
          }
        }
      });
      resizeObserver.observe(container);
    }

    return () => {
      resizeObserver?.disconnect();
      chart?.remove();
    };
  }, [macdSeries, resolvedTheme]);

  const activeIndicators = indicators.filter((ind) => enabledIndicators.includes(ind.key));

  return (
    <Card className="min-w-0 space-y-4 overflow-hidden">
      {/* Header row with symbol, provenance badge, and style/timeframe controls */}
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="text-lg font-bold text-ink">
              {candleData ? `${candleData.symbol} · ${instrumentName}` : "Select an instrument"}
            </h2>
            {candleData && (
              <Badge variant="neutral">
                {candleData.exchange} · {candleData.currency}
              </Badge>
            )}
          </div>
          {candleData && (
            <div className="flex flex-wrap items-center gap-2 text-xs text-ink-muted">
              <DataSourceBadge provenance={liveQuote?.provenance ?? candleData.provenance} />
              {streamTransportMode && streamTransportMode !== "idle" && (
                <Badge
                  variant={
                    streamTransportMode === "websocket"
                      ? "bull"
                      : streamTransportMode === "polling"
                        ? "brand"
                        : "neutral"
                  }
                >
                  {streamTransportMode === "websocket"
                    ? "WebSocket Stream"
                    : streamTransportMode === "polling"
                      ? "REST Polling"
                      : "Sample Snapshot"}
                </Badge>
              )}
              <span className="font-mono">
                Source: {(liveQuote?.provenance ?? candleData.provenance).provider}
              </span>
            </div>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {/* Candlestick vs Line */}
          <div
            role="group"
            aria-label="Chart type"
            className="inline-flex rounded-lg border border-line bg-surface-muted p-0.5"
          >
            <button
              type="button"
              onClick={() => setChartStyle("candlestick")}
              aria-pressed={chartStyle === "candlestick"}
              className={cn(
                "inline-flex items-center gap-1 rounded-md px-2.5 py-1 text-xs font-medium",
                chartStyle === "candlestick"
                  ? "bg-surface text-ink shadow-sm"
                  : "text-ink-muted hover:text-ink",
              )}
            >
              <CandlestickIcon className="h-3.5 w-3.5" aria-hidden="true" />
              Candles
            </button>
            <button
              type="button"
              onClick={() => setChartStyle("line")}
              aria-pressed={chartStyle === "line"}
              className={cn(
                "inline-flex items-center gap-1 rounded-md px-2.5 py-1 text-xs font-medium",
                chartStyle === "line"
                  ? "bg-surface text-ink shadow-sm"
                  : "text-ink-muted hover:text-ink",
              )}
            >
              <LineChart className="h-3.5 w-3.5" aria-hidden="true" />
              Line
            </button>
          </div>

          {/* Volume toggle */}
          <button
            type="button"
            onClick={() => setShowVolume((prev) => !prev)}
            aria-pressed={showVolume}
            className={cn(
              "inline-flex items-center gap-1 rounded-lg border px-2.5 py-1.5 text-xs font-medium",
              showVolume
                ? "border-brand/40 bg-brand/10 text-brand"
                : "border-line bg-surface-muted text-ink-muted hover:text-ink",
            )}
          >
            <BarChart3 className="h-3.5 w-3.5" aria-hidden="true" />
            Volume
          </button>
        </div>
      </div>

      {/* Timeframe & Lookback Range bar */}
      <div className="space-y-2 border-y border-line py-2.5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs font-medium text-ink-muted">Interval:</span>
            <div role="group" aria-label="Candle interval" className="flex flex-wrap gap-1">
              {INTERVALS.map((item) => {
                const disabled = item.isIntraday && !supportsIntraday;
                return (
                  <button
                    key={item.value}
                    type="button"
                    disabled={disabled}
                    aria-disabled={disabled}
                    title={
                      disabled
                        ? `${item.label} intraday candles are unavailable on daily-only / historical sample providers.`
                        : `Switch candle interval to ${item.label}`
                    }
                    onClick={() => {
                      if (!disabled) onIntervalChange(item.value);
                    }}
                    aria-pressed={interval === item.value}
                    className={cn(
                      "inline-flex items-center gap-1 rounded-md px-2 py-1 text-xs font-semibold transition-colors sm:px-2.5",
                      interval === item.value
                        ? "bg-brand text-brand-foreground"
                        : disabled
                          ? "cursor-not-allowed bg-surface-muted/50 text-ink-muted/50"
                          : "bg-surface-muted text-ink-muted hover:text-ink",
                    )}
                  >
                    {disabled && <Lock className="h-2.5 w-2.5" aria-hidden="true" />}
                    {item.label}
                  </button>
                );
              })}
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs font-medium text-ink-muted">Range:</span>
            <div role="group" aria-label="Historical range" className="inline-flex gap-1">
              {RANGES.map((item) => (
                <button
                  key={item.value}
                  type="button"
                  onClick={() => onRangeChange(item.value)}
                  aria-pressed={range === item.value}
                  className={cn(
                    "rounded-md px-2 py-1 text-xs font-semibold transition-colors",
                    range === item.value
                      ? "bg-brand/15 text-brand"
                      : "text-ink-muted hover:bg-surface-muted hover:text-ink",
                  )}
                >
                  {item.label}
                </button>
              ))}
            </div>
          </div>
        </div>

        {!supportsIntraday && (
          <p className="text-[11px] text-ink-muted">
            Intraday intervals (1m–1h) require an active intraday-capable market provider.
            Historical sample datasets provide daily, weekly, and monthly bars only and never
            fabricate intraday candles.
          </p>
        )}
      </div>

      {/* OHLCV Crosshair Readout */}
      {candleData && activeBar && (
        <div
          aria-label="OHLCV summary"
          className="flex flex-wrap items-center gap-x-4 gap-y-1 rounded-lg bg-surface-muted/70 px-3 py-2 font-mono text-xs tabular-nums"
        >
          <span className="font-semibold text-ink">{formatHistoricalDate(activeBar.time)}</span>
          <span className="text-ink-muted">
            O <strong className="text-ink">{formatCurrency(activeBar.open, candleData.currency)}</strong>
          </span>
          <span className="text-ink-muted">
            H <strong className="text-bull">{formatCurrency(activeBar.high, candleData.currency)}</strong>
          </span>
          <span className="text-ink-muted">
            L <strong className="text-bear">{formatCurrency(activeBar.low, candleData.currency)}</strong>
          </span>
          <span className="text-ink-muted">
            C <strong className="text-ink">{formatCurrency(activeBar.close, candleData.currency)}</strong>
          </span>
          <span className="text-ink-muted">
            Vol <strong className="text-ink">{formatVolume(activeBar.volume)}</strong>
          </span>
        </div>
      )}

      {/* Main Chart Container */}
      <div className="relative overflow-hidden rounded-xl border border-line bg-surface">
        {loading && (
          <div className="absolute inset-0 z-10 flex items-center justify-center bg-surface/75 text-sm text-ink-muted">
            Loading historical sample candles…
          </div>
        )}
        <div ref={mainContainerRef} data-testid="main-price-chart" className="h-[370px] w-full" />
      </div>

      {/* Technical Indicator Toggles */}
      <div className="space-y-2.5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="text-xs font-semibold uppercase tracking-wider text-ink-muted">
            Technical Indicators (Educational — No Buy/Sell Signals)
          </span>
        </div>

        <div className="flex flex-wrap gap-2">
          {INDICATOR_TOGGLES.map((ind) => {
            const active = enabledIndicators.includes(ind.key);
            return (
              <button
                key={ind.key}
                type="button"
                onClick={() => onToggleIndicator(ind.key)}
                aria-pressed={active}
                className={cn(
                  "rounded-lg border px-3 py-1.5 text-xs font-semibold transition-colors",
                  active
                    ? "border-brand bg-brand/15 text-brand"
                    : "border-line bg-surface-muted text-ink-muted hover:text-ink",
                )}
              >
                {ind.label}
              </button>
            );
          })}
        </div>
      </div>

      {/* Oscillator Sub-Charts */}
      {rsiSeries && (
        <div className="space-y-1.5">
          <p className="text-xs font-semibold text-ink">
            {rsiSeries.name} <span className="font-normal text-ink-muted">(0–100 Scale)</span>
          </p>
          <div className="overflow-hidden rounded-xl border border-line bg-surface">
            <div ref={rsiContainerRef} data-testid="rsi-chart" className="h-[140px] w-full" />
          </div>
        </div>
      )}

      {macdSeries && (
        <div className="space-y-1.5">
          <p className="text-xs font-semibold text-ink">
            {macdSeries.name}{" "}
            <span className="font-normal text-ink-muted">(MACD / Signal / Histogram)</span>
          </p>
          <div className="overflow-hidden rounded-xl border border-line bg-surface">
            <div ref={macdContainerRef} data-testid="macd-chart" className="h-[150px] w-full" />
          </div>
        </div>
      )}

      {/* Educational Explanations for Enabled Indicators */}
      {activeIndicators.length > 0 && (
        <div className="space-y-2 rounded-xl border border-line bg-surface-muted/60 p-4">
          <div className="flex items-center gap-1.5 text-xs font-semibold text-ink">
            <Info className="h-3.5 w-3.5 text-brand" aria-hidden="true" />
            What the enabled indicators represent
          </div>
          <div className="grid gap-2.5 sm:grid-cols-2">
            {activeIndicators.map((ind) => (
              <div key={ind.key} className="rounded-lg border border-line bg-surface p-3 text-xs">
                <p className="font-semibold text-ink">{ind.name}</p>
                <p className="mt-1 leading-relaxed text-ink-muted">{ind.description}</p>
              </div>
            ))}
          </div>
          <p className="text-[11px] text-ink-muted">
            Indicators are mathematical summaries of historical sample prices for educational study
            only. They do not generate buy/sell recommendations or predict future performance.
          </p>
        </div>
      )}
    </Card>
  );
}
