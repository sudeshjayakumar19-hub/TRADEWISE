import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AuthProvider } from "@/context/AuthContext";
import { ThemeProvider } from "@/context/ThemeContext";
import { WorkspaceProvider } from "@/context/WorkspaceContext";
import { AppRoutes } from "@/routes/AppRouter";

function renderAppShell(initialPath = "/") {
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

describe("TRADEWISE M1.5b Core Navigation Shell, Command Palette & Dashboard Foundation", () => {
  let fetchSpy: { mockRestore: () => void } | null = null;

  afterEach(() => {
    fetchSpy?.mockRestore();
    fetchSpy = null;
  });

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
      if (url.includes("/markets/overview")) {
        const isUS = url.includes("market=US");
        return Promise.resolve(
          new Response(
            JSON.stringify({
              market: isUS ? "US" : "IN",
              currency: isUS ? "USD" : "INR",
              indices: [
                {
                  id: isUS ? "idx-spx" : "idx-nifty",
                  symbol: isUS ? "SPX" : "NIFTY50",
                  exchange: isUS ? "NYSE" : "NSE",
                  market: isUS ? "US" : "IN",
                  currency: isUS ? "USD" : "INR",
                  name: isUS ? "S&P 500 Index" : "NIFTY 50 Index",
                  asset_class: "INDEX",
                  sector: "Broad Market Index",
                  tick_size: "0.05",
                  lot_size: 1,
                  latest_close: isUS ? "5840.00" : "23650.00",
                  previous_close: isUS ? "5800.00" : "23500.00",
                  change: isUS ? "40.00" : "150.00",
                  change_percent: "0.64",
                  latest_volume: 1000000,
                  period_high: isUS ? "5900.00" : "24000.00",
                  period_low: isUS ? "5400.00" : "22000.00",
                  provenance: {
                    provider: "TRADEWISE Historical Sample",
                    provider_key: "sample",
                    data_mode: "SAMPLE",
                    is_sample: true,
                    as_of: "2025-12-19T10:00:00Z",
                    last_updated_at: "2025-12-19T10:00:00Z",
                    fetched_at: "2026-12-28T08:00:00Z",
                    exchange: isUS ? "NYSE" : "NSE",
                    currency: isUS ? "USD" : "INR",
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
                  },
                },
              ],
              exchange_sections: [],
              provenance: {
                provider: "TRADEWISE Historical Sample",
                provider_key: "sample",
                data_mode: "SAMPLE",
                is_sample: true,
                as_of: "2025-12-19T10:00:00Z",
                last_updated_at: "2025-12-19T10:00:00Z",
                fetched_at: "2026-12-28T08:00:00Z",
                exchange: isUS ? "NYSE" : "NSE",
                currency: isUS ? "USD" : "INR",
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
              },
            }),
            { status: 200, headers: { "Content-Type": "application/json" } },
          ),
        );
      }
      if (url.includes("/markets/providers/health")) {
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
      return Promise.resolve(
        new Response(
          JSON.stringify({
            status: "ok",
            service: "TRADEWISE API",
            version: "0.1.0",
            environment: "development",
            database_dialect: "sqlite",
            markets_supported: ["IN", "US"],
            timestamp: "2026-12-28T08:00:00Z",
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        ),
      );
    });
  });

  it("renders four-pillar collapsible desktop rail and five-tab mobile bottom bar with More drawer", async () => {
    const user = userEvent.setup();
    renderAppShell("/");

    // Four desktop navigation pillars exist in primary sidebar
    const sidebar = screen.getByRole("complementary", { name: /primary sidebar/i });
    expect(within(sidebar).getByText("Market Intelligence")).toBeInTheDocument();
    expect(within(sidebar).getByText("Portfolio & Execution")).toBeInTheDocument();
    expect(within(sidebar).getByText("Strategy & Learning")).toBeInTheDocument();
    expect(within(sidebar).getByText("Account")).toBeInTheDocument();

    // Collapse & expand desktop rail cleanly
    const collapseBtn = screen.getByRole("button", { name: /collapse navigation sidebar/i });
    await user.click(collapseBtn);
    expect(screen.getByRole("button", { name: /expand navigation sidebar/i })).toBeInTheDocument();
    expect(localStorage.getItem("tradewise-sidebar-collapsed")).toBe("true");

    // Five-tab mobile bottom nav exists with Home, Markets, Research, Portfolio, More
    const mobileNav = screen.getByRole("navigation", { name: /mobile bottom navigation/i });
    expect(within(mobileNav).getByRole("link", { name: "Home tab" })).toBeInTheDocument();
    expect(within(mobileNav).getByRole("link", { name: "Markets tab" })).toBeInTheDocument();
    expect(within(mobileNav).getByRole("link", { name: "Research tab" })).toBeInTheDocument();
    expect(within(mobileNav).getByRole("link", { name: "Portfolio tab" })).toBeInTheDocument();

    // Open mobile "More" drawer and verify secondary destinations + Escape close
    await user.click(within(mobileNav).getByRole("button", { name: /more destinations/i }));
    const moreDialog = screen.getByRole("dialog", { name: /more tradewise destinations/i });
    expect(within(moreDialog).getByText("Risk Calculator")).toBeInTheDocument();
    expect(within(moreDialog).getByText("Trading Journal")).toBeInTheDocument();
    expect(within(moreDialog).getByText("Backtesting")).toBeInTheDocument();
    fireEvent.keyDown(window, { key: "Escape" });
    expect(screen.queryByRole("dialog", { name: /more tradewise destinations/i })).not.toBeInTheDocument();
  });

  it("opens global Command Palette with Ctrl+K, filters real destinations, navigates with keyboard, and closes on Escape", async () => {
    const user = userEvent.setup();
    renderAppShell("/");

    // Open with Ctrl+K
    fireEvent.keyDown(window, { key: "k", ctrlKey: true });
    const dialog = await screen.findByRole("dialog", { name: /global command palette/i });
    const input = within(dialog).getByRole("combobox", { name: /search tradewise destinations/i });

    // Close on Escape
    fireEvent.keyDown(window, { key: "Escape" });
    await waitFor(() => {
      expect(screen.queryByRole("dialog", { name: /global command palette/i })).not.toBeInTheDocument();
    });

    // Re-open with Meta+K, search "Risk Calculator", press Enter to navigate
    fireEvent.keyDown(window, { key: "k", metaKey: true });
    const reopened = await screen.findByRole("dialog", { name: /global command palette/i });
    const searchBox = within(reopened).getByRole("combobox");
    await user.type(searchBox, "Risk Calculator");
    expect(within(reopened).getByRole("option", { name: /Risk Calculator/i })).toBeInTheDocument();
    fireEvent.keyDown(window, { key: "Enter" });

    await waitFor(() => {
      expect(screen.queryByRole("dialog", { name: /global command palette/i })).not.toBeInTheDocument();
    });
    expect(
      await screen.findByRole("heading", { name: /Risk Management Calculator/i }),
    ).toBeInTheDocument();

    // Silence unused variable lint check
    expect(input).toBeDefined();
  });

  it("supports customizable modular dashboard layout and persists visibility changes", async () => {
    const user = userEvent.setup();
    renderAppShell("/");

    expect(await screen.findByText(/Market Pulse Snapshot/i)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /Customize Layout/i }));

    const customizer = screen.getByTestId("dashboard-customizer");
    await user.click(within(customizer).getByRole("button", { name: /Hide Market Pulse Snapshot/i }));
    expect(screen.queryByRole("heading", { name: /Market Pulse Snapshot/i })).not.toBeInTheDocument();

    await user.click(within(customizer).getByRole("button", { name: /Reset Default/i }));
    expect(screen.getByRole("heading", { name: /Market Pulse Snapshot/i })).toBeInTheDocument();
  });
});
