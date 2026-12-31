import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AIResearchStudioPage } from "@/pages/research/AIResearchStudioPage";

describe("Phase 6 AIResearchStudioPage", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("renders grounded stock deep-dive, 4-tier facts, scenarios, market regime & personal coach", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      const url = typeof input === "string" ? input : input.toString();
      if (url.includes("/api/v1/ai/status")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              active_provider: "deterministic",
              active_model: "tradewise-grounded-v1",
              external_llm_configured: false,
              data_license_mode: "sample",
              daily_requests_used: 1,
              daily_request_limit: 60,
            }),
            { status: 200, headers: { "Content-Type": "application/json" } },
          ),
        );
      }
      if (url.includes("/api/v1/ai/briefs")) {
        return Promise.resolve(
          new Response(JSON.stringify([]), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          }),
        );
      }
      if (url.includes("/api/v1/ai/stocks/RELIANCE/analysis")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              symbol: "RELIANCE",
              exchange: "NSE",
              market: "IN",
              currency: "INR",
              company_name: "Reliance Industries Ltd",
              provider_name: "deterministic",
              model_name: "tradewise-grounded-v1",
              data_mode: "SAMPLE",
              is_sample_data: true,
              generated_at: "2026-01-01T10:00:00Z",
              verified_facts: [
                {
                  label: "Latest Reference Price",
                  source: "sample",
                  metric_key: "latest_close",
                  value: "INR 1284.50",
                  as_of: "2025-12-19T10:00:00Z",
                  is_sample: true,
                },
              ],
              calculated_values: [
                {
                  label: "14-Period RSI",
                  source: "TRADEWISE Indicator Engine",
                  metric_key: "rsi_14",
                  value: "54.20 (NEUTRAL)",
                  as_of: "2025-12-19T10:00:00Z",
                  is_sample: true,
                },
              ],
              scenarios: [
                {
                  stance: "BULLISH",
                  title: "Trend Continuation Scenario",
                  thesis: "Constructive scenario above support.",
                  reference_entry_zone: "INR 1250 - 1284",
                  reference_target_zone: "INR 1380",
                  reference_stop_loss: "INR 1220",
                  invalidation_condition: "Close below INR 1220 invalidates setup.",
                  illustrative_rr_ratio: "2.00",
                  uncertainty_note: "Past volatility does not guarantee support.",
                },
              ],
              interpretations: ["Fundamental ROE remains steady."],
              quality_radar: [
                {
                  dimension: "Profitability",
                  score_100: 72,
                  status: "STRONG",
                  rationale: "ROE steady.",
                },
              ],
              anomalies: [],
              position_sizing_bridge: {
                assumed_capital: "500000.00",
                risk_pct: "1.00",
                entry_price: "1284.50",
                stop_loss_price: "1220.00",
                target_price: "1413.50",
                currency: "INR",
                suggested_whole_shares: 77,
                max_monetary_risk: "5000.00",
                risk_reward_ratio: "2.00",
                disclaimer: "Illustrative Decimal sizing math only.",
              },
              recent_news_count: 1,
              upcoming_events_count: 1,
              limitations: ["Sample mode active."],
              non_advisory_disclaimer: "Educational analytical research synthesis only.",
            }),
            { status: 200, headers: { "Content-Type": "application/json" } },
          ),
        );
      }
      if (url.includes("/api/v1/ai/coach/review")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              market: "IN",
              currency: "INR",
              journal_entries_reviewed: 2,
              paper_trades_reviewed: 3,
              observed_strengths: ["Active journaling habit."],
              recurring_mistakes: ["Missing stop-loss on 1 entry."],
              discipline_checklist: ["Size risk <= 1-2%."],
              recommended_lessons: [
                {
                  lesson_slug: "basic-risk-management",
                  lesson_title: "Basic Risk Management",
                  reason: "Reinforce stop-loss discipline.",
                },
              ],
              verified_facts: [],
              non_advisory_disclaimer: "Educational review only.",
            }),
            { status: 200, headers: { "Content-Type": "application/json" } },
          ),
        );
      }
      return Promise.resolve(new Response(JSON.stringify({}), { status: 200 }));
    });

    const user = userEvent.setup();
    render(
      <MemoryRouter>
        <AIResearchStudioPage />
      </MemoryRouter>,
    );

    expect(await screen.findByText(/Trend Continuation Scenario/i)).toBeInTheDocument();
    expect(screen.getByText(/77 shares/i)).toBeInTheDocument();

    await user.click(screen.getByRole("tab", { name: /Personal Trading Coach/i }));
    expect(await screen.findByText(/Active journaling habit/i)).toBeInTheDocument();
  });
});
