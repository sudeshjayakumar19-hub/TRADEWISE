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
    addCandlestickSeries: () => ({ setData: vi.fn() }),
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
  id: "u-1",
  email: "trader@example.com",
  full_name: "Aarav Mehta",
  is_active: true,
  is_email_verified: true,
  email_verified_at: "2026-01-01T00:00:00Z",
  role: "user",
  created_at: "2026-01-01T00:00:00Z",
  updated_at: "2026-01-01T00:00:00Z",
  preferences: {
    id: "p-1",
    user_id: "u-1",
    theme: "light" as const,
    default_market: "IN" as const,
    default_currency: "INR" as const,
    updated_at: "2026-01-01T00:00:00Z",
  },
};

const PROVENANCE = {
  provider: "tradewise_historical_sample_v1",
  data_mode: "SAMPLE",
  is_sample: true,
  as_of: "2025-12-19T10:00:00Z",
  dataset_version: "2025-H2-historical-demo-v1",
  disclaimer: "Sample historical data.",
};

const MOCK_RELIANCE = {
  id: "inst-rel",
  symbol: "RELIANCE",
  exchange: "NSE",
  market: "IN",
  currency: "INR",
  name: "Reliance Industries Ltd",
  asset_class: "EQUITY",
  sector: "Energy",
  tick_size: "0.0500",
  lot_size: 1,
  latest_close: "1277.1000",
  previous_close: "1268.6000",
  change: "8.5000",
  change_percent: "0.67",
  latest_volume: 13850000,
  period_high: "1400.0000",
  period_low: "1200.0000",
  provenance: PROVENANCE,
};

const MOCK_ACCOUNT = {
  id: "acc-in-1",
  user_id: "u-1",
  name: "India Paper Account (INR)",
  market: "IN",
  currency: "INR",
  broker_type: "PAPER",
  initial_capital: "500000.0000",
  cash_balance: "500000.0000",
  reserved_cash: "0.0000",
  available_cash: "500000.0000",
  realized_pnl: "0.0000",
  simulated_fee_bps: "10.0000",
  simulated_flat_fee: "20.0000",
  simulated_slippage_bps: "5.0000",
  reset_count: 0,
  last_reset_at: null,
  is_simulated: true,
  created_at: "2026-01-01T00:00:00Z",
  updated_at: "2026-01-01T00:00:00Z",
};

const MOCK_PORTFOLIO = {
  account: MOCK_ACCOUNT,
  total_virtual_capital: "500000.0000",
  available_cash: "500000.0000",
  reserved_cash: "0.0000",
  cash_balance: "500000.0000",
  invested_value: "0.0000",
  holdings_market_value: "0.0000",
  total_portfolio_value: "500000.0000",
  unrealized_pnl: "0.0000",
  realized_pnl: "0.0000",
  total_pnl: "0.0000",
  total_pnl_percent: "0.00",
  cash_allocation_percent: "100.00",
  holdings_allocation_percent: "0.00",
  ledger_balance: "500000.0000",
  ledger_reconciled: true,
  is_simulated: true,
  disclaimer: "Simulated virtual paper trading portfolio.",
  holdings: [],
};

describe("PaperTradingPage", () => {
  it("supports explicit two-step order confirmation and displays simulated fill result", async () => {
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
      if (url.includes("/markets/IN/instruments")) {
        return Promise.resolve(
          new Response(JSON.stringify([MOCK_RELIANCE]), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          }),
        );
      }
      if (url.includes("/paper/accounts") && url.includes("market=IN")) {
        return Promise.resolve(
          new Response(JSON.stringify([MOCK_ACCOUNT]), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          }),
        );
      }
      if (url.includes("/portfolio")) {
        return Promise.resolve(
          new Response(JSON.stringify(MOCK_PORTFOLIO), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          }),
        );
      }
      if (url.includes("/orders") && method === "POST") {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              id: "ord-1",
              account_id: "acc-in-1",
              instrument_id: "inst-rel",
              symbol: "RELIANCE",
              name: "Reliance Industries Ltd",
              exchange: "NSE",
              market: "IN",
              currency: "INR",
              client_order_id: "pw-1",
              side: "BUY",
              order_type: "MARKET",
              quantity: "5.000000",
              filled_quantity: "5.000000",
              limit_price: null,
              reserved_cash_amount: "0.0000",
              status: "FILLED",
              rejection_reason: null,
              reference_price: "1277.1000",
              reference_as_of: "2025-12-19T10:00:00Z",
              price_source: "tradewise_historical_sample_v1",
              is_sample_price: true,
              is_simulated: true,
              executed_price: "1277.7500",
              executed_at: "2026-12-26T08:00:00Z",
              cancelled_at: null,
              broker_order_ref: "PAPER-TEST123",
              created_at: "2026-12-26T08:00:00Z",
              updated_at: "2026-12-26T08:00:00Z",
              execution: {
                id: "trd-1",
                order_id: "ord-1",
                account_id: "acc-in-1",
                instrument_id: "inst-rel",
                symbol: "RELIANCE",
                exchange: "NSE",
                market: "IN",
                currency: "INR",
                side: "BUY",
                executed_qty: "5.000000",
                reference_price: "1277.1000",
                simulated_slippage_total: "3.2500",
                executed_price: "1277.7500",
                gross_amount: "6388.7500",
                simulated_fee: "26.3888",
                net_amount: "6415.1388",
                simulated_realized_pnl: null,
                price_source: "tradewise_historical_sample_v1",
                is_sample_price: true,
                is_simulated: true,
                executed_at: "2026-12-26T08:00:00Z",
              },
            }),
            { status: 201, headers: { "Content-Type": "application/json" } },
          ),
        );
      }
      if (url.includes("/orders")) {
        return Promise.resolve(new Response("[]", { status: 200 }));
      }
      if (url.includes("/trades")) {
        return Promise.resolve(new Response("[]", { status: 200 }));
      }
      if (url.includes("/ledger")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              account_id: "acc-in-1",
              market: "IN",
              currency: "INR",
              cash_balance: "500000.0000",
              ledger_balance: "500000.0000",
              ledger_reconciled: true,
              entries: [],
            }),
            { status: 200, headers: { "Content-Type": "application/json" } },
          ),
        );
      }
      if (url.includes("/candles")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              instrument_id: "inst-rel",
              symbol: "RELIANCE",
              exchange: "NSE",
              market: "IN",
              currency: "INR",
              interval: "1d",
              range: "6m",
              candles: [],
              provenance: PROVENANCE,
            }),
            { status: 200, headers: { "Content-Type": "application/json" } },
          ),
        );
      }
      return Promise.resolve(
        new Response(
          JSON.stringify({
            instrument_id: "inst-rel",
            symbol: "RELIANCE",
            exchange: "NSE",
            market: "IN",
            currency: "INR",
            interval: "1d",
            range: "6m",
            indicators: [],
            provenance: PROVENANCE,
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        ),
      );
    });

    render(
      <ThemeProvider>
        <AuthProvider>
          <MemoryRouter initialEntries={["/paper-trading"]}>
            <AppRoutes />
          </MemoryRouter>
        </AuthProvider>
      </ThemeProvider>,
    );

    await waitFor(() => {
      expect(screen.getByText(/Simulated Order Ticket/i)).toBeInTheDocument();
      expect(screen.getByText(/Ledger Reconciled/i)).toBeInTheDocument();
    });

    // Verify Trading Academy educational links & Risk Calculator prefill link render in Paper Trading
    const riskLinks = screen.getAllByRole("link", { name: /Risk Calculator/i });
    expect(
      riskLinks.some((el) =>
        el.getAttribute("href")?.includes("/risk-calculator?market=IN&symbol=RELIANCE"),
      ),
    ).toBe(true);
    expect(screen.getByRole("link", { name: /Market vs\. Limit/i })).toHaveAttribute(
      "href",
      "/education/lessons/market-orders-and-limit-orders",
    );
    expect(screen.getByRole("link", { name: /Realised vs\. Unrealised P&L/i })).toHaveAttribute(
      "href",
      "/education/lessons/performance-evaluation",
    );

    const qtyInput = screen.getByLabelText(/quantity \(shares\)/i);
    await user.clear(qtyInput);
    await user.type(qtyInput, "5");

    // Step 1: Review order
    await user.click(screen.getByRole("button", { name: /review simulated buy order/i }));
    expect(screen.getByText(/Confirm Simulated Paper Order/i)).toBeInTheDocument();

    // Step 2: Explicit confirmation
    await user.click(screen.getByRole("button", { name: /confirm simulated order/i }));

    await waitFor(() => {
      expect(screen.getByText(/Simulated Order FILLED/i)).toBeInTheDocument();
    });

    fetchSpy.mockRestore();
  });
});
