import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { vi } from "vitest";
import { AuthProvider } from "@/context/AuthContext";
import { ThemeProvider } from "@/context/ThemeContext";
import { AppRoutes } from "@/routes/AppRouter";

const MOCK_USER = {
  id: "u-m6-1",
  email: "risk@example.com",
  full_name: "Kabir Sen",
  is_active: true,
  is_email_verified: true,
  email_verified_at: "2026-01-01T00:00:00Z",
  role: "user",
  created_at: "2026-01-01T00:00:00Z",
  updated_at: "2026-01-01T00:00:00Z",
  preferences: {
    id: "p-1",
    user_id: "u-m6-1",
    theme: "light" as const,
    default_market: "IN" as const,
    default_currency: "INR" as const,
    updated_at: "2026-01-01T00:00:00Z",
  },
};

const MOCK_CALC_RESULT = {
  market: "IN",
  currency: "INR",
  symbol: "RELIANCE",
  direction: "LONG",
  account_capital: "500000.00",
  risk_percent: "1.00",
  entry_price: "1280.0000",
  stop_loss_price: "1235.0000",
  target_price: "1370.0000",
  brokerage_fee_bps: "10.0000",
  flat_fee_per_order: "20.00",
  other_fees: "25.00",
  max_risk_amount: "5000.00",
  risk_per_share: "45.0000",
  reward_per_share: "90.0000",
  suggested_quantity: 103,
  raw_risk_based_quantity: 103,
  max_affordable_quantity: 390,
  constrained_by: "RISK_BUDGET",
  total_position_value: "131840.00",
  estimated_entry_fee: "151.84",
  estimated_stop_exit_fee: "147.21",
  estimated_target_exit_fee: "161.11",
  estimated_total_fees_at_stop: "324.05",
  estimated_total_fees_at_target: "337.95",
  estimated_max_loss: "4959.05",
  gross_potential_profit: "9270.00",
  potential_profit_at_target: "8932.05",
  risk_reward_ratio: "2.00",
  net_risk_reward_ratio: "1.80",
  capital_exposed_percent: "26.37",
  remaining_capital: "367983.16",
  warnings: [],
  explanations: [
    {
      label: "Maximum Acceptable Risk",
      formula: "₹500,000.00 × 1.00%",
      value: "₹5,000.00",
      meaning: "The maximum virtual capital you are willing to lose if the stop-loss triggers.",
    },
  ],
  is_estimate: true,
  disclaimer: "Hypothetical position-sizing estimate for educational risk control only.",
};

const MOCK_JOURNAL_ENTRY = {
  id: "je-1",
  user_id: "u-m6-1",
  source_type: "MANUAL",
  source_label: "Manual Journal Entry (Not Executed)",
  linked_trade_id: null,
  linked_trade: null,
  instrument_id: null,
  symbol: "INFY",
  market: "IN",
  currency: "INR",
  direction: "LONG",
  status: "COMPLETED",
  strategy_name: "Breakout Pullback",
  entry_date: "2026-12-18T09:30:00Z",
  exit_date: "2026-12-19T14:30:00Z",
  entry_price: "1800.0000",
  exit_price: "1860.0000",
  quantity: "10.000000",
  stop_loss: "1770.0000",
  target_price: "1860.0000",
  expected_rr: "2.0000",
  fees: "50.0000",
  actual_pnl: "550.0000",
  entry_reason: "Retest above moving average",
  exit_reason: "Hit planned target",
  notes: "Followed plan calmly.",
  emotional_state: "Calm & Disciplined",
  lessons_learned: "Patience pays off.",
  tags: ["Swing"],
  mistakes: ["Exited Too Early"],
  created_at: "2026-12-18T09:30:00Z",
  updated_at: "2026-12-19T14:30:00Z",
};

const MOCK_JOURNAL_STATS = {
  market_filter: "ALL",
  currency: "INR",
  total_entries: 2,
  completed_entries: 1,
  open_entries: 1,
  manual_entries: 2,
  linked_paper_entries: 0,
  completed_with_pnl_count: 1,
  completed_missing_pnl_count: 0,
  winning_trades: 1,
  losing_trades: 0,
  breakeven_trades: 0,
  win_rate_percent: "100.00",
  win_rate_note: "Based on 1 completed trade(s) with recorded P&L (small sample size).",
  total_recorded_pnl: "550.00",
  average_pnl: "550.00",
  average_risk_reward: "2.00",
  pnl_aggregation_note: null,
  currency_summaries: [
    {
      market: "IN",
      currency: "INR",
      total_entries: 2,
      completed_entries: 1,
      open_entries: 1,
      completed_with_pnl: 1,
      winning_trades: 1,
      losing_trades: 0,
      breakeven_trades: 0,
      win_rate_percent: "100.00",
      total_recorded_pnl: "550.00",
      average_pnl: "550.00",
    },
  ],
  strategy_performance: [
    {
      strategy_name: "Breakout Pullback",
      market: "IN",
      currency: "INR",
      total_entries: 1,
      completed_entries: 1,
      completed_with_pnl: 1,
      winning_trades: 1,
      losing_trades: 0,
      win_rate_percent: "100.00",
      total_pnl: "550.00",
      average_pnl: "550.00",
      average_expected_rr: "2.00",
    },
  ],
  common_mistakes: [{ mistake: "Exited Too Early", count: 1 }],
  equity_curve: [
    {
      entry_id: "je-1",
      symbol: "INFY",
      recorded_at: "2026-12-19T14:30:00Z",
      trade_pnl: "550.00",
      cumulative_pnl: "550.00",
      source_type: "MANUAL",
    },
  ],
};

describe("Risk Calculator & Personal Trading Journal", () => {
  it("calculates Decimal position sizing, shows formula breakdown, and links back to Paper Simulator", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      const url = typeof input === "string" ? input : input.toString();
      if (url.endsWith("/users/me")) {
        return Promise.resolve(
          new Response(JSON.stringify({ detail: "Authentication required." }), { status: 401 }),
        );
      }
      if (url.endsWith("/risk-calculator/calculate")) {
        return Promise.resolve(
          new Response(JSON.stringify(MOCK_CALC_RESULT), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          }),
        );
      }
      if (url.endsWith("/risk-calculator/examples")) {
        return Promise.resolve(
          new Response(
            JSON.stringify([
              {
                id: "india-1",
                title: "India (NSE · INR): 1% Risk Discipline on RELIANCE",
                market: "IN",
                currency: "INR",
                symbol: "RELIANCE",
                scenario_summary: "1% risk sizing example.",
                inputs: {
                  market: "IN",
                  symbol: "RELIANCE",
                  account_capital: "500000",
                  risk_percent: "1.0",
                  entry_price: "1280.00",
                  stop_loss_price: "1235.00",
                  target_price: "1370.00",
                },
                result: MOCK_CALC_RESULT,
              },
            ]),
            { status: 200, headers: { "Content-Type": "application/json" } },
          ),
        );
      }
      if (url.includes("/markets/")) {
        return Promise.resolve(
          new Response(JSON.stringify([]), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          }),
        );
      }
      return Promise.resolve(new Response("{}", { status: 404 }));
    });

    render(
      <ThemeProvider>
        <AuthProvider>
          <MemoryRouter initialEntries={["/risk-calculator"]}>
            <AppRoutes />
          </MemoryRouter>
        </AuthProvider>
      </ThemeProvider>,
    );

    expect(
      await screen.findByRole("heading", { name: /Risk Management Calculator \(INR ₹\)/i }),
    ).toBeInTheDocument();
    expect(await screen.findByText(/Hypothetical Sizing Output — RELIANCE/i)).toBeInTheDocument();
    expect(screen.getByText("103")).toBeInTheDocument();
    expect(screen.getByText(/Beginner-Friendly Formula Breakdown/i)).toBeInTheDocument();
    expect(
      screen.getByRole("link", { name: /Review 103 Share\(s\) in Paper Simulator/i }),
    ).toHaveAttribute("href", "/paper-trading?market=IN&symbol=RELIANCE&qty=103&riskEst=4959.05");

    fetchSpy.mockRestore();
  });

  it("renders Trading Journal stats, equity chart, strategy breakdown, and entry detail modal", async () => {
    const user = userEvent.setup();
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      const url = typeof input === "string" ? input : input.toString();
      if (url.endsWith("/users/me")) {
        return Promise.resolve(
          new Response(JSON.stringify(MOCK_USER), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          }),
        );
      }
      if (url.includes("/journal/entries")) {
        return Promise.resolve(
          new Response(JSON.stringify([MOCK_JOURNAL_ENTRY]), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          }),
        );
      }
      if (url.includes("/journal/stats")) {
        return Promise.resolve(
          new Response(JSON.stringify(MOCK_JOURNAL_STATS), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          }),
        );
      }
      if (url.includes("/journal/tags")) {
        return Promise.resolve(
          new Response(
            JSON.stringify([{ id: "t-1", name: "Swing", slug: "swing", usage_count: 1 }]),
            { status: 200, headers: { "Content-Type": "application/json" } },
          ),
        );
      }
      if (url.includes("/journal/eligible-trades")) {
        return Promise.resolve(
          new Response(JSON.stringify([]), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          }),
        );
      }
      return Promise.resolve(new Response("{}", { status: 404 }));
    });

    render(
      <ThemeProvider>
        <AuthProvider>
          <MemoryRouter initialEntries={["/journal"]}>
            <AppRoutes />
          </MemoryRouter>
        </AuthProvider>
      </ThemeProvider>,
    );

    expect(
      await screen.findByRole("heading", { name: /Trading Journal & Performance Review/i }),
    ).toBeInTheDocument();
    expect(await screen.findByText(/Cumulative Recorded P&L Curve \(INR\)/i)).toBeInTheDocument();
    expect(screen.getByText(/Strategy-Wise Performance/i)).toBeInTheDocument();
    expect(screen.getByText("Exited Too Early")).toBeInTheDocument();

    // Open detail view for INFY entry
    await user.click(screen.getByRole("button", { name: /View/i }));
    await waitFor(() => {
      expect(screen.getByText(/Manual Journal Entry \(Not Executed\)/i)).toBeInTheDocument();
      expect(screen.getByText(/Patience pays off\./i)).toBeInTheDocument();
    });

    fetchSpy.mockRestore();
  });
});
