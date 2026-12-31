import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AuthProvider } from "@/context/AuthContext";
import { ThemeProvider } from "@/context/ThemeContext";
import { WorkspaceProvider } from "@/context/WorkspaceContext";
import { AppRoutes } from "@/routes/AppRouter";

// Stub TradingView Lightweight Charts canvas calls cleanly for JSDOM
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

function makeProvenance(market: "IN" | "US") {
  return {
    provider: "TRADEWISE Historical Sample",
    provider_key: "sample",
    data_mode: "SAMPLE",
    is_sample: true,
    as_of: "2025-12-19T10:00:00Z",
    last_updated_at: "2025-12-19T10:00:00Z",
    fetched_at: "2026-12-28T09:00:00Z",
    exchange: market === "IN" ? "NSE" : "NASDAQ",
    currency: market === "IN" ? "INR" : "USD",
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
}

function makeStockOverview(market: "IN" | "US") {
  const isIN = market === "IN";
  return {
    id: isIN ? "inst-reliance-nse" : "inst-aapl-nasdaq",
    symbol: isIN ? "RELIANCE" : "AAPL",
    exchange: isIN ? "NSE" : "NASDAQ",
    market,
    currency: isIN ? "INR" : "USD",
    name: isIN ? "Reliance Industries Ltd" : "Apple Inc.",
    isin: isIN ? "INE002A01018" : "US0378331005",
    asset_class: "EQUITY",
    sector: isIN ? "Energy & Conglomerate" : "Technology",
    tick_size: isIN ? "0.0500" : "0.0100",
    lot_size: 1,
    latest_close: isIN ? "1284.5000" : "228.4000",
    previous_close: isIN ? "1270.0000" : "225.1000",
    change: isIN ? "14.5000" : "3.3000",
    change_percent: isIN ? "1.1417" : "1.4660",
    latest_volume: 6540000,
    period_high: isIN ? "1390.0000" : "245.0000",
    period_low: isIN ? "1150.0000" : "195.0000",
    trading_days_available: 120,
    earliest_candle_at: "2025-07-01T00:00:00Z",
    latest_candle_at: "2025-12-19T00:00:00Z",
    quote: {
      instrument_id: isIN ? "inst-reliance-nse" : "inst-aapl-nasdaq",
      symbol: isIN ? "RELIANCE" : "AAPL",
      exchange: isIN ? "NSE" : "NASDAQ",
      market,
      currency: isIN ? "INR" : "USD",
      last_price: isIN ? "1284.5000" : "228.4000",
      previous_close: isIN ? "1270.0000" : "225.1000",
      open_price: isIN ? "1272.0000" : "226.0000",
      high_price: isIN ? "1290.0000" : "230.0000",
      low_price: isIN ? "1268.0000" : "224.8000",
      bid_price: null,
      ask_price: null,
      change: isIN ? "14.5000" : "3.3000",
      change_percent: isIN ? "1.1417" : "1.4660",
      volume: 6540000,
      provenance: makeProvenance(market),
    },
    profile_summary: null,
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
    provenance: makeProvenance(market),
  };
}

function makeCandles(market: "IN" | "US") {
  return {
    instrument_id: market === "IN" ? "inst-reliance-nse" : "inst-aapl-nasdaq",
    symbol: market === "IN" ? "RELIANCE" : "AAPL",
    exchange: market === "IN" ? "NSE" : "NASDAQ",
    market,
    currency: market === "IN" ? "INR" : "USD",
    interval: "1d",
    range_code: "6m",
    candles: [
      {
        timestamp: "2025-12-18T00:00:00Z",
        time: 1766016000,
        open: "1265.00",
        high: "1276.00",
        low: "1260.00",
        close: "1270.00",
        volume: 5200000,
      },
      {
        timestamp: "2025-12-19T00:00:00Z",
        time: 1766102400,
        open: "1272.00",
        high: "1290.00",
        low: "1268.00",
        close: "1284.50",
        volume: 6540000,
      },
    ],
    provenance: makeProvenance(market),
  };
}

function renderAt(path: string) {
  return render(
    <ThemeProvider>
      <WorkspaceProvider>
        <AuthProvider>
          <MemoryRouter initialEntries={[path]}>
            <AppRoutes />
          </MemoryRouter>
        </AuthProvider>
      </WorkspaceProvider>
    </ThemeProvider>,
  );
}

describe("TRADEWISE M2.1 Stock Workstation (/stocks/:symbol)", () => {
  let fetchSpy: { mockRestore: () => void } | null = null;

  beforeEach(() => {
    localStorage.clear();
  });

  afterEach(() => {
    fetchSpy?.mockRestore();
    fetchSpy = null;
  });

  function installFetchMock(options?: { authenticated?: boolean }) {
    const isAuth = Boolean(options?.authenticated);
    let isWatchlisted = true;

    fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation((input, init) => {
      const url = typeof input === "string" ? input : input.toString();
      const method = (init?.method ?? "GET").toUpperCase();

      if (url.endsWith("/users/me")) {
        if (!isAuth) {
          return Promise.resolve(
            new Response(JSON.stringify({ detail: "Authentication required." }), {
              status: 401,
              headers: { "Content-Type": "application/json" },
            }),
          );
        }
        return Promise.resolve(
          new Response(
            JSON.stringify({
              id: "user-1",
              email: "trader@tradewise.test",
              full_name: "Demo Trader",
              is_email_verified: true,
              created_at: "2026-01-01T00:00:00Z",
              preferences: { theme: "dark", default_market: "IN" },
            }),
            { status: 200, headers: { "Content-Type": "application/json" } },
          ),
        );
      }

      if (url.includes("/providers/access")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({ is_personal_owner: false, data_license_mode: "sample" }),
            { status: 200, headers: { "Content-Type": "application/json" } },
          ),
        );
      }

      if (url.includes("/markets/providers/status")) {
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

      if (url.includes("/stocks/UNKNOWNTICKER")) {
        return Promise.resolve(
          new Response(JSON.stringify({ detail: "Instrument 'UNKNOWNTICKER' not found." }), {
            status: 404,
            headers: { "Content-Type": "application/json" },
          }),
        );
      }

      if (url.includes("/stocks/RELIANCE/fundamentals") || url.includes("/stocks/AAPL/fundamentals")) {
        const isIN = url.includes("RELIANCE");
        return Promise.resolve(
          new Response(
            JSON.stringify({
              instrument_id: isIN ? "inst-reliance-nse" : "inst-aapl-nasdaq",
              symbol: isIN ? "RELIANCE" : "AAPL",
              exchange: isIN ? "NSE" : "NASDAQ",
              market: isIN ? "IN" : "US",
              currency: isIN ? "INR" : "USD",
              name: isIN ? "Reliance Industries Ltd" : "Apple Inc.",
              asset_class: "EQUITY",
              is_applicable: true,
              inapplicable_reason: null,
              reporting_period_label: "FY2025",
              filing_date: "2025-05-18",
              form_type: "SAMPLE_FY",
              native_unit_scale: isIN ? "CRORES" : "MILLIONS",
              profile: {
                instrument_id: isIN ? "inst-reliance-nse" : "inst-aapl-nasdaq",
                symbol: isIN ? "RELIANCE" : "AAPL",
                exchange: isIN ? "NSE" : "NASDAQ",
                market: isIN ? "IN" : "US",
                currency: isIN ? "INR" : "USD",
                name: isIN ? "Reliance Industries Ltd" : "Apple Inc.",
                sector: isIN ? "Energy & Conglomerate" : "Technology",
                industry: isIN ? "Energy & Conglomerate" : "Consumer Technology",
                sub_industry: null,
                description: isIN
                  ? "Reliance Industries sample educational profile."
                  : "Apple Inc. sample educational profile.",
                headquarters: isIN ? "Mumbai, India" : "Cupertino, California",
                website_url: isIN ? "https://www.ril.com" : "https://www.apple.com",
                founded_year: isIN ? 1958 : 1976,
                employees: 164000,
                fiscal_year_end_month: isIN ? 3 : 9,
                accounting_standard: isIN ? "IND_AS" : "US_GAAP",
                cik: isIN ? null : "0000320193",
                reporting_currency: isIN ? "INR" : "USD",
                shares_outstanding: 15000000000,
                market_cap: isIN ? "17380000000000.0000" : "3426000000000.0000",
                provenance: {
                  provider_key: "sample",
                  data_source: "tradewise_sample_fundamentals_v1",
                  data_mode: "SAMPLE",
                  is_sample: true,
                  redistribution_scope: "SAMPLE_ONLY",
                  reporting_currency: isIN ? "INR" : "USD",
                  accounting_standard: isIN ? "IND_AS" : "US_GAAP",
                  as_of: "2025-12-19T10:00:00Z",
                  fetched_at: "2026-12-29T09:00:00Z",
                  is_stale: false,
                  stale_reason: null,
                  is_cached: false,
                  cache_age_seconds: 0,
                  disclaimer: "Sample educational fundamentals.",
                },
              },
              latest_snapshot: null,
              historical_snapshots: [],
              methodology_notes: {},
              provenance: {
                provider_key: "sample",
                data_source: "tradewise_sample_fundamentals_v1",
                data_mode: "SAMPLE",
                is_sample: true,
                redistribution_scope: "SAMPLE_ONLY",
                reporting_currency: isIN ? "INR" : "USD",
                accounting_standard: isIN ? "IND_AS" : "US_GAAP",
                as_of: "2025-12-19T10:00:00Z",
                fetched_at: "2026-12-29T09:00:00Z",
                is_stale: false,
                stale_reason: null,
                is_cached: false,
                cache_age_seconds: 0,
                disclaimer: "Sample educational fundamentals.",
              },
            }),
            { status: 200, headers: { "Content-Type": "application/json" } },
          ),
        );
      }

      if (url.includes("/stocks/RELIANCE/my-activity")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              instrument_id: "inst-reliance-nse",
              symbol: "RELIANCE",
              exchange: "NSE",
              market: "IN",
              currency: "INR",
              is_watchlisted: isWatchlisted,
              watchlists: [
                {
                  watchlist_id: "wl-in-1",
                  watchlist_name: "India Core",
                  is_default: true,
                  contains_instrument: isWatchlisted,
                },
              ],
              paper_account: {
                account_id: "acct-in-1",
                account_name: "India Virtual Account",
                market: "IN",
                currency: "INR",
                available_cash: "493500.0000",
                cash_balance: "493500.0000",
                is_simulated: true,
              },
              paper_position: {
                quantity: "5.000000",
                reserved_quantity: "0.000000",
                average_cost: "1280.0000",
                realized_pnl: "0.0000",
                reference_price: "1284.5000",
                market_value: "6422.5000",
                unrealized_pnl: "22.5000",
              },
              recent_orders: [
                {
                  id: "ord-1",
                  side: "BUY",
                  order_type: "MARKET",
                  quantity: "5.000000",
                  limit_price: null,
                  executed_price: "1280.0000",
                  status: "FILLED",
                  created_at: "2026-12-28T09:00:00Z",
                },
              ],
              recent_trades: [],
              journal_entries: [
                {
                  id: "jrn-1",
                  source_type: "MANUAL",
                  status: "OPEN",
                  strategy_name: "SMA Pullback",
                  entry_date: "2026-12-28T09:00:00Z",
                  entry_price: "1280.0000",
                  exit_price: null,
                  quantity: "5.000000",
                  actual_pnl: null,
                  notes_preview: "Higher low confirmation.",
                },
              ],
              backtest_runs: [
                {
                  id: "bt-1",
                  strategy_key: "sma_crossover",
                  strategy_name: "SMA Crossover",
                  timeframe: "1d",
                  total_return_percent: "6.4200",
                  total_trades: 4,
                  status: "COMPLETED",
                  created_at: "2026-12-28T08:00:00Z",
                },
              ],
              disclaimer:
                "Paper positions, orders, executions, and backtests are simulated virtual-money records scoped strictly to your authenticated TRADEWISE account.",
            }),
            { status: 200, headers: { "Content-Type": "application/json" } },
          ),
        );
      }

      if (
        url.includes("/stocks/RELIANCE") &&
        !url.includes("/financials") &&
        !url.includes("/research")
      ) {
        return Promise.resolve(
          new Response(JSON.stringify(makeStockOverview("IN")), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          }),
        );
      }

      if (url.includes("/stocks/RELIANCE/financials") || url.includes("/stocks/AAPL/financials")) {
        const market: "IN" | "US" = url.includes("/AAPL/") ? "US" : "IN";
        const currency = market === "IN" ? "INR" : "USD";
        return Promise.resolve(
          new Response(
            JSON.stringify({
              instrument_id: market === "IN" ? "inst-reliance-nse" : "inst-aapl-nasdaq",
              symbol: market === "IN" ? "RELIANCE" : "AAPL",
              exchange: market === "IN" ? "NSE" : "NASDAQ",
              market,
              currency,
              name: market === "IN" ? "Reliance Industries Ltd" : "Apple Inc.",
              asset_class: "EQUITY",
              is_applicable: true,
              inapplicable_reason: null,
              period_type: "ANNUAL",
              consolidation_type: "CONSOLIDATED",
              available_period_types: ["ANNUAL", "QUARTERLY"],
              available_consolidations: ["CONSOLIDATED"],
              reporting_currency: currency,
              display_unit_label: market === "IN" ? "INR in Crores (₹ Cr)" : "USD in Millions ($M)",
              accounting_standard: market === "IN" ? "IND_AS" : "US_GAAP",
              periods: [
                {
                  period_label: "FY2025",
                  period_type: "ANNUAL",
                  consolidation_type: "CONSOLIDATED",
                  fiscal_year: 2025,
                  fiscal_quarter: 0,
                  period_start_date: "2024-04-01",
                  period_end_date: "2025-03-31",
                  filing_date: "2025-05-18",
                  form_type: "SAMPLE_FY",
                  is_restated: false,
                  source_accession_id: "SAMPLE-FY2025",
                },
              ],
              income_statement: [
                {
                  statement_type: "INCOME",
                  line_key: "revenue",
                  label: "Revenue",
                  unit_type: "CURRENCY",
                  is_derived: false,
                  values: [
                    {
                      period_label: "FY2025",
                      value: "9636060000000.0000",
                      yoy_change_pct: "9.20",
                      qoq_change_pct: null,
                      source_tag: "sample:revenue",
                    },
                  ],
                },
              ],
              balance_sheet: [],
              cash_flow: [],
              analysis: {
                revenue_cagr_pct: "9.20",
                latest_revenue_yoy_pct: "9.20",
                latest_revenue_qoq_pct: null,
                latest_net_income_yoy_pct: "9.20",
                latest_gross_margin_pct: "24.50",
                latest_operating_margin_pct: "14.20",
                latest_net_margin_pct: "8.10",
                latest_current_ratio: "1.25",
                latest_debt_to_equity: "0.42",
                latest_net_debt: "1000000000000.0000",
                latest_cash_to_debt: "0.50",
                latest_fcf_margin_pct: "4.50",
                latest_ocf_to_net_income: "1.30",
                profitable_periods_count: 1,
                total_periods_evaluated: 1,
                positive_revenue_growth_periods: 1,
                analysis_notes: {},
                chart_series: [],
              },
              provenance: {
                provider_key: "sample",
                data_source: "tradewise_sample_fundamentals_v1",
                data_mode: "SAMPLE",
                is_sample: true,
                redistribution_scope: "SAMPLE_ONLY",
                reporting_currency: currency,
                accounting_standard: market === "IN" ? "IND_AS" : "US_GAAP",
                as_of: "2025-12-19T10:00:00Z",
                fetched_at: "2025-12-19T10:00:00Z",
                is_stale: false,
                stale_reason: null,
                is_cached: false,
                cache_age_seconds: 0,
                disclaimer: "Sample financial statements for education only.",
              },
            }),
            { status: 200, headers: { "Content-Type": "application/json" } },
          ),
        );
      }

      if (url.includes("/stocks/AAPL")) {
        return Promise.resolve(
          new Response(JSON.stringify(makeStockOverview("US")), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          }),
        );
      }

      if (url.includes("/instruments/") && url.includes("/candles")) {
        const market = url.includes("aapl") ? "US" : "IN";
        return Promise.resolve(
          new Response(JSON.stringify(makeCandles(market)), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          }),
        );
      }

      if (url.includes("/instruments/") && url.includes("/indicators")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              instrument_id: "inst-reliance-nse",
              interval: "1d",
              range_code: "6m",
              indicators: [],
              provenance: makeProvenance("IN"),
            }),
            { status: 200, headers: { "Content-Type": "application/json" } },
          ),
        );
      }

      if (url.includes("/watchlists/wl-in-1/items") && method === "DELETE") {
        isWatchlisted = false;
        return Promise.resolve(
          new Response(JSON.stringify({ id: "wl-in-1", name: "India Core", items: [] }), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          }),
        );
      }

      return Promise.resolve(
        new Response(JSON.stringify({}), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        }),
      );
    });
  }

  it("renders India stock hero (INR), provenance, locked intraday notice, and honest M2.2 placeholder", async () => {
    installFetchMock({ authenticated: false });
    const user = userEvent.setup();
    renderAt("/stocks/RELIANCE");

    expect(
      await screen.findByRole("heading", { name: "Reliance Industries Ltd" }, { timeout: 5000 }),
    ).toBeInTheDocument();
    expect(screen.getByTestId("stock-hero-price")).toHaveTextContent("₹1,284.50");
    expect(screen.getAllByText(/IN · INR ₹/i).length).toBeGreaterThan(0);
    expect(screen.getByText(/Intraday intervals \(1m, 5m, 15m, 1h\) locked/i)).toBeInTheDocument();
    expect(screen.getAllByText(/HISTORICAL SAMPLE DATA/i).length).toBeGreaterThan(0);

    // Switch to Fundamentals tab -> renders Company Profile & Sample Fundamentals disclosure
    await user.click(screen.getByRole("tab", { name: /Fundamentals/i }));
    expect(
      await screen.findByText(/Reliance Industries sample educational profile/i),
    ).toBeInTheDocument();

    // Switch to Financial Statements tab -> renders M2.3 sample statements with explicit disclosure
    await user.click(screen.getByRole("tab", { name: /Financial Statements/i }));
    expect(
      await screen.findByText(/Historical Sample Financial Statements/i, {}, { timeout: 4000 }),
    ).toBeInTheDocument();
  });

  it("renders US stock hero (USD), supports keyboard tab navigation, and shows guest sign-in prompt", async () => {
    installFetchMock({ authenticated: false });
    const user = userEvent.setup();
    renderAt("/stocks/AAPL?market=US");

    expect(await screen.findByRole("heading", { name: "Apple Inc." })).toBeInTheDocument();
    expect(screen.getByTestId("stock-hero-price")).toHaveTextContent("$228.40");
    expect(screen.getAllByText(/US · USD \$/i).length).toBeGreaterThan(0);

    // Keyboard navigate to the last tab (My Activity) via End key
    const overviewTab = screen.getByRole("tab", { name: /Overview & Chart/i });
    overviewTab.focus();
    await user.keyboard("{End}");

    expect(
      await screen.findByText(/Sign in to view your isolated activity for AAPL/i),
    ).toBeInTheDocument();
  });

  it("renders tenant-isolated My Activity for authenticated user and toggles watchlist membership", async () => {
    installFetchMock({ authenticated: true });
    const user = userEvent.setup();
    renderAt("/stocks/RELIANCE");

    expect(
      await screen.findByRole("heading", { name: "Reliance Industries Ltd" }, { timeout: 5000 }),
    ).toBeInTheDocument();

    await user.click(screen.getByRole("tab", { name: /My Activity/i }));
    expect(await screen.findByText("India Virtual Account")).toBeInTheDocument();
    expect(screen.getByText("SMA Pullback")).toBeInTheDocument();
    expect(screen.getByText("SMA Crossover")).toBeInTheDocument();
    expect(screen.getByText(/Tracked/i)).toBeInTheDocument();

    // Toggle watchlist removal
    await user.click(screen.getByRole("button", { name: "Remove" }));
    await waitFor(() => {
      expect(screen.getByText(/Not Tracked/i)).toBeInTheDocument();
    });
  });

  it("renders an honest 404 Not Found state for unknown symbols", async () => {
    installFetchMock({ authenticated: false });
    renderAt("/stocks/UNKNOWNTICKER");

    expect(
      await screen.findByRole("heading", { name: /Instrument “UNKNOWNTICKER” Not Found/i }),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/TRADEWISE never fabricates prices or listings for unknown symbols/i),
    ).toBeInTheDocument();
  });
});
