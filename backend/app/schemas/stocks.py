from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel

from app.providers.base import CandleInterval
from app.providers.fundamentals.base import (
    AccountingStandard,
    FundamentalsDataMode,
    FundamentalsRedistributionScope,
)
from app.schemas.market import DataProvenanceResponse, QuoteSnapshotResponse


class StockAlternateListingResponse(BaseModel):
    instrument_id: uuid.UUID
    symbol: str
    exchange: str
    market: Literal["IN", "US"]
    currency: Literal["INR", "USD"]


class StockCapabilitiesResponse(BaseModel):
    supports_intraday: bool
    supported_intervals: list[CandleInterval]
    supports_streaming: bool
    has_company_profile: bool = False
    has_fundamentals: bool = False
    has_financial_statements: bool = False
    has_news_feed: bool = False


class StockWorkstationOverviewResponse(BaseModel):
    """Authoritative stock workstation overview payload backed strictly by verified market data."""

    id: uuid.UUID
    symbol: str
    exchange: str
    market: Literal["IN", "US"]
    currency: Literal["INR", "USD"]
    name: str
    isin: str | None = None
    asset_class: Literal["EQUITY", "INDEX", "ETF"]
    sector: str | None = None
    tick_size: Decimal
    lot_size: int

    # Price & historical range summary (strictly from active provider; never fabricated)
    latest_close: Decimal | None = None
    previous_close: Decimal | None = None
    change: Decimal | None = None
    change_percent: Decimal | None = None
    latest_volume: int | None = None
    period_high: Decimal | None = None
    period_low: Decimal | None = None
    trading_days_available: int = 0
    earliest_candle_at: datetime | None = None
    latest_candle_at: datetime | None = None

    quote: QuoteSnapshotResponse | None = None
    profile_summary: CompanyProfileResponse | None = None
    alternate_listings: list[StockAlternateListingResponse] = []
    capabilities: StockCapabilitiesResponse
    provenance: DataProvenanceResponse


class FundamentalsProvenanceResponse(BaseModel):
    provider_key: str
    data_source: str
    data_mode: FundamentalsDataMode
    is_sample: bool
    redistribution_scope: FundamentalsRedistributionScope
    reporting_currency: Literal["INR", "USD"]
    accounting_standard: AccountingStandard
    as_of: datetime
    fetched_at: datetime
    is_stale: bool = False
    stale_reason: str | None = None
    is_cached: bool = False
    cache_age_seconds: int | None = None
    disclaimer: str


class CompanyProfileResponse(BaseModel):
    instrument_id: uuid.UUID
    symbol: str
    exchange: str
    market: Literal["IN", "US"]
    currency: Literal["INR", "USD"]
    name: str
    sector: str | None = None
    industry: str | None = None
    sub_industry: str | None = None
    description: str | None = None
    headquarters: str | None = None
    website_url: str | None = None
    founded_year: int | None = None
    employees: int | None = None
    fiscal_year_end_month: int | None = None
    accounting_standard: AccountingStandard = "UNKNOWN"
    cik: str | None = None
    reporting_currency: Literal["INR", "USD"]
    shares_outstanding: int | None = None
    market_cap: Decimal | None = None
    provenance: FundamentalsProvenanceResponse


class FundamentalMetricSnapshotResponse(BaseModel):
    as_of_date: date
    period_basis: Literal["TTM", "FY"]
    currency: Literal["INR", "USD"]
    market_cap: Decimal | None = None
    revenue_ttm: Decimal | None = None
    revenue_growth_yoy_pct: Decimal | None = None
    gross_profit_ttm: Decimal | None = None
    operating_income_ttm: Decimal | None = None
    net_income_ttm: Decimal | None = None
    gross_margin_pct: Decimal | None = None
    operating_margin_pct: Decimal | None = None
    net_margin_pct: Decimal | None = None
    eps_basic_ttm: Decimal | None = None
    eps_diluted_ttm: Decimal | None = None
    pe_ratio: Decimal | None = None
    pb_ratio: Decimal | None = None
    roe_pct: Decimal | None = None
    roce_pct: Decimal | None = None
    debt_to_equity: Decimal | None = None
    operating_cash_flow_ttm: Decimal | None = None
    free_cash_flow_ttm: Decimal | None = None
    dividend_yield_pct: Decimal | None = None
    price_used: Decimal | None = None
    price_as_of: datetime | None = None
    is_derived: bool = True
    reported_fields: list[str] = []
    metric_notes: dict[str, str] = {}
    is_stale: bool = False
    stale_reason: str | None = None
    fetched_at: datetime


class FundamentalsProviderHealthResponse(BaseModel):
    provider_key: str
    provider_name: str
    market: Literal["IN", "US"]
    status: Literal["HEALTHY", "DEGRADED", "TOKEN_EXPIRED", "UNCONFIGURED", "SAMPLE_ONLY"]
    data_mode: FundamentalsDataMode
    redistribution_scope: FundamentalsRedistributionScope
    last_success_at: datetime | None = None
    last_error_message: str | None = None


class StockFundamentalsResponse(BaseModel):
    """Normalized company profile, latest & historical fundamental metrics, and provenance."""

    instrument_id: uuid.UUID
    symbol: str
    exchange: str
    market: Literal["IN", "US"]
    currency: Literal["INR", "USD"]
    name: str
    asset_class: Literal["EQUITY", "INDEX", "ETF"]
    is_applicable: bool
    inapplicable_reason: str | None = None
    reporting_period_label: str | None = None
    filing_date: date | None = None
    form_type: str | None = None
    native_unit_scale: str | None = None
    profile: CompanyProfileResponse | None = None
    latest_snapshot: FundamentalMetricSnapshotResponse | None = None
    historical_snapshots: list[FundamentalMetricSnapshotResponse] = []
    methodology_notes: dict[str, str] = {}
    provenance: FundamentalsProvenanceResponse


class FundamentalsSyncResponse(BaseModel):
    instrument_id: uuid.UUID
    symbol: str
    exchange: str
    market: Literal["IN", "US"]
    provider_key: str
    data_mode: FundamentalsDataMode
    is_sample: bool
    profile_synced: bool
    periods_synced: int
    snapshots_synced: int
    synced_at: datetime


class FinancialStatementPeriodColumn(BaseModel):
    period_label: str
    period_type: Literal["ANNUAL", "QUARTERLY", "TTM"]
    consolidation_type: Literal["CONSOLIDATED", "STANDALONE"]
    fiscal_year: int
    fiscal_quarter: int
    period_start_date: date | None = None
    period_end_date: date
    filing_date: date | None = None
    form_type: str | None = None
    is_restated: bool = False
    source_accession_id: str | None = None


class FinancialPeriodCellResponse(BaseModel):
    period_label: str
    value: Decimal | None = None
    yoy_change_pct: Decimal | None = None
    qoq_change_pct: Decimal | None = None
    source_tag: str | None = None


class FinancialStatementRowResponse(BaseModel):
    statement_type: Literal["INCOME", "BALANCE_SHEET", "CASH_FLOW"]
    line_key: str
    label: str
    unit_type: Literal["CURRENCY", "PER_SHARE", "SHARES", "RATIO", "PERCENT"]
    is_derived: bool = False
    values: list[FinancialPeriodCellResponse] = []


class FinancialChartPointResponse(BaseModel):
    period_label: str
    period_end_date: date
    revenue: Decimal | None = None
    gross_profit: Decimal | None = None
    operating_income: Decimal | None = None
    net_income: Decimal | None = None
    eps_diluted: Decimal | None = None
    total_assets: Decimal | None = None
    total_liabilities: Decimal | None = None
    total_equity: Decimal | None = None
    cash_and_equivalents: Decimal | None = None
    total_debt: Decimal | None = None
    operating_cash_flow: Decimal | None = None
    free_cash_flow: Decimal | None = None
    gross_margin_pct: Decimal | None = None
    operating_margin_pct: Decimal | None = None
    net_margin_pct: Decimal | None = None


class FinancialAnalysisSummaryResponse(BaseModel):
    revenue_cagr_pct: Decimal | None = None
    latest_revenue_yoy_pct: Decimal | None = None
    latest_revenue_qoq_pct: Decimal | None = None
    latest_net_income_yoy_pct: Decimal | None = None
    latest_gross_margin_pct: Decimal | None = None
    latest_operating_margin_pct: Decimal | None = None
    latest_net_margin_pct: Decimal | None = None
    latest_current_ratio: Decimal | None = None
    latest_debt_to_equity: Decimal | None = None
    latest_net_debt: Decimal | None = None
    latest_cash_to_debt: Decimal | None = None
    latest_fcf_margin_pct: Decimal | None = None
    latest_ocf_to_net_income: Decimal | None = None
    profitable_periods_count: int = 0
    total_periods_evaluated: int = 0
    positive_revenue_growth_periods: int = 0
    analysis_notes: dict[str, str] = {}
    chart_series: list[FinancialChartPointResponse] = []


class StockFinancialStatementsResponse(BaseModel):
    """Multi-period Income, Balance Sheet & Cash Flow statements with YoY/QoQ analysis."""

    instrument_id: uuid.UUID
    symbol: str
    exchange: str
    market: Literal["IN", "US"]
    currency: Literal["INR", "USD"]
    name: str
    asset_class: Literal["EQUITY", "INDEX", "ETF"]
    is_applicable: bool
    inapplicable_reason: str | None = None
    period_type: Literal["ANNUAL", "QUARTERLY"]
    consolidation_type: Literal["CONSOLIDATED", "STANDALONE"]
    available_period_types: list[str] = []
    available_consolidations: list[str] = []
    reporting_currency: Literal["INR", "USD"]
    display_unit_label: str
    accounting_standard: AccountingStandard = "UNKNOWN"
    periods: list[FinancialStatementPeriodColumn] = []
    income_statement: list[FinancialStatementRowResponse] = []
    balance_sheet: list[FinancialStatementRowResponse] = []
    cash_flow: list[FinancialStatementRowResponse] = []
    analysis: FinancialAnalysisSummaryResponse | None = None
    provenance: FundamentalsProvenanceResponse


class ResearchCitationResponse(BaseModel):
    source_label: str
    period_label: str | None = None
    metric_key: str
    metric_value: str
    as_of: datetime
    is_sample: bool = True


class CitedInsightResponse(BaseModel):
    title: str
    detail: str
    category: Literal[
        "GROWTH",
        "PROFITABILITY",
        "BALANCE_SHEET",
        "CASH_FLOW",
        "VALUATION",
        "TECHNICAL",
    ]
    citation: ResearchCitationResponse


class ValuationContextResponse(BaseModel):
    current_pe: Decimal | None = None
    current_pb: Decimal | None = None
    current_dividend_yield_pct: Decimal | None = None
    historical_snapshots_available: int = 0
    summary_note: str


class TechnicalContextResponse(BaseModel):
    latest_close: Decimal | None = None
    sma_20: Decimal | None = None
    ema_20: Decimal | None = None
    price_vs_sma20_pct: Decimal | None = None
    rsi_14: Decimal | None = None
    rsi_zone: Literal["OVERSOLD", "NEUTRAL", "ELEVATED", "UNAVAILABLE"] = "UNAVAILABLE"
    macd_histogram: Decimal | None = None
    bollinger_position: Literal["BELOW_LOWER", "INSIDE_BANDS", "ABOVE_UPPER", "UNAVAILABLE"] = (
        "UNAVAILABLE"
    )
    atr_14: Decimal | None = None
    atr_pct_of_price: Decimal | None = None
    volatility_30d_annualized_pct: Decimal | None = None
    summary_notes: list[str] = []


class FilingReferenceResponse(BaseModel):
    period_label: str
    form_type: str | None = None
    filing_date: date | None = None
    period_end_date: date
    source_accession_id: str | None = None
    is_restated: bool = False
    is_sample: bool = True


class StockResearchResponse(BaseModel):
    """Data-traceable non-advisory research synthesis for /stocks/:symbol (M2.4)."""

    instrument_id: uuid.UUID
    symbol: str
    exchange: str
    market: Literal["IN", "US"]
    currency: Literal["INR", "USD"]
    name: str
    asset_class: Literal["EQUITY", "INDEX", "ETF"]
    business_overview: str | None = None
    strengths: list[CitedInsightResponse] = []
    risk_watchpoints: list[CitedInsightResponse] = []
    valuation_context: ValuationContextResponse
    technical_context: TechnicalContextResponse
    filing_references: list[FilingReferenceResponse] = []
    news_feed_status: Literal["PLANNED_PHASE_4", "ACTIVE"] = "PLANNED_PHASE_4"
    ai_context_ready: bool = True
    citations_count: int = 0
    provenance: DataProvenanceResponse
    fundamentals_provenance: FundamentalsProvenanceResponse | None = None
    disclaimer: str = (
        "Educational, data-traceable analytical synthesis derived strictly from verified "
        "platform metrics. Not personalized investment advice or a buy/sell recommendation."
    )


class StockCompareItemResponse(BaseModel):
    instrument_id: uuid.UUID
    symbol: str
    exchange: str
    market: Literal["IN", "US"]
    currency: Literal["INR", "USD"]
    name: str
    sector: str | None = None
    latest_close: Decimal | None = None
    change_percent: Decimal | None = None
    market_cap: Decimal | None = None
    pe_ratio: Decimal | None = None
    pb_ratio: Decimal | None = None
    roe_pct: Decimal | None = None
    roce_pct: Decimal | None = None
    revenue_growth_yoy_pct: Decimal | None = None
    operating_margin_pct: Decimal | None = None
    net_margin_pct: Decimal | None = None
    debt_to_equity: Decimal | None = None
    free_cash_flow_ttm: Decimal | None = None
    dividend_yield_pct: Decimal | None = None
    is_sample: bool = True


class StockCompareResponse(BaseModel):
    market: Literal["IN", "US"]
    currency: Literal["INR", "USD"]
    items: list[StockCompareItemResponse] = []
    disclaimer: str = (
        "Same-market comparison strictly preserving currency isolation. "
        "Missing or inapplicable ratios display as N/A."
    )


class ScreenerItemResponse(BaseModel):
    instrument_id: uuid.UUID
    symbol: str
    exchange: str
    market: Literal["IN", "US"]
    currency: Literal["INR", "USD"]
    name: str
    sector: str | None = None
    latest_close: Decimal | None = None
    change_percent: Decimal | None = None
    latest_volume: int | None = None
    market_cap: Decimal | None = None
    pe_ratio: Decimal | None = None
    pb_ratio: Decimal | None = None
    roe_pct: Decimal | None = None
    revenue_growth_yoy_pct: Decimal | None = None
    dividend_yield_pct: Decimal | None = None
    is_sample: bool = True


class SectorBreadthItemResponse(BaseModel):
    sector: str
    count: int
    advancers: int
    decliners: int
    avg_change_percent: Decimal | None = None


class MarketScreenerResponse(BaseModel):
    market: Literal["IN", "US"]
    currency: Literal["INR", "USD"]
    total_matched: int
    items: list[ScreenerItemResponse] = []
    available_sectors: list[str] = []
    available_exchanges: list[str] = []
    sector_breadth: list[SectorBreadthItemResponse] = []
    provenance: DataProvenanceResponse


class StockWatchlistMembershipItem(BaseModel):
    watchlist_id: uuid.UUID
    watchlist_name: str
    is_default: bool
    contains_instrument: bool


class StockPaperAccountSnippet(BaseModel):
    account_id: uuid.UUID
    account_name: str
    market: Literal["IN", "US"]
    currency: Literal["INR", "USD"]
    available_cash: Decimal
    cash_balance: Decimal
    is_simulated: bool = True


class StockPaperPositionSnippet(BaseModel):
    quantity: Decimal
    reserved_quantity: Decimal
    average_cost: Decimal
    realized_pnl: Decimal
    reference_price: Decimal | None = None
    market_value: Decimal | None = None
    unrealized_pnl: Decimal | None = None


class StockPaperOrderSnippet(BaseModel):
    id: uuid.UUID
    side: str
    order_type: str
    quantity: Decimal
    limit_price: Decimal | None = None
    executed_price: Decimal | None = None
    status: str
    created_at: datetime


class StockPaperTradeSnippet(BaseModel):
    id: uuid.UUID
    side: str
    quantity: Decimal
    executed_price: Decimal
    simulated_fee: Decimal
    net_amount: Decimal
    simulated_realized_pnl: Decimal | None = None
    executed_at: datetime


class StockJournalEntrySnippet(BaseModel):
    id: uuid.UUID
    source_type: str
    status: str
    strategy_name: str | None = None
    entry_date: datetime
    entry_price: Decimal
    exit_price: Decimal | None = None
    quantity: Decimal
    actual_pnl: Decimal | None = None
    notes_preview: str | None = None


class StockBacktestRunSnippet(BaseModel):
    id: uuid.UUID
    strategy_key: str
    strategy_name: str
    timeframe: str
    total_return_percent: Decimal | None = None
    total_trades: int
    status: str
    created_at: datetime


class StockMyActivityResponse(BaseModel):
    """Strictly tenant-isolated personal activity summary for a specific instrument."""

    instrument_id: uuid.UUID
    symbol: str
    exchange: str
    market: Literal["IN", "US"]
    currency: Literal["INR", "USD"]
    is_watchlisted: bool
    watchlists: list[StockWatchlistMembershipItem]
    paper_account: StockPaperAccountSnippet | None = None
    paper_position: StockPaperPositionSnippet | None = None
    recent_orders: list[StockPaperOrderSnippet] = []
    recent_trades: list[StockPaperTradeSnippet] = []
    journal_entries: list[StockJournalEntrySnippet] = []
    backtest_runs: list[StockBacktestRunSnippet] = []
    disclaimer: str = (
        "Paper positions, orders, executions, and backtests are simulated virtual-money records "
        "scoped strictly to your authenticated TRADEWISE account."
    )
