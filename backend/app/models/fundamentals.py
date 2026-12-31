from __future__ import annotations

import uuid
from datetime import UTC, date, datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, UTCDateTime, UUIDMixin


class CompanyProfile(UUIDMixin, TimestampMixin, Base):
    """Normalized company profile and provenance metadata per (instrument, provider, is_sample)."""

    __tablename__ = "company_profiles"
    __table_args__ = (
        CheckConstraint(
            "data_mode IN ('OFFICIAL_FILING', 'LIVE', 'DELAYED', 'EOD', 'SAMPLE', 'UNAVAILABLE')",
            name="company_profile_data_mode_valid",
        ),
        CheckConstraint(
            "redistribution_scope IN "
            "('SAMPLE_ONLY', 'PERSONAL_ONLY', 'PUBLIC_DOMAIN', 'COMMERCIAL_DISPLAY')",
            name="company_profile_scope_valid",
        ),
        CheckConstraint(
            "accounting_standard IN ('IND_AS', 'US_GAAP', 'IFRS', 'UNKNOWN')",
            name="company_profile_acct_std_valid",
        ),
        CheckConstraint(
            "reporting_currency IN ('INR', 'USD')",
            name="company_profile_currency_valid",
        ),
        CheckConstraint(
            "fiscal_year_end_month IS NULL OR "
            "(fiscal_year_end_month >= 1 AND fiscal_year_end_month <= 12)",
            name="company_profile_fy_end_month_valid",
        ),
        CheckConstraint(
            "shares_outstanding IS NULL OR shares_outstanding >= 0",
            name="company_profile_shares_non_negative",
        ),
        CheckConstraint(
            "market_cap IS NULL OR market_cap > 0",
            name="company_profile_market_cap_positive",
        ),
        UniqueConstraint(
            "instrument_id",
            "provider_key",
            "is_sample",
            name="uq_company_profiles_inst_provider_sample",
        ),
        Index("ix_company_profiles_provider_sample", "provider_key", "is_sample"),
    )

    instrument_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("instruments.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    provider_key: Mapped[str] = mapped_column(String(48), nullable=False)
    data_source: Mapped[str] = mapped_column(String(96), nullable=False)
    data_mode: Mapped[str] = mapped_column(String(24), default="SAMPLE", nullable=False)
    is_sample: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    redistribution_scope: Mapped[str] = mapped_column(
        String(32),
        default="SAMPLE_ONLY",
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    industry: Mapped[str | None] = mapped_column(String(120), nullable=True)
    sub_industry: Mapped[str | None] = mapped_column(String(120), nullable=True)
    headquarters: Mapped[str | None] = mapped_column(String(140), nullable=True)
    website_url: Mapped[str | None] = mapped_column(String(255), nullable=True)
    founded_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    employees: Mapped[int | None] = mapped_column(Integer, nullable=True)

    fiscal_year_end_month: Mapped[int | None] = mapped_column(Integer, nullable=True)
    accounting_standard: Mapped[str] = mapped_column(String(16), default="UNKNOWN", nullable=False)
    cik: Mapped[str | None] = mapped_column(String(16), index=True, nullable=True)
    reporting_currency: Mapped[str] = mapped_column(String(8), nullable=False)

    # Stored in exact base currency units (e.g., INR or USD)
    shares_outstanding: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    market_cap: Mapped[Decimal | None] = mapped_column(
        Numeric(22, 4, asdecimal=True),
        nullable=True,
    )

    as_of: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    fetched_at: Mapped[datetime] = mapped_column(
        UTCDateTime(),
        server_default=func.now(),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )
    is_stale: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    stale_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    disclaimer: Mapped[str] = mapped_column(String(400), nullable=False)


class FinancialReportingPeriod(UUIDMixin, TimestampMixin, Base):
    """Normalized fiscal reporting period shared across Income, Balance Sheet, and Cash Flow."""

    __tablename__ = "financial_reporting_periods"
    __table_args__ = (
        CheckConstraint(
            "period_type IN ('ANNUAL', 'QUARTERLY', 'TTM')",
            name="fin_period_type_valid",
        ),
        CheckConstraint(
            "consolidation_type IN ('CONSOLIDATED', 'STANDALONE')",
            name="fin_period_consolidation_valid",
        ),
        CheckConstraint(
            "fiscal_year >= 1950 AND fiscal_year <= 2100",
            name="fin_period_fiscal_year_valid",
        ),
        CheckConstraint(
            "fiscal_quarter >= 0 AND fiscal_quarter <= 4",
            name="fin_period_fiscal_quarter_valid",
        ),
        CheckConstraint(
            "reporting_currency IN ('INR', 'USD')",
            name="fin_period_currency_valid",
        ),
        CheckConstraint(
            "native_unit_scale IN ('UNITS', 'THOUSANDS', 'MILLIONS', 'CRORES')",
            name="fin_period_unit_scale_valid",
        ),
        CheckConstraint(
            "accounting_standard IN ('IND_AS', 'US_GAAP', 'IFRS', 'UNKNOWN')",
            name="fin_period_acct_std_valid",
        ),
        UniqueConstraint(
            "instrument_id",
            "provider_key",
            "is_sample",
            "period_type",
            "consolidation_type",
            "fiscal_year",
            "fiscal_quarter",
            name="uq_fin_periods_inst_provider_period",
        ),
        Index(
            "ix_fin_periods_lookup",
            "instrument_id",
            "provider_key",
            "is_sample",
            "period_type",
            "period_end_date",
        ),
    )

    instrument_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("instruments.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    provider_key: Mapped[str] = mapped_column(String(48), nullable=False)
    data_source: Mapped[str] = mapped_column(String(96), nullable=False)
    is_sample: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    period_type: Mapped[str] = mapped_column(String(16), nullable=False)
    consolidation_type: Mapped[str] = mapped_column(
        String(16),
        default="CONSOLIDATED",
        nullable=False,
    )
    fiscal_year: Mapped[int] = mapped_column(Integer, nullable=False)
    fiscal_quarter: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    period_label: Mapped[str] = mapped_column(String(32), nullable=False)

    period_start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    period_end_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    filing_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    form_type: Mapped[str | None] = mapped_column(String(24), nullable=True)

    reporting_currency: Mapped[str] = mapped_column(String(8), nullable=False)
    native_unit_scale: Mapped[str] = mapped_column(String(16), default="UNITS", nullable=False)
    accounting_standard: Mapped[str] = mapped_column(String(16), default="UNKNOWN", nullable=False)
    source_accession_id: Mapped[str | None] = mapped_column(String(64), nullable=True)

    as_of: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    fetched_at: Mapped[datetime] = mapped_column(
        UTCDateTime(),
        server_default=func.now(),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )

    lines: Mapped[list[FinancialStatementLine]] = relationship(
        back_populates="period",
        cascade="all, delete-orphan",
        order_by="FinancialStatementLine.display_order",
    )


class FinancialStatementLine(UUIDMixin, Base):
    """Canonical statement line item normalized to base currency units (NULL if unreported)."""

    __tablename__ = "financial_statement_lines"
    __table_args__ = (
        CheckConstraint(
            "statement_type IN ('INCOME', 'BALANCE_SHEET', 'CASH_FLOW')",
            name="fin_line_statement_type_valid",
        ),
        CheckConstraint(
            "unit_type IN ('CURRENCY', 'PER_SHARE', 'SHARES', 'RATIO', 'PERCENT')",
            name="fin_line_unit_type_valid",
        ),
        UniqueConstraint(
            "period_id",
            "statement_type",
            "line_key",
            name="uq_fin_lines_period_stmt_key",
        ),
        Index("ix_fin_lines_period_stmt", "period_id", "statement_type"),
    )

    period_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("financial_reporting_periods.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    statement_type: Mapped[str] = mapped_column(String(20), nullable=False)
    line_key: Mapped[str] = mapped_column(String(64), nullable=False)
    label: Mapped[str] = mapped_column(String(120), nullable=False)
    value: Mapped[Decimal | None] = mapped_column(Numeric(22, 4, asdecimal=True), nullable=True)
    unit_type: Mapped[str] = mapped_column(String(16), default="CURRENCY", nullable=False)
    display_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    source_tag: Mapped[str | None] = mapped_column(String(128), nullable=True)

    period: Mapped[FinancialReportingPeriod] = relationship(back_populates="lines")


class FundamentalMetricSnapshot(UUIDMixin, TimestampMixin, Base):
    """Historical & latest Decimal fundamental metrics with reported-vs-derived traceability."""

    __tablename__ = "fundamental_metric_snapshots"
    __table_args__ = (
        CheckConstraint(
            "currency IN ('INR', 'USD')",
            name="fundamental_snapshot_currency_valid",
        ),
        CheckConstraint(
            "period_basis IN ('TTM', 'FY')",
            name="fundamental_snapshot_basis_valid",
        ),
        CheckConstraint(
            "market_cap IS NULL OR market_cap > 0",
            name="fundamental_snapshot_mcap_positive",
        ),
        UniqueConstraint(
            "instrument_id",
            "provider_key",
            "is_sample",
            "as_of_date",
            "period_basis",
            name="uq_fundamental_snapshots_inst_provider_date_basis",
        ),
        Index(
            "ix_fundamental_snapshots_lookup",
            "instrument_id",
            "provider_key",
            "is_sample",
            "as_of_date",
        ),
    )

    instrument_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("instruments.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    provider_key: Mapped[str] = mapped_column(String(48), nullable=False)
    data_source: Mapped[str] = mapped_column(String(96), nullable=False)
    is_sample: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    currency: Mapped[str] = mapped_column(String(8), nullable=False)
    as_of_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    period_basis: Mapped[str] = mapped_column(String(8), default="FY", nullable=False)

    # Monetary metrics normalized in exact base currency units (INR or USD)
    market_cap: Mapped[Decimal | None] = mapped_column(
        Numeric(22, 4, asdecimal=True),
        nullable=True,
    )
    revenue_ttm: Mapped[Decimal | None] = mapped_column(
        Numeric(22, 4, asdecimal=True),
        nullable=True,
    )
    revenue_growth_yoy_pct: Mapped[Decimal | None] = mapped_column(
        Numeric(12, 4, asdecimal=True),
        nullable=True,
    )
    gross_profit_ttm: Mapped[Decimal | None] = mapped_column(
        Numeric(22, 4, asdecimal=True),
        nullable=True,
    )
    operating_income_ttm: Mapped[Decimal | None] = mapped_column(
        Numeric(22, 4, asdecimal=True),
        nullable=True,
    )
    net_income_ttm: Mapped[Decimal | None] = mapped_column(
        Numeric(22, 4, asdecimal=True),
        nullable=True,
    )
    gross_margin_pct: Mapped[Decimal | None] = mapped_column(
        Numeric(12, 4, asdecimal=True),
        nullable=True,
    )
    operating_margin_pct: Mapped[Decimal | None] = mapped_column(
        Numeric(12, 4, asdecimal=True),
        nullable=True,
    )
    net_margin_pct: Mapped[Decimal | None] = mapped_column(
        Numeric(12, 4, asdecimal=True),
        nullable=True,
    )
    eps_basic_ttm: Mapped[Decimal | None] = mapped_column(
        Numeric(18, 4, asdecimal=True),
        nullable=True,
    )
    eps_diluted_ttm: Mapped[Decimal | None] = mapped_column(
        Numeric(18, 4, asdecimal=True),
        nullable=True,
    )
    pe_ratio: Mapped[Decimal | None] = mapped_column(
        Numeric(14, 4, asdecimal=True),
        nullable=True,
    )
    pb_ratio: Mapped[Decimal | None] = mapped_column(
        Numeric(14, 4, asdecimal=True),
        nullable=True,
    )
    roe_pct: Mapped[Decimal | None] = mapped_column(
        Numeric(12, 4, asdecimal=True),
        nullable=True,
    )
    roce_pct: Mapped[Decimal | None] = mapped_column(
        Numeric(12, 4, asdecimal=True),
        nullable=True,
    )
    debt_to_equity: Mapped[Decimal | None] = mapped_column(
        Numeric(14, 4, asdecimal=True),
        nullable=True,
    )
    operating_cash_flow_ttm: Mapped[Decimal | None] = mapped_column(
        Numeric(22, 4, asdecimal=True),
        nullable=True,
    )
    free_cash_flow_ttm: Mapped[Decimal | None] = mapped_column(
        Numeric(22, 4, asdecimal=True),
        nullable=True,
    )
    dividend_yield_pct: Mapped[Decimal | None] = mapped_column(
        Numeric(12, 4, asdecimal=True),
        nullable=True,
    )

    # Traceability & honesty metadata
    price_used: Mapped[Decimal | None] = mapped_column(
        Numeric(18, 4, asdecimal=True),
        nullable=True,
    )
    price_as_of: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    is_derived: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    reported_fields_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    metric_notes_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_stale: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    stale_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    fetched_at: Mapped[datetime] = mapped_column(
        UTCDateTime(),
        server_default=func.now(),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )
