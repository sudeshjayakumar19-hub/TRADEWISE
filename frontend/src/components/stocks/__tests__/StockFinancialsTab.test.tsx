import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { StockFinancialsTab } from "@/components/stocks/StockFinancialsTab";
import type { StockFinancialStatements, StockWorkstationOverview } from "@/types/stocks";

const MOCK_OVERVIEW: StockWorkstationOverview = {
  id: "inst-rel",
  symbol: "RELIANCE",
  exchange: "NSE",
  market: "IN",
  currency: "INR",
  name: "Reliance Industries Ltd",
  isin: "INE002A01018",
  asset_class: "EQUITY",
  sector: "Energy",
  tick_size: "0.05",
  lot_size: 1,
  latest_close: "1277.10",
  previous_close: "1262.70",
  change: "14.40",
  change_percent: "1.14",
  latest_volume: 1000000,
  period_high: "1431.75",
  period_low: "1076.60",
  trading_days_available: 180,
  earliest_candle_at: "2025-04-14T00:00:00Z",
  latest_candle_at: "2025-12-19T00:00:00Z",
  quote: null,
  profile_summary: null,
  alternate_listings: [],
  capabilities: {
    supports_intraday: false,
    supported_intervals: ["1d", "1w", "1mo"],
    supports_streaming: false,
    has_company_profile: true,
    has_fundamentals: true,
    has_financial_statements: true,
    has_news_feed: false,
  },
  provenance: {
    provider: "TRADEWISE Historical Sample",
    provider_key: "sample",
    data_mode: "SAMPLE",
    is_sample: true,
    as_of: "2025-12-19T10:00:00Z",
    exchange: "NSE",
    currency: "INR",
    market_status: "CLOSED",
    is_stale: false,
    dataset_version: "v1.0.0",
    disclaimer: "Sample historical data.",
  },
};

const MOCK_FINANCIALS: StockFinancialStatements = {
  instrument_id: "inst-rel",
  symbol: "RELIANCE",
  exchange: "NSE",
  market: "IN",
  currency: "INR",
  name: "Reliance Industries Ltd",
  asset_class: "EQUITY",
  is_applicable: true,
  inapplicable_reason: null,
  period_type: "ANNUAL",
  consolidation_type: "CONSOLIDATED",
  available_period_types: ["ANNUAL", "QUARTERLY"],
  available_consolidations: ["CONSOLIDATED", "STANDALONE"],
  reporting_currency: "INR",
  display_unit_label: "INR in Crores (₹ Cr)",
  accounting_standard: "IND_AS",
  periods: [
    {
      period_label: "FY2024",
      period_type: "ANNUAL",
      consolidation_type: "CONSOLIDATED",
      fiscal_year: 2024,
      fiscal_quarter: 0,
      period_start_date: "2023-04-01",
      period_end_date: "2024-03-31",
      filing_date: "2024-05-18",
      form_type: "SAMPLE_FY",
      is_restated: false,
      source_accession_id: "SAMPLE-RELIANCE-FY2024",
    },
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
      source_accession_id: "SAMPLE-RELIANCE-FY2025",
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
          period_label: "FY2024",
          value: "8824230000000.0000",
          yoy_change_pct: null,
          qoq_change_pct: null,
          source_tag: "sample:revenue",
        },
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
  balance_sheet: [
    {
      statement_type: "BALANCE_SHEET",
      line_key: "total_assets",
      label: "Total Assets",
      unit_type: "CURRENCY",
      is_derived: false,
      values: [
        {
          period_label: "FY2024",
          value: "17000000000000.0000",
          yoy_change_pct: null,
          qoq_change_pct: null,
          source_tag: "sample:total_assets",
        },
        {
          period_label: "FY2025",
          value: "18500000000000.0000",
          yoy_change_pct: "8.82",
          qoq_change_pct: null,
          source_tag: "sample:total_assets",
        },
      ],
    },
  ],
  cash_flow: [
    {
      statement_type: "CASH_FLOW",
      line_key: "free_cash_flow",
      label: "Free Cash Flow",
      unit_type: "CURRENCY",
      is_derived: true,
      values: [
        {
          period_label: "FY2024",
          value: "390000000000.0000",
          yoy_change_pct: null,
          qoq_change_pct: null,
          source_tag: "derived:ocf_minus_capex",
        },
        {
          period_label: "FY2025",
          value: "432660000000.0000",
          yoy_change_pct: "10.94",
          qoq_change_pct: null,
          source_tag: "derived:ocf_minus_capex",
        },
      ],
    },
  ],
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
    latest_net_debt: "1200000000000.0000",
    latest_cash_to_debt: "0.52",
    latest_fcf_margin_pct: "4.49",
    latest_ocf_to_net_income: "1.35",
    profitable_periods_count: 2,
    total_periods_evaluated: 2,
    positive_revenue_growth_periods: 1,
    analysis_notes: {},
    chart_series: [
      {
        period_label: "FY2024",
        period_end_date: "2024-03-31",
        revenue: "8824230000000.0000",
        gross_profit: "2161936350000.0000",
        operating_income: "1253040660000.0000",
        net_income: "714762630000.0000",
        eps_diluted: "52.90",
        total_assets: "17000000000000.0000",
        total_liabilities: "8500000000000.0000",
        total_equity: "8500000000000.0000",
        cash_and_equivalents: "1800000000000.0000",
        total_debt: "3500000000000.0000",
        operating_cash_flow: "960000000000.0000",
        free_cash_flow: "390000000000.0000",
        gross_margin_pct: "24.50",
        operating_margin_pct: "14.20",
        net_margin_pct: "8.10",
      },
      {
        period_label: "FY2025",
        period_end_date: "2025-03-31",
        revenue: "9636060000000.0000",
        gross_profit: "2360834700000.0000",
        operating_income: "1368320520000.0000",
        net_income: "780520860000.0000",
        eps_diluted: "57.80",
        total_assets: "18500000000000.0000",
        total_liabilities: "9200000000000.0000",
        total_equity: "9300000000000.0000",
        cash_and_equivalents: "2035000000000.0000",
        total_debt: "3906000000000.0000",
        operating_cash_flow: "1053703161000.0000",
        free_cash_flow: "432660000000.0000",
        gross_margin_pct: "24.50",
        operating_margin_pct: "14.20",
        net_margin_pct: "8.10",
      },
    ],
  },
  provenance: {
    provider_key: "sample",
    data_source: "tradewise_sample_fundamentals_v1",
    data_mode: "SAMPLE",
    is_sample: true,
    redistribution_scope: "SAMPLE_ONLY",
    reporting_currency: "INR",
    accounting_standard: "IND_AS",
    as_of: "2025-12-19T10:00:00Z",
    fetched_at: "2025-12-19T10:00:00Z",
    is_stale: false,
    stale_reason: null,
    is_cached: false,
    cache_age_seconds: 0,
    disclaimer: "Sample financial statements for education only.",
  },
};

describe("StockFinancialsTab (M2.3)", () => {
  it("renders Income, Balance Sheet, Cash Flow tables and Performance Charts with explicit provenance", async () => {
    const user = userEvent.setup();
    const onPeriodTypeChange = vi.fn();
    const onConsolidationChange = vi.fn();

    render(
      <StockFinancialsTab
        overview={MOCK_OVERVIEW}
        financials={MOCK_FINANCIALS}
        loading={false}
        error={null}
        periodType="annual"
        consolidation="consolidated"
        onPeriodTypeChange={onPeriodTypeChange}
        onConsolidationChange={onConsolidationChange}
        onRetry={vi.fn()}
      />,
    );

    expect(screen.getByText(/Historical Sample Financial Statements/i)).toBeInTheDocument();
    expect(screen.getByText("Revenue")).toBeInTheDocument();
    expect(screen.getByText("+9.2% YOY")).toBeInTheDocument();

    // Switch to Balance Sheet
    await user.click(screen.getByRole("tab", { name: "Balance Sheet" }));
    expect(screen.getByText("Total Assets")).toBeInTheDocument();

    // Switch to Cash Flow (shows Derived pill on Free Cash Flow)
    await user.click(screen.getByRole("tab", { name: "Cash Flow" }));
    expect(screen.getByText("Free Cash Flow")).toBeInTheDocument();
    expect(screen.getByText("Derived")).toBeInTheDocument();

    // Switch to Performance Charts
    await user.click(screen.getByRole("tab", { name: "Performance Charts" }));
    expect(screen.getByText("Revenue & Operating Income")).toBeInTheDocument();
    expect(screen.getByText("Operating & Free Cash Flow")).toBeInTheDocument();

    // Trigger period & consolidation callbacks
    await user.click(screen.getByRole("button", { name: "Quarterly" }));
    expect(onPeriodTypeChange).toHaveBeenCalledWith("quarterly");
    await user.click(screen.getByRole("button", { name: "Standalone" }));
    expect(onConsolidationChange).toHaveBeenCalledWith("standalone");
  });

  it("renders honest non-applicable state for market indices", () => {
    render(
      <StockFinancialsTab
        overview={{ ...MOCK_OVERVIEW, symbol: "NIFTY50", asset_class: "INDEX" }}
        financials={{
          ...MOCK_FINANCIALS,
          symbol: "NIFTY50",
          asset_class: "INDEX",
          is_applicable: false,
          inapplicable_reason: "NIFTY 50 is a market index.",
          periods: [],
          income_statement: [],
          balance_sheet: [],
          cash_flow: [],
          analysis: null,
        }}
        loading={false}
        error={null}
        periodType="annual"
        consolidation="consolidated"
        onPeriodTypeChange={vi.fn()}
        onConsolidationChange={vi.fn()}
        onRetry={vi.fn()}
      />,
    );

    expect(screen.getByText(/Financial Statements Not Applicable/i)).toBeInTheDocument();
  });
});
