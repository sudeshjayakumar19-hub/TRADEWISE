"""create portfolio analytics, allocation targets, tracked holdings and SIP investment plan tables (Phase 3)

Revision ID: b2c3d4e5f6a7
Revises: a1b2c3d4e5f6
Create Date: 2026-12-31 14:45:00.000000
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "b2c3d4e5f6a7"
down_revision: str | Sequence[str] | None = "a1b2c3d4e5f6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "portfolio_tracked_holdings",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("instrument_id", sa.Uuid(), nullable=True),
        sa.Column("symbol", sa.String(length=32), nullable=False),
        sa.Column("exchange", sa.String(length=16), nullable=False),
        sa.Column("market", sa.String(length=8), nullable=False),
        sa.Column("currency", sa.String(length=8), nullable=False),
        sa.Column("sector", sa.String(length=80), nullable=True),
        sa.Column("quantity", sa.Numeric(precision=18, scale=4), nullable=False),
        sa.Column("avg_cost_price", sa.Numeric(precision=18, scale=4), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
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
            "market IN ('IN', 'US')",
            name=op.f("ck_portfolio_tracked_holdings_tracked_holding_market_valid"),
        ),
        sa.CheckConstraint(
            "currency IN ('INR', 'USD')",
            name=op.f("ck_portfolio_tracked_holdings_tracked_holding_currency_valid"),
        ),
        sa.CheckConstraint(
            "(market = 'IN' AND currency = 'INR') OR (market = 'US' AND currency = 'USD')",
            name=op.f("ck_portfolio_tracked_holdings_tracked_holding_market_currency_match"),
        ),
        sa.CheckConstraint(
            "quantity > 0",
            name=op.f("ck_portfolio_tracked_holdings_tracked_holding_qty_positive"),
        ),
        sa.CheckConstraint(
            "avg_cost_price > 0",
            name=op.f("ck_portfolio_tracked_holdings_tracked_holding_cost_positive"),
        ),
        sa.ForeignKeyConstraint(["instrument_id"], ["instruments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_portfolio_tracked_holdings")),
    )
    op.create_index(
        op.f("ix_portfolio_tracked_holdings_user_id"),
        "portfolio_tracked_holdings",
        ["user_id"],
        unique=False,
    )
    op.create_index(
        "ix_portfolio_tracked_user_market",
        "portfolio_tracked_holdings",
        ["user_id", "market"],
        unique=False,
    )

    op.create_table(
        "portfolio_allocation_targets",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("market", sa.String(length=8), nullable=False),
        sa.Column("currency", sa.String(length=8), nullable=False),
        sa.Column("target_type", sa.String(length=16), nullable=False),
        sa.Column("target_key", sa.String(length=80), nullable=False),
        sa.Column("target_weight_pct", sa.Numeric(precision=6, scale=2), nullable=False),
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
            "market IN ('IN', 'US')",
            name=op.f("ck_portfolio_allocation_targets_alloc_target_market_valid"),
        ),
        sa.CheckConstraint(
            "currency IN ('INR', 'USD')",
            name=op.f("ck_portfolio_allocation_targets_alloc_target_currency_valid"),
        ),
        sa.CheckConstraint(
            "(market = 'IN' AND currency = 'INR') OR (market = 'US' AND currency = 'USD')",
            name=op.f("ck_portfolio_allocation_targets_alloc_target_market_currency_match"),
        ),
        sa.CheckConstraint(
            "target_type IN ('SECTOR', 'CASH', 'HOLDING')",
            name=op.f("ck_portfolio_allocation_targets_alloc_target_type_valid"),
        ),
        sa.CheckConstraint(
            "target_weight_pct >= 0 AND target_weight_pct <= 100",
            name=op.f("ck_portfolio_allocation_targets_alloc_target_weight_range"),
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_portfolio_allocation_targets")),
        sa.UniqueConstraint(
            "user_id",
            "market",
            "target_type",
            "target_key",
            name="uq_portfolio_alloc_targets_user_market_key",
        ),
    )
    op.create_index(
        op.f("ix_portfolio_allocation_targets_user_id"),
        "portfolio_allocation_targets",
        ["user_id"],
        unique=False,
    )
    op.create_index(
        "ix_portfolio_alloc_targets_user_market",
        "portfolio_allocation_targets",
        ["user_id", "market"],
        unique=False,
    )

    op.create_table(
        "investment_plans",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("market", sa.String(length=8), nullable=False),
        sa.Column("currency", sa.String(length=8), nullable=False),
        sa.Column("initial_lump_sum", sa.Numeric(precision=18, scale=4), nullable=False),
        sa.Column("monthly_sip_amount", sa.Numeric(precision=18, scale=4), nullable=False),
        sa.Column("annual_step_up_pct", sa.Numeric(precision=6, scale=2), nullable=False),
        sa.Column("horizon_years", sa.Integer(), nullable=False),
        sa.Column(
            "expected_return_conservative_pct",
            sa.Numeric(precision=6, scale=2),
            nullable=False,
        ),
        sa.Column(
            "expected_return_moderate_pct",
            sa.Numeric(precision=6, scale=2),
            nullable=False,
        ),
        sa.Column(
            "expected_return_optimistic_pct",
            sa.Numeric(precision=6, scale=2),
            nullable=False,
        ),
        sa.Column("inflation_rate_pct", sa.Numeric(precision=6, scale=2), nullable=False),
        sa.Column("target_goal_amount", sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column("actual_invested_so_far", sa.Numeric(precision=18, scale=4), nullable=False),
        sa.Column("actual_current_value", sa.Numeric(precision=18, scale=4), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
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
            "market IN ('IN', 'US')",
            name=op.f("ck_investment_plans_inv_plan_market_valid"),
        ),
        sa.CheckConstraint(
            "currency IN ('INR', 'USD')",
            name=op.f("ck_investment_plans_inv_plan_currency_valid"),
        ),
        sa.CheckConstraint(
            "(market = 'IN' AND currency = 'INR') OR (market = 'US' AND currency = 'USD')",
            name=op.f("ck_investment_plans_inv_plan_market_currency_match"),
        ),
        sa.CheckConstraint(
            "initial_lump_sum >= 0",
            name=op.f("ck_investment_plans_inv_plan_lump_non_neg"),
        ),
        sa.CheckConstraint(
            "monthly_sip_amount >= 0",
            name=op.f("ck_investment_plans_inv_plan_sip_non_neg"),
        ),
        sa.CheckConstraint(
            "horizon_years >= 1 AND horizon_years <= 50",
            name=op.f("ck_investment_plans_inv_plan_horizon"),
        ),
        sa.CheckConstraint(
            "inflation_rate_pct >= 0 AND inflation_rate_pct <= 25",
            name=op.f("ck_investment_plans_inv_plan_inf"),
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_investment_plans")),
    )
    op.create_index(
        op.f("ix_investment_plans_user_id"),
        "investment_plans",
        ["user_id"],
        unique=False,
    )
    op.create_index(
        "ix_investment_plans_user_market",
        "investment_plans",
        ["user_id", "market"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_investment_plans_user_market", table_name="investment_plans")
    op.drop_index(op.f("ix_investment_plans_user_id"), table_name="investment_plans")
    op.drop_table("investment_plans")

    op.drop_index(
        "ix_portfolio_alloc_targets_user_market",
        table_name="portfolio_allocation_targets",
    )
    op.drop_index(
        op.f("ix_portfolio_allocation_targets_user_id"),
        table_name="portfolio_allocation_targets",
    )
    op.drop_table("portfolio_allocation_targets")

    op.drop_index("ix_portfolio_tracked_user_market", table_name="portfolio_tracked_holdings")
    op.drop_index(
        op.f("ix_portfolio_tracked_holdings_user_id"),
        table_name="portfolio_tracked_holdings",
    )
    op.drop_table("portfolio_tracked_holdings")
