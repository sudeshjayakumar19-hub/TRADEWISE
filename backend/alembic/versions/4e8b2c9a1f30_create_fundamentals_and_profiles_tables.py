"""create normalized fundamentals and company profiles tables (M2.2)

Revision ID: 4e8b2c9a1f30
Revises: 9c3b1a7e4d20
Create Date: 2026-12-29 15:05:00.000000
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "4e8b2c9a1f30"
down_revision: str | Sequence[str] | None = "9c3b1a7e4d20"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # 1. company_profiles
    op.create_table(
        "company_profiles",
        sa.Column("instrument_id", sa.Uuid(), nullable=False),
        sa.Column("provider_key", sa.String(length=48), nullable=False),
        sa.Column("data_source", sa.String(length=96), nullable=False),
        sa.Column("data_mode", sa.String(length=24), nullable=False),
        sa.Column("is_sample", sa.Boolean(), nullable=False),
        sa.Column("redistribution_scope", sa.String(length=32), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("industry", sa.String(length=120), nullable=True),
        sa.Column("sub_industry", sa.String(length=120), nullable=True),
        sa.Column("headquarters", sa.String(length=140), nullable=True),
        sa.Column("website_url", sa.String(length=255), nullable=True),
        sa.Column("founded_year", sa.Integer(), nullable=True),
        sa.Column("employees", sa.Integer(), nullable=True),
        sa.Column("fiscal_year_end_month", sa.Integer(), nullable=True),
        sa.Column("accounting_standard", sa.String(length=16), nullable=False),
        sa.Column("cik", sa.String(length=16), nullable=True),
        sa.Column("reporting_currency", sa.String(length=8), nullable=False),
        sa.Column("shares_outstanding", sa.BigInteger(), nullable=True),
        sa.Column("market_cap", sa.Numeric(precision=22, scale=4), nullable=True),
        sa.Column("as_of", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "fetched_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("is_stale", sa.Boolean(), nullable=False),
        sa.Column("stale_reason", sa.String(length=255), nullable=True),
        sa.Column("disclaimer", sa.String(length=400), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "data_mode IN ('OFFICIAL_FILING', 'LIVE', 'DELAYED', 'EOD', 'SAMPLE', 'UNAVAILABLE')",
            name=op.f("ck_company_profiles_company_profile_data_mode_valid"),
        ),
        sa.CheckConstraint(
            "redistribution_scope IN "
            "('SAMPLE_ONLY', 'PERSONAL_ONLY', 'PUBLIC_DOMAIN', 'COMMERCIAL_DISPLAY')",
            name=op.f("ck_company_profiles_company_profile_scope_valid"),
        ),
        sa.CheckConstraint(
            "accounting_standard IN ('IND_AS', 'US_GAAP', 'IFRS', 'UNKNOWN')",
            name=op.f("ck_company_profiles_company_profile_acct_std_valid"),
        ),
        sa.CheckConstraint(
            "reporting_currency IN ('INR', 'USD')",
            name=op.f("ck_company_profiles_company_profile_currency_valid"),
        ),
        sa.CheckConstraint(
            "fiscal_year_end_month IS NULL OR "
            "(fiscal_year_end_month >= 1 AND fiscal_year_end_month <= 12)",
            name=op.f("ck_company_profiles_company_profile_fy_end_month_valid"),
        ),
        sa.CheckConstraint(
            "shares_outstanding IS NULL OR shares_outstanding >= 0",
            name=op.f("ck_company_profiles_company_profile_shares_non_negative"),
        ),
        sa.CheckConstraint(
            "market_cap IS NULL OR market_cap > 0",
            name=op.f("ck_company_profiles_company_profile_market_cap_positive"),
        ),
        sa.ForeignKeyConstraint(["instrument_id"], ["instruments.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_company_profiles")),
        sa.UniqueConstraint(
            "instrument_id",
            "provider_key",
            "is_sample",
            name="uq_company_profiles_inst_provider_sample",
        ),
    )
    op.create_index(
        op.f("ix_company_profiles_instrument_id"),
        "company_profiles",
        ["instrument_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_company_profiles_cik"),
        "company_profiles",
        ["cik"],
        unique=False,
    )
    op.create_index(
        "ix_company_profiles_provider_sample",
        "company_profiles",
        ["provider_key", "is_sample"],
        unique=False,
    )

    # 2. financial_reporting_periods
    op.create_table(
        "financial_reporting_periods",
        sa.Column("instrument_id", sa.Uuid(), nullable=False),
        sa.Column("provider_key", sa.String(length=48), nullable=False),
        sa.Column("data_source", sa.String(length=96), nullable=False),
        sa.Column("is_sample", sa.Boolean(), nullable=False),
        sa.Column("period_type", sa.String(length=16), nullable=False),
        sa.Column("consolidation_type", sa.String(length=16), nullable=False),
        sa.Column("fiscal_year", sa.Integer(), nullable=False),
        sa.Column("fiscal_quarter", sa.Integer(), nullable=False),
        sa.Column("period_label", sa.String(length=32), nullable=False),
        sa.Column("period_start_date", sa.Date(), nullable=True),
        sa.Column("period_end_date", sa.Date(), nullable=False),
        sa.Column("filing_date", sa.Date(), nullable=True),
        sa.Column("form_type", sa.String(length=24), nullable=True),
        sa.Column("reporting_currency", sa.String(length=8), nullable=False),
        sa.Column("native_unit_scale", sa.String(length=16), nullable=False),
        sa.Column("accounting_standard", sa.String(length=16), nullable=False),
        sa.Column("source_accession_id", sa.String(length=64), nullable=True),
        sa.Column("as_of", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "fetched_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "period_type IN ('ANNUAL', 'QUARTERLY', 'TTM')",
            name=op.f("ck_financial_reporting_periods_fin_period_type_valid"),
        ),
        sa.CheckConstraint(
            "consolidation_type IN ('CONSOLIDATED', 'STANDALONE')",
            name=op.f("ck_financial_reporting_periods_fin_period_consolidation_valid"),
        ),
        sa.CheckConstraint(
            "fiscal_year >= 1950 AND fiscal_year <= 2100",
            name=op.f("ck_financial_reporting_periods_fin_period_fiscal_year_valid"),
        ),
        sa.CheckConstraint(
            "fiscal_quarter >= 0 AND fiscal_quarter <= 4",
            name=op.f("ck_financial_reporting_periods_fin_period_fiscal_quarter_valid"),
        ),
        sa.CheckConstraint(
            "reporting_currency IN ('INR', 'USD')",
            name=op.f("ck_financial_reporting_periods_fin_period_currency_valid"),
        ),
        sa.CheckConstraint(
            "native_unit_scale IN ('UNITS', 'THOUSANDS', 'MILLIONS', 'CRORES')",
            name=op.f("ck_financial_reporting_periods_fin_period_unit_scale_valid"),
        ),
        sa.CheckConstraint(
            "accounting_standard IN ('IND_AS', 'US_GAAP', 'IFRS', 'UNKNOWN')",
            name=op.f("ck_financial_reporting_periods_fin_period_acct_std_valid"),
        ),
        sa.ForeignKeyConstraint(["instrument_id"], ["instruments.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_financial_reporting_periods")),
        sa.UniqueConstraint(
            "instrument_id",
            "provider_key",
            "is_sample",
            "period_type",
            "consolidation_type",
            "fiscal_year",
            "fiscal_quarter",
            name="uq_fin_periods_inst_provider_period",
        ),
    )
    op.create_index(
        op.f("ix_financial_reporting_periods_instrument_id"),
        "financial_reporting_periods",
        ["instrument_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_financial_reporting_periods_period_end_date"),
        "financial_reporting_periods",
        ["period_end_date"],
        unique=False,
    )
    op.create_index(
        "ix_fin_periods_lookup",
        "financial_reporting_periods",
        ["instrument_id", "provider_key", "is_sample", "period_type", "period_end_date"],
        unique=False,
    )

    # 3. financial_statement_lines
    op.create_table(
        "financial_statement_lines",
        sa.Column("period_id", sa.Uuid(), nullable=False),
        sa.Column("statement_type", sa.String(length=20), nullable=False),
        sa.Column("line_key", sa.String(length=64), nullable=False),
        sa.Column("label", sa.String(length=120), nullable=False),
        sa.Column("value", sa.Numeric(precision=22, scale=4), nullable=True),
        sa.Column("unit_type", sa.String(length=16), nullable=False),
        sa.Column("display_order", sa.Integer(), nullable=False),
        sa.Column("source_tag", sa.String(length=128), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "statement_type IN ('INCOME', 'BALANCE_SHEET', 'CASH_FLOW')",
            name=op.f("ck_financial_statement_lines_fin_line_statement_type_valid"),
        ),
        sa.CheckConstraint(
            "unit_type IN ('CURRENCY', 'PER_SHARE', 'SHARES', 'RATIO', 'PERCENT')",
            name=op.f("ck_financial_statement_lines_fin_line_unit_type_valid"),
        ),
        sa.ForeignKeyConstraint(
            ["period_id"],
            ["financial_reporting_periods.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_financial_statement_lines")),
        sa.UniqueConstraint(
            "period_id",
            "statement_type",
            "line_key",
            name="uq_fin_lines_period_stmt_key",
        ),
    )
    op.create_index(
        op.f("ix_financial_statement_lines_period_id"),
        "financial_statement_lines",
        ["period_id"],
        unique=False,
    )
    op.create_index(
        "ix_fin_lines_period_stmt",
        "financial_statement_lines",
        ["period_id", "statement_type"],
        unique=False,
    )

    # 4. fundamental_metric_snapshots
    op.create_table(
        "fundamental_metric_snapshots",
        sa.Column("instrument_id", sa.Uuid(), nullable=False),
        sa.Column("provider_key", sa.String(length=48), nullable=False),
        sa.Column("data_source", sa.String(length=96), nullable=False),
        sa.Column("is_sample", sa.Boolean(), nullable=False),
        sa.Column("currency", sa.String(length=8), nullable=False),
        sa.Column("as_of_date", sa.Date(), nullable=False),
        sa.Column("period_basis", sa.String(length=8), nullable=False),
        sa.Column("market_cap", sa.Numeric(precision=22, scale=4), nullable=True),
        sa.Column("revenue_ttm", sa.Numeric(precision=22, scale=4), nullable=True),
        sa.Column("revenue_growth_yoy_pct", sa.Numeric(precision=12, scale=4), nullable=True),
        sa.Column("gross_profit_ttm", sa.Numeric(precision=22, scale=4), nullable=True),
        sa.Column("operating_income_ttm", sa.Numeric(precision=22, scale=4), nullable=True),
        sa.Column("net_income_ttm", sa.Numeric(precision=22, scale=4), nullable=True),
        sa.Column("gross_margin_pct", sa.Numeric(precision=12, scale=4), nullable=True),
        sa.Column("operating_margin_pct", sa.Numeric(precision=12, scale=4), nullable=True),
        sa.Column("net_margin_pct", sa.Numeric(precision=12, scale=4), nullable=True),
        sa.Column("eps_basic_ttm", sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column("eps_diluted_ttm", sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column("pe_ratio", sa.Numeric(precision=14, scale=4), nullable=True),
        sa.Column("pb_ratio", sa.Numeric(precision=14, scale=4), nullable=True),
        sa.Column("roe_pct", sa.Numeric(precision=12, scale=4), nullable=True),
        sa.Column("roce_pct", sa.Numeric(precision=12, scale=4), nullable=True),
        sa.Column("debt_to_equity", sa.Numeric(precision=14, scale=4), nullable=True),
        sa.Column("operating_cash_flow_ttm", sa.Numeric(precision=22, scale=4), nullable=True),
        sa.Column("free_cash_flow_ttm", sa.Numeric(precision=22, scale=4), nullable=True),
        sa.Column("dividend_yield_pct", sa.Numeric(precision=12, scale=4), nullable=True),
        sa.Column("price_used", sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column("price_as_of", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_derived", sa.Boolean(), nullable=False),
        sa.Column("reported_fields_json", sa.Text(), nullable=True),
        sa.Column("metric_notes_json", sa.Text(), nullable=True),
        sa.Column("is_stale", sa.Boolean(), nullable=False),
        sa.Column("stale_reason", sa.String(length=255), nullable=True),
        sa.Column(
            "fetched_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "currency IN ('INR', 'USD')",
            name=op.f("ck_fundamental_metric_snapshots_fundamental_snapshot_currency_valid"),
        ),
        sa.CheckConstraint(
            "period_basis IN ('TTM', 'FY')",
            name=op.f("ck_fundamental_metric_snapshots_fundamental_snapshot_basis_valid"),
        ),
        sa.CheckConstraint(
            "market_cap IS NULL OR market_cap > 0",
            name=op.f("ck_fundamental_metric_snapshots_fundamental_snapshot_mcap_positive"),
        ),
        sa.ForeignKeyConstraint(["instrument_id"], ["instruments.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_fundamental_metric_snapshots")),
        sa.UniqueConstraint(
            "instrument_id",
            "provider_key",
            "is_sample",
            "as_of_date",
            "period_basis",
            name="uq_fundamental_snapshots_inst_provider_date_basis",
        ),
    )
    op.create_index(
        op.f("ix_fundamental_metric_snapshots_instrument_id"),
        "fundamental_metric_snapshots",
        ["instrument_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_fundamental_metric_snapshots_as_of_date"),
        "fundamental_metric_snapshots",
        ["as_of_date"],
        unique=False,
    )
    op.create_index(
        "ix_fundamental_snapshots_lookup",
        "fundamental_metric_snapshots",
        ["instrument_id", "provider_key", "is_sample", "as_of_date"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_fundamental_snapshots_lookup", table_name="fundamental_metric_snapshots")
    op.drop_index(
        op.f("ix_fundamental_metric_snapshots_as_of_date"),
        table_name="fundamental_metric_snapshots",
    )
    op.drop_index(
        op.f("ix_fundamental_metric_snapshots_instrument_id"),
        table_name="fundamental_metric_snapshots",
    )
    op.drop_table("fundamental_metric_snapshots")

    op.drop_index("ix_fin_lines_period_stmt", table_name="financial_statement_lines")
    op.drop_index(
        op.f("ix_financial_statement_lines_period_id"),
        table_name="financial_statement_lines",
    )
    op.drop_table("financial_statement_lines")

    op.drop_index("ix_fin_periods_lookup", table_name="financial_reporting_periods")
    op.drop_index(
        op.f("ix_financial_reporting_periods_period_end_date"),
        table_name="financial_reporting_periods",
    )
    op.drop_index(
        op.f("ix_financial_reporting_periods_instrument_id"),
        table_name="financial_reporting_periods",
    )
    op.drop_table("financial_reporting_periods")

    op.drop_index("ix_company_profiles_provider_sample", table_name="company_profiles")
    op.drop_index(op.f("ix_company_profiles_cik"), table_name="company_profiles")
    op.drop_index(op.f("ix_company_profiles_instrument_id"), table_name="company_profiles")
    op.drop_table("company_profiles")
