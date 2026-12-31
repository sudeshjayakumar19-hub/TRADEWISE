import type { CurrencyCode, MarketCode } from "@/config/markets";
import type {
  CandleInterval,
  DataProvenance,
  QuoteSnapshotResponse,
} from "@/types/market";

export interface StockAlternateListing {
  instrument_id: string;
  symbol: string;
  exchange: string;
  market: MarketCode;
  currency: CurrencyCode;
}

export interface StockCapabilities {
  supports_intraday: boolean;
  supported_intervals: CandleInterval[];
  supports_streaming: boolean;
  has_company_profile: boolean;
  has_fundamentals: boolean;
  has_financial_statements: boolean;
  has_news_feed: boolean;
}

export type FundamentalsDataMode =
  | "OFFICIAL_FILING"
  | "LIVE"
  | "DELAYED"
  | "EOD"
  | "SAMPLE"
  | "UNAVAILABLE";

export type FundamentalsRedistributionScope =
  | "SAMPLE_ONLY"
  | "PERSONAL_ONLY"
  | "PUBLIC_DOMAIN"
  | "COMMERCIAL_DISPLAY";

export type AccountingStandard = "IND_AS" | "US_GAAP" | "IFRS" | "UNKNOWN";

export interface FundamentalsProvenance {
  provider_key: string;
  data_source: string;
  data_mode: FundamentalsDataMode;
  is_sample: boolean;
  redistribution_scope: FundamentalsRedistributionScope;
  reporting_currency: CurrencyCode;
  accounting_standard: AccountingStandard;
  as_of: string;
  fetched_at: string;
  is_stale: boolean;
  stale_reason: string | null;
  is_cached: boolean;
  cache_age_seconds: number | null;
  disclaimer: string;
}

export interface CompanyProfile {
  instrument_id: string;
  symbol: string;
  exchange: string;
  market: MarketCode;
  currency: CurrencyCode;
  name: string;
  sector: string | null;
  industry: string | null;
  sub_industry: string | null;
  description: string | null;
  headquarters: string | null;
  website_url: string | null;
  founded_year: number | null;
  employees: number | null;
  fiscal_year_end_month: number | null;
  accounting_standard: AccountingStandard;
  cik: string | null;
  reporting_currency: CurrencyCode;
  shares_outstanding: number | null;
  market_cap: string | null;
  provenance: FundamentalsProvenance;
}

export interface FundamentalMetricSnapshot {
  as_of_date: string;
  period_basis: "TTM" | "FY";
  currency: CurrencyCode;
  market_cap: string | null;
  revenue_ttm: string | null;
  revenue_growth_yoy_pct: string | null;
  gross_profit_ttm: string | null;
  operating_income_ttm: string | null;
  net_income_ttm: string | null;
  gross_margin_pct: string | null;
  operating_margin_pct: string | null;
  net_margin_pct: string | null;
  eps_basic_ttm: string | null;
  eps_diluted_ttm: string | null;
  pe_ratio: string | null;
  pb_ratio: string | null;
  roe_pct: string | null;
  roce_pct: string | null;
  debt_to_equity: string | null;
  operating_cash_flow_ttm: string | null;
  free_cash_flow_ttm: string | null;
  dividend_yield_pct: string | null;
  price_used: string | null;
  price_as_of: string | null;
  is_derived: boolean;
  reported_fields: string[];
  metric_notes: Record<string, string>;
  is_stale: boolean;
  stale_reason: string | null;
  fetched_at: string;
}

export interface StockFundamentals {
  instrument_id: string;
  symbol: string;
  exchange: string;
  market: MarketCode;
  currency: CurrencyCode;
  name: string;
  asset_class: "EQUITY" | "INDEX" | "ETF";
  is_applicable: boolean;
  inapplicable_reason: string | null;
  reporting_period_label: string | null;
  filing_date: string | null;
  form_type: string | null;
  native_unit_scale: string | null;
  profile: CompanyProfile | null;
  latest_snapshot: FundamentalMetricSnapshot | null;
  historical_snapshots: FundamentalMetricSnapshot[];
  methodology_notes: Record<string, string>;
  provenance: FundamentalsProvenance;
}

export interface FinancialStatementPeriodColumn {
  period_label: string;
  period_type: "ANNUAL" | "QUARTERLY" | "TTM";
  consolidation_type: "CONSOLIDATED" | "STANDALONE";
  fiscal_year: number;
  fiscal_quarter: number;
  period_start_date: string | null;
  period_end_date: string;
  filing_date: string | null;
  form_type: string | null;
  is_restated: boolean;
  source_accession_id: string | null;
}

export interface FinancialPeriodCell {
  period_label: string;
  value: string | null;
  yoy_change_pct: string | null;
  qoq_change_pct: string | null;
  source_tag: string | null;
}

export interface FinancialStatementRow {
  statement_type: "INCOME" | "BALANCE_SHEET" | "CASH_FLOW";
  line_key: string;
  label: string;
  unit_type: "CURRENCY" | "PER_SHARE" | "SHARES" | "RATIO" | "PERCENT";
  is_derived: boolean;
  values: FinancialPeriodCell[];
}

export interface FinancialChartPoint {
  period_label: string;
  period_end_date: string;
  revenue: string | null;
  gross_profit: string | null;
  operating_income: string | null;
  net_income: string | null;
  eps_diluted: string | null;
  total_assets: string | null;
  total_liabilities: string | null;
  total_equity: string | null;
  cash_and_equivalents: string | null;
  total_debt: string | null;
  operating_cash_flow: string | null;
  free_cash_flow: string | null;
  gross_margin_pct: string | null;
  operating_margin_pct: string | null;
  net_margin_pct: string | null;
}

export interface FinancialAnalysisSummary {
  revenue_cagr_pct: string | null;
  latest_revenue_yoy_pct: string | null;
  latest_revenue_qoq_pct: string | null;
  latest_net_income_yoy_pct: string | null;
  latest_gross_margin_pct: string | null;
  latest_operating_margin_pct: string | null;
  latest_net_margin_pct: string | null;
  latest_current_ratio: string | null;
  latest_debt_to_equity: string | null;
  latest_net_debt: string | null;
  latest_cash_to_debt: string | null;
  latest_fcf_margin_pct: string | null;
  latest_ocf_to_net_income: string | null;
  profitable_periods_count: number;
  total_periods_evaluated: number;
  positive_revenue_growth_periods: number;
  analysis_notes: Record<string, string>;
  chart_series: FinancialChartPoint[];
}

export interface StockFinancialStatements {
  instrument_id: string;
  symbol: string;
  exchange: string;
  market: MarketCode;
  currency: CurrencyCode;
  name: string;
  asset_class: "EQUITY" | "INDEX" | "ETF";
  is_applicable: boolean;
  inapplicable_reason: string | null;
  period_type: "ANNUAL" | "QUARTERLY";
  consolidation_type: "CONSOLIDATED" | "STANDALONE";
  available_period_types: string[];
  available_consolidations: string[];
  reporting_currency: CurrencyCode;
  display_unit_label: string;
  accounting_standard: AccountingStandard;
  periods: FinancialStatementPeriodColumn[];
  income_statement: FinancialStatementRow[];
  balance_sheet: FinancialStatementRow[];
  cash_flow: FinancialStatementRow[];
  analysis: FinancialAnalysisSummary | null;
  provenance: FundamentalsProvenance;
}

export interface ResearchCitation {
  source_label: string;
  period_label: string | null;
  metric_key: string;
  metric_value: string;
  as_of: string;
  is_sample: boolean;
}

export interface CitedInsight {
  title: string;
  detail: string;
  category: "GROWTH" | "PROFITABILITY" | "BALANCE_SHEET" | "CASH_FLOW" | "VALUATION" | "TECHNICAL";
  citation: ResearchCitation;
}

export interface ValuationContext {
  current_pe: string | null;
  current_pb: string | null;
  current_dividend_yield_pct: string | null;
  historical_snapshots_available: number;
  summary_note: string;
}

export interface TechnicalContext {
  latest_close: string | null;
  sma_20: string | null;
  ema_20: string | null;
  price_vs_sma20_pct: string | null;
  rsi_14: string | null;
  rsi_zone: "OVERSOLD" | "NEUTRAL" | "ELEVATED" | "UNAVAILABLE";
  macd_histogram: string | null;
  bollinger_position: "BELOW_LOWER" | "INSIDE_BANDS" | "ABOVE_UPPER" | "UNAVAILABLE";
  atr_14: string | null;
  atr_pct_of_price: string | null;
  volatility_30d_annualized_pct: string | null;
  summary_notes: string[];
}

export interface FilingReference {
  period_label: string;
  form_type: string | null;
  filing_date: string | null;
  period_end_date: string;
  source_accession_id: string | null;
  is_restated: boolean;
  is_sample: boolean;
}

export interface StockResearch {
  instrument_id: string;
  symbol: string;
  exchange: string;
  market: MarketCode;
  currency: CurrencyCode;
  name: string;
  asset_class: "EQUITY" | "INDEX" | "ETF";
  business_overview: string | null;
  strengths: CitedInsight[];
  risk_watchpoints: CitedInsight[];
  valuation_context: ValuationContext;
  technical_context: TechnicalContext;
  filing_references: FilingReference[];
  news_feed_status: "PLANNED_PHASE_4" | "ACTIVE";
  ai_context_ready: boolean;
  citations_count: number;
  provenance: DataProvenance;
  fundamentals_provenance: FundamentalsProvenance | null;
  disclaimer: string;
}

export interface StockCompareItem {
  instrument_id: string;
  symbol: string;
  exchange: string;
  market: MarketCode;
  currency: CurrencyCode;
  name: string;
  sector: string | null;
  latest_close: string | null;
  change_percent: string | null;
  market_cap: string | null;
  pe_ratio: string | null;
  pb_ratio: string | null;
  roe_pct: string | null;
  roce_pct: string | null;
  revenue_growth_yoy_pct: string | null;
  operating_margin_pct: string | null;
  net_margin_pct: string | null;
  debt_to_equity: string | null;
  free_cash_flow_ttm: string | null;
  dividend_yield_pct: string | null;
  is_sample: boolean;
}

export interface StockCompareResponse {
  market: MarketCode;
  currency: CurrencyCode;
  items: StockCompareItem[];
  disclaimer: string;
}

export interface ScreenerItem {
  instrument_id: string;
  symbol: string;
  exchange: string;
  market: MarketCode;
  currency: CurrencyCode;
  name: string;
  sector: string | null;
  latest_close: string | null;
  change_percent: string | null;
  latest_volume: number | null;
  market_cap: string | null;
  pe_ratio: string | null;
  pb_ratio: string | null;
  roe_pct: string | null;
  revenue_growth_yoy_pct: string | null;
  dividend_yield_pct: string | null;
  is_sample: boolean;
}

export interface SectorBreadthItem {
  sector: string;
  count: number;
  advancers: number;
  decliners: number;
  avg_change_percent: string | null;
}

export interface MarketScreenerResponse {
  market: MarketCode;
  currency: CurrencyCode;
  total_matched: number;
  items: ScreenerItem[];
  available_sectors: string[];
  available_exchanges: string[];
  sector_breadth: SectorBreadthItem[];
  provenance: DataProvenance;
}

export interface StockWorkstationOverview {
  id: string;
  symbol: string;
  exchange: string;
  market: MarketCode;
  currency: CurrencyCode;
  name: string;
  isin: string | null;
  asset_class: "EQUITY" | "INDEX" | "ETF";
  sector: string | null;
  tick_size: string;
  lot_size: number;
  latest_close: string | null;
  previous_close: string | null;
  change: string | null;
  change_percent: string | null;
  latest_volume: number | null;
  period_high: string | null;
  period_low: string | null;
  trading_days_available: number;
  earliest_candle_at: string | null;
  latest_candle_at: string | null;
  quote: QuoteSnapshotResponse | null;
  profile_summary: CompanyProfile | null;
  alternate_listings: StockAlternateListing[];
  capabilities: StockCapabilities;
  provenance: DataProvenance;
}

export interface StockWatchlistMembership {
  watchlist_id: string;
  watchlist_name: string;
  is_default: boolean;
  contains_instrument: boolean;
}

export interface StockPaperAccountSnippet {
  account_id: string;
  account_name: string;
  market: MarketCode;
  currency: CurrencyCode;
  available_cash: string;
  cash_balance: string;
  is_simulated: boolean;
}

export interface StockPaperPositionSnippet {
  quantity: string;
  reserved_quantity: string;
  average_cost: string;
  realized_pnl: string;
  reference_price: string | null;
  market_value: string | null;
  unrealized_pnl: string | null;
}

export interface StockPaperOrderSnippet {
  id: string;
  side: string;
  order_type: string;
  quantity: string;
  limit_price: string | null;
  executed_price: string | null;
  status: string;
  created_at: string;
}

export interface StockPaperTradeSnippet {
  id: string;
  side: string;
  quantity: string;
  executed_price: string;
  simulated_fee: string;
  net_amount: string;
  simulated_realized_pnl: string | null;
  executed_at: string;
}

export interface StockJournalEntrySnippet {
  id: string;
  source_type: string;
  status: string;
  strategy_name: string | null;
  entry_date: string;
  entry_price: string;
  exit_price: string | null;
  quantity: string;
  actual_pnl: string | null;
  notes_preview: string | null;
}

export interface StockBacktestRunSnippet {
  id: string;
  strategy_key: string;
  strategy_name: string;
  timeframe: string;
  total_return_percent: string | null;
  total_trades: number;
  status: string;
  created_at: string;
}

export interface StockMyActivity {
  instrument_id: string;
  symbol: string;
  exchange: string;
  market: MarketCode;
  currency: CurrencyCode;
  is_watchlisted: boolean;
  watchlists: StockWatchlistMembership[];
  paper_account: StockPaperAccountSnippet | null;
  paper_position: StockPaperPositionSnippet | null;
  recent_orders: StockPaperOrderSnippet[];
  recent_trades: StockPaperTradeSnippet[];
  journal_entries: StockJournalEntrySnippet[];
  backtest_runs: StockBacktestRunSnippet[];
  disclaimer: string;
}
