import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { ThemeProvider } from "@/context/ThemeContext";
import { InteractiveChart } from "@/components/charts/InteractiveChart";
import { ProviderHealthDrawer } from "@/components/markets/ProviderHealthDrawer";
import type { CandleSeriesResponse, MarketProvidersStatusResponse } from "@/types/market";

vi.mock("lightweight-charts", () => ({
  ColorType: { Solid: "solid" },
  CrosshairMode: { Normal: 0 },
  LineStyle: { Solid: 0, Dotted: 1, Dashed: 2 },
  createChart: () => ({
    addCandlestickSeries: vi.fn(() => ({ setData: vi.fn() })),
    addLineSeries: vi.fn(() => ({ setData: vi.fn(), createPriceLine: vi.fn() })),
    addHistogramSeries: vi.fn(() => ({ setData: vi.fn() })),
    priceScale: vi.fn(() => ({ applyOptions: vi.fn() })),
    subscribeCrosshairMove: vi.fn(),
    timeScale: vi.fn(() => ({ fitContent: vi.fn() })),
    applyOptions: vi.fn(),
    remove: vi.fn(),
  }),
}));

const SAMPLE_CANDLES: CandleSeriesResponse = {
  instrument_id: "inst-rel",
  symbol: "RELIANCE",
  exchange: "NSE",
  market: "IN",
  currency: "INR",
  interval: "1d",
  range: "6m",
  candles: [
    {
      time: 1744675200,
      timestamp: "2025-04-15T00:00:00Z",
      open: "1300.0000",
      high: "1325.0000",
      low: "1295.0000",
      close: "1320.0000",
      volume: 1200000,
    },
  ],
  provenance: {
    provider: "TRADEWISE Historical Sample",
    provider_key: "sample",
    data_mode: "SAMPLE",
    is_sample: true,
    as_of: "2025-04-15T00:00:00Z",
    last_updated_at: "2025-04-15T00:00:00Z",
    market_status: "CLOSED",
    dataset_version: "v1.0",
    disclaimer: "Historical sample dataset only.",
  },
};

const PROVIDERS_STATUS: MarketProvidersStatusResponse = {
  data_license_mode: "sample",
  personal_owner_session_active: false,
  providers: [
    {
      provider_key: "sample",
      provider_name: "TRADEWISE Historical Sample",
      market: "IN",
      status: "SAMPLE_ONLY",
      data_mode: "SAMPLE",
      redistribution_scope: "SAMPLE_ONLY",
      supports_intraday: false,
      supports_streaming: false,
      ws_state: "UNSUPPORTED",
      market_status: "CLOSED",
      last_success_at: "2026-04-15T10:00:00Z",
      last_error_at: null,
      last_error_message: null,
      avg_latency_ms: 4,
      error_count_1h: 0,
      stale_data_detected: false,
      token_expires_at: null,
    },
    {
      provider_key: "alpaca_personal",
      provider_name: "Alpaca Market Data (IEX · Personal)",
      market: "US",
      status: "DEGRADED",
      data_mode: "REALTIME",
      redistribution_scope: "PERSONAL_ONLY",
      supports_intraday: true,
      supports_streaming: true,
      ws_state: "POLLING_FALLBACK",
      market_status: "OPEN",
      last_success_at: "2026-04-15T14:50:00Z",
      last_error_at: "2026-04-15T14:55:00Z",
      last_error_message: "Stale real-time quote: 600s old during open session.",
      avg_latency_ms: 85,
      error_count_1h: 2,
      stale_data_detected: true,
      token_expires_at: null,
    },
  ],
};

describe("M1.4 Intraday Timeframe Gating & Provider Health Drawer", () => {
  it("disables intraday intervals with clear explanation when provider does not support intraday", () => {
    const onIntervalChange = vi.fn();
    render(
      <ThemeProvider>
        <InteractiveChart
          instrumentName="Reliance Industries Ltd"
          candleData={SAMPLE_CANDLES}
          indicators={[]}
          enabledIndicators={[]}
          onToggleIndicator={vi.fn()}
          interval="1d"
          onIntervalChange={onIntervalChange}
          range="6m"
          onRangeChange={vi.fn()}
          loading={false}
          supportsIntraday={false}
          streamTransportMode="sample"
        />
      </ThemeProvider>,
    );

    expect(screen.getByRole("button", { name: "1m" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "5m" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "15m" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "1h" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "1D" })).toBeEnabled();
    expect(screen.getByText(/never fabricate intraday candles/i)).toBeInTheDocument();
    expect(screen.getByText(/Sample Snapshot/i)).toBeInTheDocument();
  });

  it("enables intraday intervals when provider supports intraday candles", async () => {
    const user = userEvent.setup();
    const onIntervalChange = vi.fn();
    render(
      <ThemeProvider>
        <InteractiveChart
          instrumentName="Apple Inc."
          candleData={SAMPLE_CANDLES}
          indicators={[]}
          enabledIndicators={[]}
          onToggleIndicator={vi.fn()}
          interval="1d"
          onIntervalChange={onIntervalChange}
          range="6m"
          onRangeChange={vi.fn()}
          loading={false}
          supportsIntraday={true}
          streamTransportMode="websocket"
        />
      </ThemeProvider>,
    );

    const fiveMinBtn = screen.getByRole("button", { name: "5m" });
    expect(fiveMinBtn).toBeEnabled();
    await user.click(fiveMinBtn);
    expect(onIntervalChange).toHaveBeenCalledWith("5m");
    expect(screen.getByText(/WebSocket Stream/i)).toBeInTheDocument();
  });

  it("renders ProviderHealthDrawer with freshness, errors, transport state, and zero secrets", async () => {
    const user = userEvent.setup();
    const onClose = vi.fn();
    const onRefresh = vi.fn();

    render(
      <ProviderHealthDrawer
        open={true}
        onClose={onClose}
        providersStatus={PROVIDERS_STATUS}
        loading={false}
        onRefresh={onRefresh}
        wsConnectionState="polling_fallback"
        transportMode="polling"
        reconnectAttempt={3}
        lastHeartbeatAt="2026-04-15T14:52:00Z"
        streamError="WebSocket unavailable after retries; switched to REST polling fallback."
        selectedQuoteCached={true}
        selectedQuoteCacheAgeSeconds={11}
      />,
    );

    expect(screen.getByRole("dialog", { name: /Market Data & Provider Health/i })).toBeInTheDocument();
    expect(screen.getByText("REST Polling Fallback")).toBeInTheDocument();
    expect(screen.getByText(/WebSocket unavailable after retries/i)).toBeInTheDocument();
    expect(screen.getByText(/Active Quote Cached · 11s ago/i)).toBeInTheDocument();
    expect(screen.getByText(/TRADEWISE Historical Sample/i)).toBeInTheDocument();
    expect(screen.getByText(/Alpaca Market Data \(IEX · Personal\)/i)).toBeInTheDocument();
    expect(screen.getByText(/Stale real-time quote: 600s old during open session/i)).toBeInTheDocument();
    expect(screen.getByText(/85 ms/i)).toBeInTheDocument();
    expect(screen.getByText(/2 err/i)).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /Refresh provider health/i }));
    expect(onRefresh).toHaveBeenCalledTimes(1);

    await user.click(screen.getByRole("button", { name: /Close drawer/i }));
    expect(onClose).toHaveBeenCalledTimes(1);
  });
});
