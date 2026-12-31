from __future__ import annotations

import uuid
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.base import TimestampMixin, UUIDMixin


class PortfolioTrackedHolding(UUIDMixin, TimestampMixin, Base):
    """User-entered manual tracked holding kept strictly separate from simulated paper accounts."""

    __tablename__ = "portfolio_tracked_holdings"
    __table_args__ = (
        CheckConstraint("market IN ('IN', 'US')", name="tracked_holding_market_valid"),
        CheckConstraint("currency IN ('INR', 'USD')", name="tracked_holding_currency_valid"),
        CheckConstraint(
            "(market = 'IN' AND currency = 'INR') OR (market = 'US' AND currency = 'USD')",
            name="tracked_holding_market_currency_match",
        ),
        CheckConstraint("quantity > 0", name="tracked_holding_qty_positive"),
        CheckConstraint("avg_cost_price > 0", name="tracked_holding_cost_positive"),
        Index("ix_portfolio_tracked_user_market", "user_id", "market"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    instrument_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("instruments.id", ondelete="SET NULL"),
        nullable=True,
    )
    symbol: Mapped[str] = mapped_column(String(32), nullable=False)
    exchange: Mapped[str] = mapped_column(String(16), nullable=False)
    market: Mapped[str] = mapped_column(String(8), nullable=False)
    currency: Mapped[str] = mapped_column(String(8), nullable=False)
    sector: Mapped[str | None] = mapped_column(String(80), nullable=True)
    quantity: Mapped[Decimal] = mapped_column(Numeric(18, 4, asdecimal=True), nullable=False)
    avg_cost_price: Mapped[Decimal] = mapped_column(Numeric(18, 4, asdecimal=True), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class PortfolioAllocationTarget(UUIDMixin, TimestampMixin, Base):
    """User-owned target allocation weight per market for deterministic rebalancing drift."""

    __tablename__ = "portfolio_allocation_targets"
    __table_args__ = (
        CheckConstraint("market IN ('IN', 'US')", name="alloc_target_market_valid"),
        CheckConstraint("currency IN ('INR', 'USD')", name="alloc_target_currency_valid"),
        CheckConstraint(
            "(market = 'IN' AND currency = 'INR') OR (market = 'US' AND currency = 'USD')",
            name="alloc_target_market_currency_match",
        ),
        CheckConstraint(
            "target_type IN ('SECTOR', 'CASH', 'HOLDING')",
            name="alloc_target_type_valid",
        ),
        CheckConstraint(
            "target_weight_pct >= 0 AND target_weight_pct <= 100",
            name="alloc_target_weight_range",
        ),
        UniqueConstraint(
            "user_id",
            "market",
            "target_type",
            "target_key",
            name="uq_portfolio_alloc_targets_user_market_key",
        ),
        Index("ix_portfolio_alloc_targets_user_market", "user_id", "market"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    market: Mapped[str] = mapped_column(String(8), nullable=False)
    currency: Mapped[str] = mapped_column(String(8), nullable=False)
    target_type: Mapped[str] = mapped_column(String(16), default="SECTOR", nullable=False)
    target_key: Mapped[str] = mapped_column(String(80), nullable=False)
    target_weight_pct: Mapped[Decimal] = mapped_column(
        Numeric(6, 2, asdecimal=True),
        nullable=False,
    )


class InvestmentPlan(UUIDMixin, TimestampMixin, Base):
    """User-owned SIP & long-term goal-based investment plan (strictly INR or USD isolated)."""

    __tablename__ = "investment_plans"
    __table_args__ = (
        CheckConstraint("market IN ('IN', 'US')", name="inv_plan_market_valid"),
        CheckConstraint("currency IN ('INR', 'USD')", name="inv_plan_currency_valid"),
        CheckConstraint(
            "(market = 'IN' AND currency = 'INR') OR (market = 'US' AND currency = 'USD')",
            name="inv_plan_market_currency_match",
        ),
        CheckConstraint("initial_lump_sum >= 0", name="inv_plan_lump_non_neg"),
        CheckConstraint("monthly_sip_amount >= 0", name="inv_plan_sip_non_neg"),
        CheckConstraint("horizon_years >= 1 AND horizon_years <= 50", name="inv_plan_horizon"),
        CheckConstraint(
            "inflation_rate_pct >= 0 AND inflation_rate_pct <= 25",
            name="inv_plan_inf",
        ),
        Index("ix_investment_plans_user_market", "user_id", "market"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    market: Mapped[str] = mapped_column(String(8), nullable=False)
    currency: Mapped[str] = mapped_column(String(8), nullable=False)
    initial_lump_sum: Mapped[Decimal] = mapped_column(
        Numeric(18, 4, asdecimal=True),
        default=Decimal("0.0000"),
        nullable=False,
    )
    monthly_sip_amount: Mapped[Decimal] = mapped_column(
        Numeric(18, 4, asdecimal=True),
        nullable=False,
    )
    annual_step_up_pct: Mapped[Decimal] = mapped_column(
        Numeric(6, 2, asdecimal=True),
        default=Decimal("0.00"),
        nullable=False,
    )
    horizon_years: Mapped[int] = mapped_column(Integer, nullable=False)
    expected_return_conservative_pct: Mapped[Decimal] = mapped_column(
        Numeric(6, 2, asdecimal=True),
        default=Decimal("8.00"),
        nullable=False,
    )
    expected_return_moderate_pct: Mapped[Decimal] = mapped_column(
        Numeric(6, 2, asdecimal=True),
        default=Decimal("12.00"),
        nullable=False,
    )
    expected_return_optimistic_pct: Mapped[Decimal] = mapped_column(
        Numeric(6, 2, asdecimal=True),
        default=Decimal("15.00"),
        nullable=False,
    )
    inflation_rate_pct: Mapped[Decimal] = mapped_column(
        Numeric(6, 2, asdecimal=True),
        default=Decimal("5.00"),
        nullable=False,
    )
    target_goal_amount: Mapped[Decimal | None] = mapped_column(
        Numeric(18, 4, asdecimal=True),
        nullable=True,
    )
    actual_invested_so_far: Mapped[Decimal] = mapped_column(
        Numeric(18, 4, asdecimal=True),
        default=Decimal("0.0000"),
        nullable=False,
    )
    actual_current_value: Mapped[Decimal] = mapped_column(
        Numeric(18, 4, asdecimal=True),
        default=Decimal("0.0000"),
        nullable=False,
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
