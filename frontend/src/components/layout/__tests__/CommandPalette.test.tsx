import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AuthProvider } from "@/context/AuthContext";
import { ThemeProvider } from "@/context/ThemeContext";
import { WorkspaceProvider } from "@/context/WorkspaceContext";
import { AppRoutes } from "@/routes/AppRouter";

vi.mock("lightweight-charts", () => {
  const noopSeries = () => ({
    setData: vi.fn(),
    applyOptions: vi.fn(),
    priceScale: () => ({ applyOptions: vi.fn() }),
  });
  return {
    ColorType: { Solid: "solid" },
    CrosshairMode: { Normal: 0 },
    LineStyle: { Dashed: 2, Dotted: 1, Solid: 0 },
    createChart: vi.fn(() => ({
      addCandlestickSeries: vi.fn(noopSeries),
      addLineSeries: vi.fn(noopSeries),
      addHistogramSeries: vi.fn(noopSeries),
      applyOptions: vi.fn(),
      priceScale: () => ({ applyOptions: vi.fn() }),
      timeScale: () => ({ fitContent: vi.fn() }),
      subscribeCrosshairMove: vi.fn(),
      unsubscribeCrosshairMove: vi.fn(),
      remove: vi.fn(),
    })),
  };
});

const SAMPLE_PROVENANCE_US = {
  provider: "TRADEWISE Historical Sample",
  provider_key: "sample",
  data_mode: "SAMPLE",
  is_sample: true,
  as_of: "2025-12-19T10:00:00Z",
  last_updated_at: "2025-12-19T10:00:00Z",
  fetched_at: "2026-12-29T09:00:00Z",
  exchange: "NASDAQ",
  currency: "USD",
  market_status: "CLOSED",
  delay_minutes: null,
  is_stale: false,
  stale_reason: null,
  is_cached: false,
  cache_age_seconds: null,
  cache_expires_at: null,
  redistribution_scope: "SAMPLE_ONLY",
  dataset_version: "2025-H2-historical-demo-v1",
  disclaimer: "Historical sample demonstration dataset.",
};

function renderShell(initialPath = "/") {
  return render(
    <ThemeProvider>
      <WorkspaceProvider>
        <AuthProvider>
          <MemoryRouter initialEntries={[initialPath]}>
            <AppRoutes />
          </MemoryRouter>
        </AuthProvider>
      </WorkspaceProvider>
    </ThemeProvider>,
  );
}

describe("Global Command Palette Enter, Click, Escape & Focus Accessibility", () => {
  let fetchSpy: { mockRestore: () => void } | null = null;

  beforeEach(() => {
    localStorage.clear();
    fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      const url = typeof input === "string" ? input : input.toString();

      if (url.endsWith("/users/me")) {
        return Promise.resolve(
          new Response(JSON.stringify({ detail: "Authentication required." }), {
            status: 401,
            headers: { "Content-Type": "application/json" },
          }),
        );
      }

      if (url.includes("/markets/IN/overview")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              market: "IN",
              currency: "INR",
              exchanges: ["NSE", "BSE"],
              indices: [],
              exchange_sections: [],
              provenance: { ...SAMPLE_PROVENANCE_US, exchange: "NSE", currency: "INR" },
            }),
            { status: 200, headers: { "Content-Type": "application/json" } },
          ),
        );
      }

      if (url.includes("/markets/US/overview")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              market: "US",
              currency: "USD",
              exchanges: ["NYSE", "NASDAQ"],
              indices: [],
              exchange_sections: [
                {
                  exchange: "NASDAQ",
                  instrument_count: 1,
                  instruments: [
                    {
                      id: "inst-aapl-nasdaq",
                      symbol: "AAPL",
                      exchange: "NASDAQ",
                      market: "US",
                      currency: "USD",
                      name: "Apple Inc.",
                      asset_class: "EQUITY",
                      sector: "Technology",
                      tick_size: "0.0100",
                      lot_size: 1,
                      latest_close: "230.3400",
                      previous_close: "229.2600",
                      change: "1.0800",
                      change_percent: "0.4700",
                      latest_volume: 42000000,
                      period_high: "245.0000",
                      period_low: "195.0000",
                      provenance: SAMPLE_PROVENANCE_US,
                    },
                  ],
                },
              ],
              provenance: SAMPLE_PROVENANCE_US,
            }),
            { status: 200, headers: { "Content-Type": "application/json" } },
          ),
        );
      }

      if (url.includes("/stocks/AAPL")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              id: "inst-aapl-nasdaq",
              symbol: "AAPL",
              exchange: "NASDAQ",
              market: "US",
              currency: "USD",
              name: "Apple Inc.",
              isin: "US0378331005",
              asset_class: "EQUITY",
              sector: "Technology",
              tick_size: "0.0100",
              lot_size: 1,
              latest_close: "230.3400",
              previous_close: "229.2600",
              change: "1.0800",
              change_percent: "0.4700",
              latest_volume: 42000000,
              period_high: "245.0000",
              period_low: "195.0000",
              trading_days_available: 120,
              earliest_candle_at: "2025-07-01T00:00:00Z",
              latest_candle_at: "2025-12-19T00:00:00Z",
              quote: null,
              alternate_listings: [],
              capabilities: {
                supports_intraday: false,
                supported_intervals: ["1d", "1w", "1mo"],
                supports_streaming: false,
                has_company_profile: false,
                has_fundamentals: false,
                has_financial_statements: false,
                has_news_feed: false,
              },
              provenance: SAMPLE_PROVENANCE_US,
            }),
            { status: 200, headers: { "Content-Type": "application/json" } },
          ),
        );
      }

      if (url.includes("/instruments/") && url.includes("/candles")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              instrument_id: "inst-aapl-nasdaq",
              symbol: "AAPL",
              exchange: "NASDAQ",
              market: "US",
              currency: "USD",
              interval: "1d",
              range_code: "6m",
              candles: [],
              provenance: SAMPLE_PROVENANCE_US,
            }),
            { status: 200, headers: { "Content-Type": "application/json" } },
          ),
        );
      }

      if (url.includes("/instruments/") && url.includes("/indicators")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              instrument_id: "inst-aapl-nasdaq",
              interval: "1d",
              range_code: "6m",
              indicators: [],
              provenance: SAMPLE_PROVENANCE_US,
            }),
            { status: 200, headers: { "Content-Type": "application/json" } },
          ),
        );
      }

      if (url.includes("/markets/providers/")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              data_license_mode: "sample",
              personal_owner_session_active: false,
              providers: [],
            }),
            { status: 200, headers: { "Content-Type": "application/json" } },
          ),
        );
      }

      if (url.includes("/markets/quotes/batch")) {
        return Promise.resolve(
          new Response(JSON.stringify({ quotes: [] }), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          }),
        );
      }

      return Promise.resolve(
        new Response(
          JSON.stringify({
            status: "ok",
            service: "TRADEWISE API",
            version: "0.1.0",
            environment: "development",
            database_dialect: "sqlite",
            markets_supported: ["IN", "US"],
            timestamp: "2026-12-29T09:00:00Z",
          }),
          {
            status: 200,
            headers: { "Content-Type": "application/json" },
          },
        ),
      );
    });
  });

  afterEach(() => {
    fetchSpy?.mockRestore();
    fetchSpy = null;
  });

  it("navigates to /stocks/AAPL via trigger click + ArrowDown + Enter, closes immediately, and never reopens or bounces focus to trigger", async () => {
    const user = userEvent.setup();
    renderShell("/");

    const triggerBtn = screen.getByRole("button", { name: /open command palette/i });
    await user.click(triggerBtn);

    const dialog = await screen.findByRole("dialog", { name: /global command palette/i });
    const combobox = within(dialog).getByRole("combobox", {
      name: /search tradewise destinations/i,
    });

    await user.type(combobox, "AAPL");
    const aaplOption = await within(dialog).findByRole("option", { name: /NASDAQ:AAPL/i });
    expect(aaplOption).toBeInTheDocument();

    // Move selection from US Markets shortcut -> NASDAQ:AAPL, then press Enter
    await user.keyboard("{ArrowDown}{Enter}");

    // Palette must close immediately and navigate to Apple Inc. workstation
    await waitFor(() => {
      expect(
        screen.queryByRole("dialog", { name: /global command palette/i }),
      ).not.toBeInTheDocument();
    });
    expect(await screen.findByRole("heading", { name: "Apple Inc." })).toBeInTheDocument();

    // Allow rAF & timers to flush; palette must stay closed and focus must land on #main-content, not triggerBtn
    await waitFor(() => {
      expect(document.activeElement).not.toBe(triggerBtn);
    });
    expect(
      screen.queryByRole("dialog", { name: /global command palette/i }),
    ).not.toBeInTheDocument();
  });

  it("closes immediately when clicking a result and navigates to destination", async () => {
    const user = userEvent.setup();
    renderShell("/");

    await user.click(screen.getByRole("button", { name: /open command palette/i }));
    const dialog = await screen.findByRole("dialog", { name: /global command palette/i });
    await user.click(within(dialog).getByRole("option", { name: /Risk Calculator/i }));

    await waitFor(() => {
      expect(
        screen.queryByRole("dialog", { name: /global command palette/i }),
      ).not.toBeInTheDocument();
    });
    expect(
      await screen.findByRole("heading", { name: /Risk Management Calculator/i }),
    ).toBeInTheDocument();
  });

  it("closes on Escape and restores focus asynchronously to the trigger button", async () => {
    const user = userEvent.setup();
    renderShell("/");

    const triggerBtn = screen.getByRole("button", { name: /open command palette/i });
    await user.click(triggerBtn);
    await screen.findByRole("dialog", { name: /global command palette/i });

    await user.keyboard("{Escape}");

    await waitFor(() => {
      expect(
        screen.queryByRole("dialog", { name: /global command palette/i }),
      ).not.toBeInTheDocument();
    });
    await waitFor(() => {
      expect(document.activeElement).toBe(triggerBtn);
    });
  });

  it("supports Home/End/Arrow keyboard navigation and closes without reopening on Workspace action Enter", async () => {
    const user = userEvent.setup();
    renderShell("/");

    fireEvent.keyDown(window, { key: "k", ctrlKey: true });
    const dialog = await screen.findByRole("dialog", { name: /global command palette/i });
    const combobox = within(dialog).getByRole("combobox");

    await user.type(combobox, "Compact");
    expect(
      within(dialog).getByRole("option", { name: /Switch to Compact Density/i }),
    ).toBeInTheDocument();

    await user.keyboard("{End}{Home}{Enter}");

    await waitFor(() => {
      expect(
        screen.queryByRole("dialog", { name: /global command palette/i }),
      ).not.toBeInTheDocument();
    });
    expect(localStorage.getItem("tradewise-density")).toBe("compact");
    expect(
      screen.queryByRole("dialog", { name: /global command palette/i }),
    ).not.toBeInTheDocument();
  });
});
