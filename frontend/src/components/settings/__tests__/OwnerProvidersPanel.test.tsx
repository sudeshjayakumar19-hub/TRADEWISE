import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { OwnerProvidersPanel } from "@/components/settings/OwnerProvidersPanel";

const MOCK_DIAGNOSTICS = {
  data_license_mode: "personal_single_user",
  in_market_provider: "upstox_personal",
  us_market_provider: "alpaca_personal",
  disclaimer: "Secret-free owner connectivity diagnostic.",
  providers: [
    {
      provider_key: "upstox_personal",
      provider_name: "Upstox Developer API (Personal · India)",
      market: "IN",
      currency: "INR",
      configured_for_market: true,
      credentials_configured: true,
      oauth_configured: true,
      auth_mode: "OAUTH_UNCONNECTED",
      has_token: false,
      token_expired: true,
      token_expires_at: null,
      status: "TOKEN_EXPIRED",
      verified_live: false,
      ws_state: "DISCONNECTED",
      ws_active_subscriptions: 0,
      market_status: "CLOSED",
      mapped_instruments: 9,
      eligible_instruments: 9,
      total_market_instruments: 9,
      unmapped_symbols: [],
      last_success_at: null,
      freshness_age_seconds: null,
      last_error_at: null,
      last_error_message: "Daily Upstox OAuth token missing or expired (03:30 IST cutoff).",
      avg_latency_ms: null,
      error_count_1h: 0,
    },
    {
      provider_key: "alpaca_personal",
      provider_name: "Alpaca Market Data (IEX · Personal)",
      market: "US",
      currency: "USD",
      configured_for_market: true,
      credentials_configured: true,
      oauth_configured: true,
      auth_mode: "API_KEY",
      has_token: false,
      token_expired: true,
      token_expires_at: null,
      status: "DEGRADED",
      verified_live: false,
      ws_state: "DISCONNECTED",
      ws_active_subscriptions: 0,
      market_status: "OPEN",
      mapped_instruments: 6,
      eligible_instruments: 6,
      total_market_instruments: 9,
      unmapped_symbols: [],
      last_success_at: null,
      freshness_age_seconds: null,
      last_error_at: null,
      last_error_message:
        "Credentials configured — run connection diagnostic to verify live Alpaca response.",
      avg_latency_ms: null,
      error_count_1h: 0,
    },
  ],
};

const MOCK_MAPPINGS = [
  {
    instrument_id: "inst-rel-1",
    symbol: "RELIANCE",
    exchange: "NSE",
    market: "IN",
    asset_class: "EQUITY",
    isin: "INE002A01018",
    provider_key: "upstox_personal",
    provider_symbol: "RELIANCE",
    provider_token: "NSE_EQ|INE002A01018",
    exchange_segment: "NSE_EQ",
    is_active: true,
  },
  {
    instrument_id: "inst-aapl-1",
    symbol: "AAPL",
    exchange: "NASDAQ",
    market: "US",
    asset_class: "EQUITY",
    isin: "US0378331005",
    provider_key: "alpaca_personal",
    provider_symbol: "AAPL",
    provider_token: "AAPL",
    exchange_segment: "NASDAQ",
    is_active: true,
  },
];

describe("OwnerProvidersPanel (M1.5a)", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("stays completely hidden for regular non-owner users", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response(
        JSON.stringify({ is_personal_owner: false, data_license_mode: "sample" }),
        { status: 200, headers: { "Content-Type": "application/json" } },
      ),
    );

    render(
      <MemoryRouter>
        <OwnerProvidersPanel />
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.queryByTestId("owner-providers-panel")).not.toBeInTheDocument();
    });
  });

  it("renders owner diagnostics, runs connection validation, starts OAuth, and triggers historical sync", async () => {
    const user = userEvent.setup();

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = typeof input === "string" ? input : input.toString();
      const method = (init?.method ?? "GET").toUpperCase();

      if (url.includes("/providers/access")) {
        return new Response(
          JSON.stringify({
            is_personal_owner: true,
            data_license_mode: "personal_single_user",
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }
      if (url.includes("/providers/diagnostics")) {
        return new Response(JSON.stringify(MOCK_DIAGNOSTICS), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }
      if (url.includes("/providers/mappings/bootstrap") && method === "POST") {
        return new Response(
          JSON.stringify({
            isins_updated: 0,
            mappings_created: 0,
            mappings_updated: 0,
            mappings_unchanged: 15,
            total_active_mappings: 15,
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }
      if (url.includes("/providers/mappings")) {
        return new Response(JSON.stringify(MOCK_MAPPINGS), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }
      if (url.includes("/providers/sync-jobs")) {
        return new Response(
          JSON.stringify([
            {
              id: "job-1",
              instrument_id: "inst-rel-1",
              symbol: "RELIANCE",
              exchange: "NSE",
              market: "IN",
              provider_key: "upstox_personal",
              interval: "1d",
              range_code: "3m",
              status: "COMPLETED",
              inserted_count: 60,
              updated_count: 0,
              skipped_duplicate_count: 0,
              rejected_invalid_count: 0,
              missing_trading_days_count: 0,
              is_partial: false,
              error_message: null,
              started_at: "2026-04-15T10:00:00Z",
              completed_at: "2026-04-15T10:00:02Z",
            },
          ]),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }
      if (url.includes("/providers/alpaca_personal/validate") && method === "POST") {
        return new Response(
          JSON.stringify({
            provider_key: "alpaca_personal",
            market: "US",
            verified: true,
            status: "HEALTHY",
            data_mode: "REALTIME",
            latency_ms: 82,
            validated_symbol: "AAPL",
            provider_token: "AAPL",
            reference_price: "225.75",
            currency: "USD",
            quoted_at: "2026-04-15T15:00:00Z",
            is_stale: false,
            stale_reason: null,
            error_code: null,
            error_message: null,
            checked_at: "2026-04-15T15:00:01Z",
            disclaimer: "Secret-free owner connectivity diagnostic.",
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }
      if (url.includes("/providers/upstox/authorize-url")) {
        return new Response(
          JSON.stringify({
            provider_key: "upstox_personal",
            authorize_url: "https://api.upstox.com/v2/login/authorization/dialog?state=abc123456",
            state: "abc123456",
            expires_at: "2026-04-15T15:10:00Z",
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }
      if (url.includes("/providers/upstox_personal/sync-history") && method === "POST") {
        return new Response(
          JSON.stringify({
            job_id: "job-2",
            instrument_id: "inst-rel-1",
            symbol: "RELIANCE",
            exchange: "NSE",
            market: "IN",
            currency: "INR",
            interval: "1d",
            range_code: "3m",
            provider_key: "upstox_personal",
            data_source: "Upstox Developer API (Personal)",
            is_sample: false,
            status: "COMPLETED",
            inserted_count: 42,
            updated_count: 1,
            skipped_duplicate_count: 0,
            rejected_invalid_count: 0,
            missing_trading_days: [],
            is_partial: false,
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }

      return new Response(JSON.stringify({ detail: "Not found" }), { status: 404 });
    });

    render(
      <MemoryRouter>
        <OwnerProvidersPanel />
      </MemoryRouter>,
    );

    // Owner panel renders both Upstox and Alpaca cards honestly as Not Live Verified
    expect(await screen.findByTestId("owner-providers-panel")).toBeInTheDocument();
    expect(screen.getByText(/Upstox Developer API/i)).toBeInTheDocument();
    expect(screen.getByText(/Alpaca Market Data/i)).toBeInTheDocument();
    expect(screen.getAllByText(/Not Live Verified/i)).toHaveLength(2);
    expect(screen.getByText("INE002A01018")).toBeInTheDocument();
    expect(screen.getByText("US0378331005")).toBeInTheDocument();

    // Run connection diagnostic on Alpaca card (second button)
    const diagButtons = screen.getAllByRole("button", { name: /Run Connection Diagnostic/i });
    await user.click(diagButtons[1]);
    expect(await screen.findByText(/Verified Live Quote/i)).toBeInTheDocument();
    expect(screen.getByText(/USD 225.75/i)).toBeInTheDocument();

    // Initiate Upstox OAuth session with CSRF state
    const oauthButtons = screen.getAllByRole("button", { name: /Connect OAuth/i });
    await user.click(oauthButtons[0]);
    expect(await screen.findByRole("link", { name: /Open Provider OAuth/i })).toBeInTheDocument();

    // Trigger historical OHLCV sync
    await user.click(screen.getByRole("button", { name: /Sync History/i }));
    expect(await screen.findByText(/Inserted: 42/i)).toBeInTheDocument();
  });
});
