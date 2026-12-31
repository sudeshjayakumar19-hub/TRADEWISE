from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from typing import Literal, Protocol

from app.core.markets import MarketCode
from app.models.market import Instrument

FundamentalsDataMode = Literal[
    "OFFICIAL_FILING",
    "LIVE",
    "DELAYED",
    "EOD",
    "SAMPLE",
    "UNAVAILABLE",
]
FundamentalsRedistributionScope = Literal[
    "SAMPLE_ONLY",
    "PERSONAL_ONLY",
    "PUBLIC_DOMAIN",
    "COMMERCIAL_DISPLAY",
]
AccountingStandard = Literal["IND_AS", "US_GAAP", "IFRS", "UNKNOWN"]
PeriodType = Literal["ANNUAL", "QUARTERLY", "TTM"]
ConsolidationType = Literal["CONSOLIDATED", "STANDALONE"]
StatementType = Literal["INCOME", "BALANCE_SHEET", "CASH_FLOW"]
UnitScale = Literal["UNITS", "THOUSANDS", "MILLIONS", "CRORES"]
LineUnitType = Literal["CURRENCY", "PER_SHARE", "SHARES", "RATIO", "PERCENT"]


class FundamentalsValidationError(ValueError):
    """Raised when incoming fundamental profile, period, or line data fails validation."""


@dataclass(frozen=True, slots=True)
class FundamentalsProvenance:
    """Mandatory transparency envelope attached to every company profile or fundamental response."""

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
    disclaimer: str = ""


@dataclass(frozen=True, slots=True)
class CompanyProfileData:
    """Normalized company profile record returned by a FundamentalsProvider."""

    description: str | None
    industry: str | None
    sub_industry: str | None
    headquarters: str | None
    website_url: str | None
    founded_year: int | None
    employees: int | None
    fiscal_year_end_month: int | None
    accounting_standard: AccountingStandard
    cik: str | None
    reporting_currency: Literal["INR", "USD"]
    shares_outstanding: int | None
    market_cap: Decimal | None
    provenance: FundamentalsProvenance


@dataclass(frozen=True, slots=True)
class StatementLineData:
    """Normalized statement line item in base currency units (value=None if unreported)."""

    statement_type: StatementType
    line_key: str
    label: str
    value: Decimal | None
    unit_type: LineUnitType = "CURRENCY"
    display_order: int = 0
    source_tag: str | None = None


@dataclass(frozen=True, slots=True)
class ReportingPeriodData:
    """Normalized annual or quarterly fiscal reporting period with statement lines."""

    period_type: PeriodType
    consolidation_type: ConsolidationType
    fiscal_year: int
    fiscal_quarter: int
    period_label: str
    period_start_date: date | None
    period_end_date: date
    filing_date: date | None
    form_type: str | None
    reporting_currency: Literal["INR", "USD"]
    native_unit_scale: UnitScale
    accounting_standard: AccountingStandard
    source_accession_id: str | None
    as_of: datetime
    lines: tuple[StatementLineData, ...] = ()


@dataclass(frozen=True, slots=True)
class FundamentalSnapshotData:
    """Normalized fundamental metric snapshot with reported-vs-derived traceability."""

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
    reported_fields: tuple[str, ...] = ()
    metric_notes: dict[str, str] = field(default_factory=dict)
    is_stale: bool = False
    stale_reason: str | None = None
    fetched_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class FundamentalsBundle:
    """Complete normalized payload returned by a FundamentalsProvider for an instrument."""

    profile: CompanyProfileData | None
    periods: tuple[ReportingPeriodData, ...]
    snapshots: tuple[FundamentalSnapshotData, ...]
    provenance: FundamentalsProvenance


@dataclass(frozen=True, slots=True)
class FundamentalsProviderHealth:
    """Secret-free operational & licensing status for a fundamentals provider."""

    provider_key: str
    provider_name: str
    market: MarketCode
    status: Literal["HEALTHY", "DEGRADED", "TOKEN_EXPIRED", "UNCONFIGURED", "SAMPLE_ONLY"]
    data_mode: FundamentalsDataMode
    redistribution_scope: FundamentalsRedistributionScope
    last_success_at: datetime | None = None
    last_error_message: str | None = None


class FundamentalsProvider(Protocol):
    """Independent provider contract for company profiles, filings, and fundamental metrics."""

    provider_key: str
    provider_name: str
    supported_markets: frozenset[MarketCode]
    redistribution_scope: FundamentalsRedistributionScope
    is_sample: bool

    async def fetch_fundamentals(
        self,
        *,
        instrument: Instrument,
        reference_price: Decimal | None = None,
        reference_price_as_of: datetime | None = None,
        reference_price_currency: str | None = None,
        reference_price_is_stale: bool = False,
    ) -> FundamentalsBundle: ...

    async def health_check(self, *, market: MarketCode) -> FundamentalsProviderHealth: ...
