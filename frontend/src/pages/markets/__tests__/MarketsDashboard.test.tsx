import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { vi } from "vitest";
import { AuthProvider } from "@/context/AuthContext";
import { ThemeProvider } from "@/context/ThemeContext";
import { AppRoutes } from "@/routes/AppRouter";

const mockSetData = vi.fn();
const mockCreateChart = vi.fn(() => ({
  addCandlestickSeries: vi.fn(() => ({ setData: mockSetData })),
  addLineSeries: vi.fn(() => ({ setData: mockSetData, createPriceLine: vi.fn() })),
  addHistogramSeries: vi.fn(() => ({ setData: mockSetData })),
  priceScale: vi.fn(() => ({ applyOptions: vi.fn() })),
  subscribeCrosshairMove: vi.fn(),
  timeScale: vi.fn(() => ({ fitContent: vi.fn() })),
  applyOptions: vi.fn(),
  remove: vi.fn(),
}));

vi.mock("lightweight-charts", () => ({
  ColorType: { Solid: "solid" },
  CrosshairMode: { Normal: 0 },
  LineStyle: { Solid: 0, Dotted: 1, Dashed: 2 },
  createChart: () => mockCreateChart(),
}));

const SAMPLE_PROVENANCE = {
  provider: "tradewise_historical_sample_v1",
  data_mode: "SAMPLE" as const,
  is_sample: true,
  as_of: "2025-12-19T10:00:00Z",
  dataset_version: "2025-H2-historical-demo-v1",
  disclaimer: "Simulated historical demonstration dataset for educational charting only.",
};

const IN_OVERVIEW = {
  market: "IN",
  name: "India",
  currency: "INR",
  currency_symbol: "₹",
  timezone: "Asia/Kolkata",
  regular_hours: "09:15–15:30 IST (Mon–Fri)",
  exchanges: ["NSE", "BSE"],
  indices: [
    {
      id: "idx-nifty",
      symbol: "NIFTY50",
      exchange: "NSE",
      market: "IN",
      currency: "INR",
      name: "NIFTY 50 Index",
      asset_class: "INDEX",
      sector: "Broad Market Index",
      tick_size: "0.0500",
      lot_size: 1,
      latest_close: "24120.5000",
      previous_close: "23980.0000",
      change: "140.5000",
      change_percent: "0.59",
      latest_volume: 285000000,
      period_high: "24500.0000",
      period_low: "22900.0000",
      provenance: SAMPLE_PROVENANCE,
    },
    {
      id: "idx-sensex",
      symbol: "SENSEX",
      exchange: "BSE",
      market: "IN",
      currency: "INR",
      name: "BSE SENSEX Index",
      asset_class: "INDEX",
      sector: "Broad Market Index",
      tick_size: "0.0500",
      lot_size: 1,
      latest_close: "79450.2500",
      previous_close: "79100.0000",
      change: "350.2500",
      change_percent: "0.44",
      latest_volume: 115000000,
      period_high: "80200.0000",
      period_low: "75100.0000",
      provenance: SAMPLE_PROVENANCE,
    },
  ],
  exchange_sections: [
    {
      exchange: "NSE",
      instrument_count: 1,
      instruments: [
        {
          id: "eq-rel",
          symbol: "RELIANCE",
          exchange: "NSE",
          market: "IN",
          currency: "INR",
          name: "Reliance Industries Ltd",
          asset_class: "EQUITY",
          sector: "Energy & Conglomerate",
          tick_size: "0.0500",
          lot_size: 1,
          latest_close: "1345.0000",
          previous_close: "1320.0000",
          change: "25.0000",
          change_percent: "1.89",
          latest_volume: 9200000,
          period_high: "1410.0000",
          period_low: "1210.0000",
          provenance: SAMPLE_PROVENANCE,
        },
      ],
    },
    { exchange: "BSE", instrument_count: 0, instruments: [] },
  ],
  provenance: SAMPLE_PROVENANCE,
};

const US_OVERVIEW = {
  market: "US",
  name: "United States",
  currency: "USD",
  currency_symbol: "$",
  timezone: "America/New_York",
  regular_hours: "09:30–16:00 ET (Mon–Fri)",
  exchanges: ["NYSE", "NASDAQ"],
  indices: [
    {
      id: "idx-spx",
      symbol: "SPX",
      exchange: "NYSE",
      market: "US",
      currency: "USD",
      name: "S&P 500 Index",
      asset_class: "INDEX",
      sector: "Broad Market Index",
      tick_size: "0.0100",
      lot_size: 1,
      latest_close: "6012.4000",
      previous_close: "5980.1000",
      change: "32.3000",
      change_percent: "0.54",
      latest_volume: 3850000000,
      period_high: "6100.0000",
      period_low: "5600.0000",
      provenance: SAMPLE_PROVENANCE,
    },
  ],
  exchange_sections: [
    {
      exchange: "NASDAQ",
      instrument_count: 1,
      instruments: [
        {
          id: "eq-aapl",
          symbol: "AAPL",
          exchange: "NASDAQ",
          market: "US",
          currency: "USD",
          name: "Apple Inc.",
          asset_class: "EQUITY",
          sector: "Consumer Technology",
          tick_size: "0.0100",
          lot_size: 1,
          latest_close: "238.5000",
          previous_close: "236.0000",
          change: "2.5000",
          change_percent: "1.06",
          latest_volume: 48500000,
          period_high: "245.0000",
          period_low: "212.0000",
          provenance: SAMPLE_PROVENANCE,
        },
      ],
    },
    { exchange: "NYSE", instrument_count: 0, instruments: [] },
  ],
  provenance: SAMPLE_PROVENANCE,
};

const MOCK_CANDLES = {
  instrument_id: "eq-rel",
  symbol: "RELIANCE",
  exchange: "NSE",
  market: "IN",
  currency: "INR",
  interval: "1d",
  range: "6m",
  candles: [
    {
      time: 1766052000,
      timestamp: "2025-12-18T10:00:00Z",
      open: "1310.0000",
      high: "1335.0000",
      low: "1305.0000",
      close: "1320.0000",
      volume: 8500000,
    },
    {
      time: 1766138400,
      timestamp: "2025-12-19T10:00:00Z",
      open: "1322.0000",
      high: "1352.0000",
      low: "1318.0000",
      close: "1345.0000",
      volume: 9200000,
    },
  ],
  provenance: SAMPLE_PROVENANCE,
};

const MOCK_INDICATORS = {
  instrument_id: "eq-rel",
  symbol: "RELIANCE",
  exchange: "NSE",
  market: "IN",
  currency: "INR",
  interval: "1d",
  range: "6m",
  indicators: [
    {
      key: "sma",
      name: "Simple Moving Average (SMA)",
      category: "overlay",
      parameters: { period: 20 },
      description: "Unweighted mean of historical closing prices.",
      series: [
        { time: 1766052000, timestamp: "2025-12-18T10:00:00Z", values: { value: 1315.5 } },
        { time: 1766138400, timestamp: "2025-12-19T10:00:00Z", values: { value: 1322.0 } },
      ],
    },
    {
      key: "rsi",
      name: "Relative Strength Index (RSI)",
      category: "oscillator",
      parameters: { period: 14 },
      description: "Oscillates between 0 and 100 comparing recent gains and losses.",
      series: [
        { time: 1766052000, timestamp: "2025-12-18T10:00:00Z", values: { value: 56.2 } },
        { time: 1766138400, timestamp: "2025-12-19T10:00:00Z", values: { value: 61.4 } },
      ],
    },
  ],
  provenance: SAMPLE_PROVENANCE,
};

describe("MarketsDashboardPage", () => {
  it("loads India overview, switches to US market, renders chart & sample labels, and handles watchlists", async () => {
    const user = userEvent.setup();
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      const url = typeof input === "string" ? input : input.toString();
      if (url.endsWith("/users/me")) {
        return Promise.resolve(new Response("{}", { status: 401 }));
      }
      if (url.includes("/markets/IN/overview")) {
        return Promise.resolve(
          new Response(JSON.stringify(IN_OVERVIEW), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          }),
        );
      }
      if (url.includes("/markets/US/overview")) {
        return Promise.resolve(
          new Response(JSON.stringify(US_OVERVIEW), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          }),
        );
      }
      if (url.includes("/candles")) {
        return Promise.resolve(
          new Response(JSON.stringify(MOCK_CANDLES), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          }),
        );
      }
      if (url.includes("/indicators")) {
        return Promise.resolve(
          new Response(JSON.stringify(MOCK_INDICATORS), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          }),
        );
      }
      return Promise.resolve(new Response("[]", { status: 200 }));
    });

    render(
      <ThemeProvider>
        <AuthProvider>
          <MemoryRouter initialEntries={["/markets"]}>
            <AppRoutes />
          </MemoryRouter>
        </AuthProvider>
      </ThemeProvider>,
    );

    await waitFor(() => {
      expect(screen.getByText("NIFTY50")).toBeInTheDocument();
      expect(screen.getByText("BSE SENSEX Index")).toBeInTheDocument();
    });

    // Explicit historical sample data labelling, chart mount & indicator data flow
    expect(screen.getAllByText(/HISTORICAL SAMPLE/i).length).toBeGreaterThan(0);
    expect(screen.getByTestId("main-price-chart")).toBeInTheDocument();
    await waitFor(() => {
      expect(mockCreateChart).toHaveBeenCalled();
      expect(mockSetData).toHaveBeenCalled();
    });
    expect(screen.getByText(/Simple Moving Average \(SMA\)/i)).toBeInTheDocument();
    expect(screen.getByText(/Personal Watchlists Require Sign In/i)).toBeInTheDocument();

    // Switch to US market
    await user.click(screen.getByRole("button", { name: /United States \(USD \$\)/i }));

    await waitFor(() => {
      expect(screen.getByRole("heading", { name: /United States Market Dashboard/i })).toBeInTheDocument();
      expect(screen.getByText(/S&P 500 Index/i)).toBeInTheDocument();
      expect(screen.getByText(/AAPL/i)).toBeInTheDocument();
    });

    fetchSpy.mockRestore();
  });
});
