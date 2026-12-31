import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { StockFundamentals, StockWorkstationOverview } from "@/types/stocks";
import { StockFundamentalsTab } from "@/components/stocks/StockFundamentalsTab";

function makeOverview(overrides?: Partial<StockWorkstationOverview>): StockWorkstationOverview {
  return {
    id: "inst-1",
    symbol: "HDFCBANK",
    exchange: "NSE",
    market: "IN",
    currency: "INR",
    name: "HDFC Bank Ltd",
    isin: "INE040A01034",
    asset_class: "EQUITY",
    sector: "Financial Services",
    tick_size: "0.0500",
    lot_size: 1,
    latest_close: "1720.0000",
    previous_close: "1705.0000",
    change: "15.0000",
    change_percent: "0.8800",
    latest_volume: 10000000,
    period_high: "1800.0000",
    period_low: "1500.0000",
    trading_days_available: 180,
    earliest_candle_at: "2025-04-14T10:00:00Z",
    latest_candle_at: "2025-12-19T10:00:00Z",
    quote: null,
    profile_summary: null,
    alternate_listings: [],
    capabilities: {
      supports_intraday: false,
      supported_intervals: ["1d", "1w", "1mo"],
      supports_streaming: false,
      has_company_profile: true,
      has_fundamentals: true,
      has_financial_statements: false,
      has_news_feed: false,
    },
    provenance: {
      provider: "tradewise_historical_sample_v1",
      provider_key: "sample",
      data_mode: "SAMPLE",
      is_sample: true,
      as_of: "2025-12-19T10:00:00Z",
      dataset_version: "2025-H2-historical-demo-v1",
      disclaimer: "Historical sample data.",
    },
    ...overrides,
  };
}

function makeFundamentals(overrides?: Partial<StockFundamentals>): StockFundamentals {
  const provenance = {
    provider_key: "sample",
    data_source: "tradewise_sample_fundamentals_v1",
    data_mode: "SAMPLE" as const,
    is_sample: true,
    redistribution_scope: "SAMPLE_ONLY" as const,
    reporting_currency: "INR" as const,
    accounting_standard: "IND_AS" as const,
    as_of: "2025-12-19T10:00:00Z",
    fetched_at: "2026-12-29T09:00:00Z",
    is_stale: false,
    stale_reason: null,
    is_cached: true,
    cache_age_seconds: 12,
    disclaimer: "Simulated historical sample fundamentals for education.",
  };

  return {
    instrument_id: "inst-1",
    symbol: "HDFCBANK",
    exchange: "NSE",
    market: "IN",
    currency: "INR",
    name: "HDFC Bank Ltd",
    asset_class: "EQUITY",
    is_applicable: true,
    inapplicable_reason: null,
    reporting_period_label: "FY2025",
    filing_date: "2025-05-18",
    form_type: "SAMPLE_FY",
    native_unit_scale: "CRORES",
    profile: {
      instrument_id: "inst-1",
      symbol: "HDFCBANK",
      exchange: "NSE",
      market: "IN",
      currency: "INR",
      name: "HDFC Bank Ltd",
      sector: "Financial Services",
      industry: "Financial Services",
      sub_industry: "Private Sector Banking",
      description: "Full-service Indian private-sector bank. (Educational sample profile.)",
      headquarters: "Mumbai, Maharashtra, India",
      website_url: "https://www.hdfcbank.com",
      founded_year: 1994,
      employees: 213000,
      fiscal_year_end_month: 3,
      accounting_standard: "IND_AS",
      cik: null,
      reporting_currency: "INR",
      shares_outstanding: 7_620_000_000,
      market_cap: "13106400000000.0000",
      provenance,
    },
    latest_snapshot: {
      as_of_date: "2025-03-31",
      period_basis: "FY",
      currency: "INR",
      market_cap: "13106400000000.0000",
      revenue_ttm: "2882000000000.0000",
      revenue_growth_yoy_pct: "14.5000",
      gross_profit_ttm: null,
      operating_income_ttm: "893420000000.0000",
      net_income_ttm: "648450000000.0000",
      gross_margin_pct: null,
      operating_margin_pct: "31.0000",
      net_margin_pct: "22.5000",
      eps_basic_ttm: "85.1000",
      eps_diluted_ttm: "84.6700",
      pe_ratio: "20.3100",
      pb_ratio: "3.0700",
      roe_pct: "15.2000",
      roce_pct: null,
      debt_to_equity: "1.3500",
      operating_cash_flow_ttm: "745717500000.0000",
      free_cash_flow_ttm: "702487500000.0000",
      dividend_yield_pct: "1.0900",
      price_used: "1720.0000",
      price_as_of: "2025-12-19T10:00:00Z",
      is_derived: true,
      reported_fields: ["revenue_ttm", "net_income_ttm", "eps_basic_ttm", "eps_diluted_ttm"],
      metric_notes: {
        roce_pct: "N/A: ROCE is not applicable to banking/financial institutions.",
        gross_profit_ttm: "N/A: Banking/financial entities do not report gross profit.",
      },
      is_stale: false,
      stale_reason: null,
      fetched_at: "2026-12-29T09:00:00Z",
    },
    historical_snapshots: [],
    methodology_notes: {},
    provenance,
    ...overrides,
  };
}

describe("StockFundamentalsTab (M2.2)", () => {
  it("renders India company profile, INR Crores formatting, sample disclosure, and honest banking N/A notes", () => {
    render(
      <StockFundamentalsTab
        overview={makeOverview()}
        fundamentals={makeFundamentals()}
        loading={false}
        error={null}
        onRetry={vi.fn()}
      />,
    );

    expect(screen.getAllByText(/HISTORICAL SAMPLE FUNDAMENTALS/i).length).toBeGreaterThan(0);
    expect(screen.getByText(/Mumbai, Maharashtra, India/i)).toBeInTheDocument();
    expect(screen.getAllByText(/₹13,10,640 Cr/i).length).toBeGreaterThan(0);
    expect(screen.getByText("20.31x")).toBeInTheDocument();
    expect(screen.getByText("+14.50%")).toBeInTheDocument();
    expect(
      screen.getByText(/ROCE is not applicable to banking\/financial institutions/i),
    ).toBeInTheDocument();
    expect(screen.getAllByText("Reported").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Derived").length).toBeGreaterThan(0);
  });

  it("renders Official SEC Filing badge and USD formatting for US equities", () => {
    const usOverview = makeOverview({
      symbol: "AAPL",
      exchange: "NASDAQ",
      market: "US",
      currency: "USD",
      name: "Apple Inc.",
    });
    const usProv = {
      provider_key: "sec_edgar",
      data_source: "sec_edgar_xbrl_api",
      data_mode: "OFFICIAL_FILING" as const,
      is_sample: false,
      redistribution_scope: "PUBLIC_DOMAIN" as const,
      reporting_currency: "USD" as const,
      accounting_standard: "US_GAAP" as const,
      as_of: "2025-11-01T21:00:00Z",
      fetched_at: "2026-12-29T09:00:00Z",
      is_stale: false,
      stale_reason: null,
      is_cached: false,
      cache_age_seconds: 0,
      disclaimer: "U.S. SEC EDGAR official XBRL filing data (public domain).",
    };
    const usFundamentals = makeFundamentals({
      symbol: "AAPL",
      exchange: "NASDAQ",
      market: "US",
      currency: "USD",
      name: "Apple Inc.",
      profile: {
        ...makeFundamentals().profile!,
        symbol: "AAPL",
        exchange: "NASDAQ",
        market: "US",
        currency: "USD",
        name: "Apple Inc.",
        cik: "0000320193",
        headquarters: "CUPERTINO, CA",
        reporting_currency: "USD",
        accounting_standard: "US_GAAP",
        market_cap: "3450000000000.0000",
        provenance: usProv,
      },
      latest_snapshot: {
        ...makeFundamentals().latest_snapshot!,
        currency: "USD",
        market_cap: "3450000000000.0000",
        revenue_ttm: "429000000000.0000",
        metric_notes: {},
      },
      provenance: usProv,
    });

    render(
      <StockFundamentalsTab
        overview={usOverview}
        fundamentals={usFundamentals}
        loading={false}
        error={null}
        onRetry={vi.fn()}
      />,
    );

    expect(screen.getByText(/OFFICIAL SEC FILING/i)).toBeInTheDocument();
    expect(screen.getByText(/SEC CIK 0000320193/i)).toBeInTheDocument();
    expect(screen.getAllByText("$3.45T").length).toBeGreaterThan(0);
    expect(screen.getByText("$429.00B")).toBeInTheDocument();
  });

  it("renders honest non-applicable state for market indices", () => {
    const idxOverview = makeOverview({
      symbol: "NIFTY50",
      name: "NIFTY 50 Index",
      asset_class: "INDEX",
    });
    const idxFundamentals = makeFundamentals({
      symbol: "NIFTY50",
      name: "NIFTY 50 Index",
      asset_class: "INDEX",
      is_applicable: false,
      inapplicable_reason: "NIFTY 50 Index is a market index.",
      profile: null,
      latest_snapshot: null,
    });

    render(
      <StockFundamentalsTab
        overview={idxOverview}
        fundamentals={idxFundamentals}
        loading={false}
        error={null}
        onRetry={vi.fn()}
      />,
    );

    expect(screen.getByText(/Fundamentals Not Applicable for NSE:NIFTY50/i)).toBeInTheDocument();
  });
});
