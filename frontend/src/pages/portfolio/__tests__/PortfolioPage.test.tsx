import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AuthProvider } from "@/context/AuthContext";
import { ThemeProvider } from "@/context/ThemeContext";
import { WorkspaceProvider } from "@/context/WorkspaceContext";
import { PortfolioPage } from "@/pages/portfolio/PortfolioPage";

describe("Phase 3 PortfolioPage & SIP Planner", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("renders India/US market switcher, explicit simulated disclaimer, and interactive SIP projection", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      const url = typeof input === "string" ? input : input instanceof URL ? input.toString() : input.url;
      if (url.includes("/auth/me")) {
        return Promise.resolve(new Response(JSON.stringify({ detail: "Not authenticated" }), { status: 401 }));
      }
      if (url.includes("/portfolio/sip/calculate")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              market: "IN",
              currency: "INR",
              total_invested: "2800000.00",
              scenarios: [
                {
                  label: "CONSERVATIVE",
                  annual_return_pct: "8.00",
                  total_invested: "2800000.00",
                  projected_value: "5500000.00",
                  estimated_wealth_gain: "2700000.00",
                  inflation_adjusted_value: "2650000.00",
                  goal_gap: "-4500000.00",
                  goal_achieved: false,
                },
                {
                  label: "MODERATE",
                  annual_return_pct: "12.00",
                  total_invested: "2800000.00",
                  projected_value: "8200000.00",
                  estimated_wealth_gain: "5400000.00",
                  inflation_adjusted_value: "3940000.00",
                  goal_gap: "-1800000.00",
                  goal_achieved: false,
                },
                {
                  label: "OPTIMISTIC",
                  annual_return_pct: "15.00",
                  total_invested: "2800000.00",
                  projected_value: "11200000.00",
                  estimated_wealth_gain: "8400000.00",
                  inflation_adjusted_value: "5380000.00",
                  goal_gap: "1200000.00",
                  goal_achieved: true,
                },
              ],
              yearly_schedule: [
                {
                  year: 1,
                  annual_contribution: "280000.00",
                  cumulative_invested: "280000.00",
                  conservative_value: "298000.00",
                  moderate_value: "306000.00",
                  optimistic_value: "312000.00",
                  inflation_adjusted_moderate_value: "291000.00",
                },
              ],
              required_monthly_sip_for_goal: "19800.00",
              actual_invested_so_far: "0.00",
              actual_current_value: "0.00",
              actual_vs_target_progress_pct: "0.00",
              assumptions: ["Monthly compounding in INR."],
              disclaimer: "Illustrative mathematical compounding estimate only — never guaranteed.",
            }),
            { status: 200, headers: { "Content-Type": "application/json" } },
          ),
        );
      }
      return Promise.resolve(new Response(JSON.stringify({}), { status: 200 }));
    });

    const user = userEvent.setup();
    render(
      <MemoryRouter initialEntries={["/portfolio?tab=planner"]}>
        <ThemeProvider>
          <AuthProvider>
            <WorkspaceProvider>
              <PortfolioPage />
            </WorkspaceProvider>
          </AuthProvider>
        </ThemeProvider>
      </MemoryRouter>,
    );

    expect(
      await screen.findByText(/Portfolio Analytics & Investment Planner/i),
    ).toBeInTheDocument();
    expect(screen.getByText(/SIMULATED VIRTUAL PORTFOLIO/i)).toBeInTheDocument();
    expect(await screen.findByText(/Illustrative Compounding Estimate/i)).toBeInTheDocument();
    expect(await screen.findByText(/MODERATE \(12\.00%\)/i)).toBeInTheDocument();

    // Switch to US USD mode
    await user.click(screen.getByRole("button", { name: /US Portfolio \(USD \$\)/i }));
    expect(screen.getByText(/USD \(\$\) ONLY/i)).toBeInTheDocument();
  });
});
