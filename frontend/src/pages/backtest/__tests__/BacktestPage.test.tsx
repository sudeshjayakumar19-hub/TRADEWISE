import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { vi } from "vitest";
import { AuthProvider } from "@/context/AuthContext";
import { ThemeProvider } from "@/context/ThemeContext";
import { AppRoutes } from "@/routes/AppRouter";

vi.mock("lightweight-charts", () => ({
  ColorType: { Solid: "solid" },
  CrosshairMode: { Normal: 0 },
  LineStyle: { Solid: 0, Dotted: 1, Dashed: 2 },
  createChart: () => ({
    addCandlestickSeries: () => ({ setData: vi.fn(), setMarkers: vi.fn() }),
    addLineSeries: () => ({ setData: vi.fn(), createPriceLine: vi.fn() }),
    addHistogramSeries: () => ({ setData: vi.fn() }),
    priceScale: () => ({ applyOptions: vi.fn() }),
    subscribeCrosshairMove: vi.fn(),
    timeScale: () => ({ fitContent: vi.fn() }),
    applyOptions: vi.fn(),
    remove: vi.fn(),
  }),
}));

const MOCK_USER = {
  id: "u-bt-1",
  email: "quant@example.com",
  full_name: "Meera Nair",
  is_active: true,
  is_email_verified: true,
  email_verified_at: "2026-01-01T00:00:00Z",
  role: "user",
  created_at: "2026-01-01T00:00:00Z",
  updated_at: "2026-01-01T00:00:00Z",
  preferences: {
    id: "p-1",
    user_id: "u-bt-1",
    theme: "light" as const,
    default_market: "IN" as const,
    default_currency: "INR" as const,
    updated_at: "2026-01-01T00:00:00Z",
  },
};

const MOCK_INSTRUMENTS = [
  {
    id: "inst-rel",
    symbol: "RELIANCE",
    exchange: "NSE",
    market: "IN",
    currency: "INR",
    name: "Reliance Industries Ltd",
    asset_class: "EQUITY",
    available_start_date: "2025-04-01",
    available_end_date: "2025-12-19",
    total_daily_candles: 180,
    supported_timeframes: ["1d", "1w"],
    data_source: "tradewise_historical_sample_v1",
    dataset_version: "2025-H2-historical-demo-v1",
    is_sample: true,
    as_of: "2025-12-19T10:00:00Z",
  },
];

const MOCK_STRATEGIES = [
  {
    key: "sma_crossover",
    name: "SMA Crossover (Fast / Slow)",
    summary: "Tracks trend transitions via fast and slow SMA.",
    beginner_explanation: "Averages closing prices equally.",
    entry_rule: "Fast SMA crosses above Slow SMA.",
    exit_rule: "Fast SMA crosses below Slow SMA.",
    academy_lesson_slug: "sma-and-ema",
    academy_lesson_title: "SMA and EMA",
    parameters: [
      {
        name: "fast_period",
        label: "Fast SMA Period",
        param_type: "int",
        default: 10,
        min_value: 2,
        max_value: 50,
        step: 1,
        choices: [],
        description: "Fast window",
      },
      {
        name: "slow_period",
        label: "Slow SMA Period",
        param_type: "int",
        default: 25,
        min_value: 5,
        max_value: 100,
        step: 1,
        choices: [],
        description: "Slow window",
      },
    ],
  },
  {
    key: "ema_crossover",
    name: "EMA Crossover (Fast / Slow)",
    summary: "Exponential moving average crossover.",
    beginner_explanation: "Weights recent closes more heavily.",
    entry_rule: "Fast EMA crosses above Slow EMA.",
    exit_rule: "Fast EMA crosses below Slow EMA.",
    academy_lesson_slug: "sma-and-ema",
    academy_lesson_title: "SMA and EMA",
    parameters: [],
  },
];

const MOCK_BACKTEST_DETAIL = {
  id: "bt-run-1",
  instrument_id: "inst-rel",
  symbol: "RELIANCE",
  exchange: "NSE",
  market: "IN",
  currency: "INR",
  strategy_key: "sma_crossover",
  strategy_name: "SMA Crossover (Fast / Slow)",
  strategy_params: { fast_period: 10, slow_period: 25 },
  timeframe: "1d",
  start_date: "2025-04-01T10:00:00Z",
  end_date: "2025-12-19T10:00:00Z",
  initial_capital: "500000.00",
  final_capital: "524500.00",
  net_pnl: "24500.00",
  total_return_percent: "4.90",
  benchmark_symbol: "NIFTY50",
  benchmark_return_percent: "3.15",
  total_trades: 2,
  winning_trades: 1,
  losing_trades: 1,
  breakeven_trades: 0,
  win_rate_percent: "50.00",
  average_profit: "32000.00",
  average_loss: "-7500.00",
  profit_factor: "4.27",
  max_drawdown_percent: "3.40",
  average_rr: "4.27",
  expectancy_per_trade: "12250.00",
  total_fees_and_slippage: "1450.00",
  exposure_percent: "42.50",
  fee_bps: "10.0000",
  flat_fee: "20.00",
  slippage_bps: "5.0000",
  status: "COMPLETED",
  is_saved: true,
  created_at: "2026-12-26T10:00:00Z",
  provenance: {
    data_source: "tradewise_historical_sample_v1",
    dataset_version: "2025-H2-historical-demo-v1",
    is_sample: true,
    data_as_of: "2025-12-19T10:00:00Z",
    market: "IN",
    currency: "INR",
    candles_evaluated: 180,
    warmup_candles: 0,
    disclaimers: [
      "Historical backtesting is a mathematical simulation, not a live trading result.",
      "Past simulated performance does not guarantee or predict future market results.",
    ],
  },
  assumptions: ["Next-candle open execution with zero look-ahead bias."],
  warnings: ["Only 2 completed trade(s) occurred in this historical window."],
  trades: [
    {
      id: "tr-1",
      trade_number: 1,
      direction: "LONG",
      entry_signal_time: "2025-05-10T10:00:00Z",
      entry_time: "2025-05-11T10:00:00Z",
      entry_reference_open: "1200.0000",
      entry_price: "1200.6000",
      entry_fee: "500.00",
      entry_reason: "Fast SMA(10) crossed above Slow SMA(25) at close",
      exit_signal_time: "2025-07-10T10:00:00Z",
      exit_time: "2025-07-11T10:00:00Z",
      exit_reference_price: "1280.0000",
      exit_price: "1279.3600",
      exit_fee: "520.00",
      exit_reason: "Fast SMA(10) crossed below Slow SMA(25) at close",
      quantity: 415,
      gross_pnl: "33020.00",
      total_fees: "1020.00",
      total_slippage: "514.60",
      net_pnl: "32000.00",
      return_percent: "6.41",
      holding_bars: 40,
      is_forced_final_exit: false,
    },
  ],
  equity_curve: [
    {
      timestamp: "2025-04-01T10:00:00Z",
      equity: "500000.00",
      cash: "500000.00",
      position_value: "0.00",
      drawdown_percent: "0.00",
      close_price: "1200.0000",
    },
    {
      timestamp: "2025-12-19T10:00:00Z",
      equity: "524500.00",
      cash: "524500.00",
      position_value: "0.00",
      drawdown_percent: "3.40",
      close_price: "1277.1000",
    },
  ],
  price_candles: [
    {
      time: 1743501600,
      timestamp: "2025-04-01T10:00:00Z",
      open: "1195.0000",
      high: "1210.0000",
      low: "1190.0000",
      close: "1200.0000",
      volume: 10000000,
    },
  ],
  markers: [
    {
      time: 1743501600,
      timestamp: "2025-04-01T10:00:00Z",
      position: "belowBar",
      action: "BUY",
      price: "1200.6000",
      label: "BUY #1 (415 sh)",
      reason: "Fast SMA(10) crossed above Slow SMA(25) at close",
      trade_number: 1,
    },
  ],
};

describe("BacktestPage", () => {
  it("runs a historical backtest, renders safeguards, metrics, charts, and trade ledger", async () => {
    const user = userEvent.setup();
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation((input, init) => {
      const url = typeof input === "string" ? input : input.toString();
      const method = (init?.method ?? "GET").toUpperCase();
      if (url.endsWith("/users/me")) {
        return Promise.resolve(
          new Response(JSON.stringify(MOCK_USER), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          }),
        );
      }
      if (url.includes("/backtest/instruments")) {
        return Promise.resolve(
          new Response(JSON.stringify(MOCK_INSTRUMENTS), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          }),
        );
      }
      if (url.includes("/backtest/strategies")) {
        return Promise.resolve(
          new Response(JSON.stringify(MOCK_STRATEGIES), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          }),
        );
      }
      if (url.includes("/backtest/runs")) {
        return Promise.resolve(
          new Response(JSON.stringify([]), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          }),
        );
      }
      if (url.includes("/backtest/run") && method === "POST") {
        return Promise.resolve(
          new Response(JSON.stringify(MOCK_BACKTEST_DETAIL), {
            status: 201,
            headers: { "Content-Type": "application/json" },
          }),
        );
      }
      return Promise.resolve(new Response("{}", { status: 404 }));
    });

    render(
      <ThemeProvider>
        <AuthProvider>
          <MemoryRouter initialEntries={["/backtest"]}>
            <AppRoutes />
          </MemoryRouter>
        </AuthProvider>
      </ThemeProvider>,
    );

    expect(
      await screen.findByRole("heading", { name: /Strategy Backtesting & Performance Evaluation/i }),
    ).toBeInTheDocument();
    expect(await screen.findByText(/2025-04-01 to 2025-12-19/i)).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /Run Historical Backtest/i }));

    await waitFor(() => {
      expect(
        screen.getByText(/Historical Simulation Only — Not Live Trading or Future Return Guarantee/i),
      ).toBeInTheDocument();
      expect(screen.getByText(/Portfolio Equity Curve \(INR\)/i)).toBeInTheDocument();
      expect(screen.getByText(/Portfolio Drawdown Curve \(%\)/i)).toBeInTheDocument();
      expect(
        screen.getByText(/Fast SMA\(10\) crossed above Slow SMA\(25\) at close/i),
      ).toBeInTheDocument();
      expect(screen.getByText(/Benchmark \(NIFTY50\)/i)).toBeInTheDocument();
    });

    fetchSpy.mockRestore();
  });
});
