import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AlertsPage } from "@/pages/alerts/AlertsPage";

describe("Phase 5 AlertsPage", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("renders alert rules, runs evaluation, and displays notification inbox & quiet hours", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation((input, init) => {
      const url = typeof input === "string" ? input : input.toString();
      const method = (init?.method ?? "GET").toUpperCase();
      if (url.includes("/api/v1/alerts/evaluate") && method === "POST") {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              rules_evaluated: 1,
              triggered_count: 1,
              suppressed_stale_count: 0,
              suppressed_cooldown_or_quiet_count: 0,
              created_notifications: [],
            }),
            { status: 200, headers: { "Content-Type": "application/json" } },
          ),
        );
      }
      if (url.includes("/api/v1/alerts")) {
        return Promise.resolve(
          new Response(
            JSON.stringify([
              {
                id: "rule-1",
                market: "IN",
                symbol: "RELIANCE",
                rule_type: "PRICE_ABOVE",
                threshold_value: "1300.0000",
                secondary_param: null,
                cooldown_minutes: 60,
                is_active: true,
                notify_in_app: true,
                notify_push: false,
                last_triggered_at: null,
                trigger_count: 1,
                notes: "Breakout level",
                created_at: "2026-01-01T10:00:00Z",
              },
            ]),
            { status: 200, headers: { "Content-Type": "application/json" } },
          ),
        );
      }
      if (url.includes("/api/v1/notifications/preferences")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              in_app_enabled: true,
              push_enabled: false,
              quiet_hours_enabled: true,
              quiet_start_hour_utc: 22,
              quiet_end_hour_utc: 6,
              max_notifications_per_hour: 20,
              push_subscriptions_count: 0,
              vapid_configured: false,
            }),
            { status: 200, headers: { "Content-Type": "application/json" } },
          ),
        );
      }
      if (url.includes("/api/v1/notifications")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              unread_count: 1,
              total_count: 1,
              notifications: [
                {
                  id: "n-1",
                  alert_rule_id: "rule-1",
                  category: "PRICE_ALERT",
                  severity: "HIGH",
                  title: "RELIANCE reached INR 1310.00",
                  body: "Reference price exceeded threshold.",
                  action_url: "/stocks/RELIANCE?market=IN",
                  is_read: false,
                  read_at: null,
                  delivered_push: false,
                  provenance_label: "SAMPLE",
                  created_at: "2026-01-01T10:05:00Z",
                },
              ],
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
        <AlertsPage />
      </MemoryRouter>,
    );

    expect(await screen.findByText(/RELIANCE/)).toBeInTheDocument();
    expect(screen.getByText(/Breakout level/i)).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /Evaluate Active Rules Now/i }));
    expect(await screen.findByText(/Deterministic Alert Evaluation Complete/i)).toBeInTheDocument();

    await user.click(screen.getByRole("tab", { name: /Notification Inbox/i }));
    expect(await screen.findByText(/RELIANCE reached INR 1310.00/i)).toBeInTheDocument();

    await user.click(screen.getByRole("tab", { name: /Quiet Hours & Push/i }));
    expect(await screen.findByText(/Opt-In Mobile & Browser Web Push/i)).toBeInTheDocument();
  });
});
