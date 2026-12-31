from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class PortfolioHoldingAnalyticsItem(BaseModel):
    instrument_id: uuid.UUID
    symbol: str
    name: str
    exchange: str
    sector: str
    market: Literal["IN", "US"]
    currency: Literal["INR", "USD"]
    quantity: Decimal
    avg_cost_price: Decimal
    cost_basis: Decimal
    reference_price: Decimal | None = None
    market_value: Decimal
    unrealized_pnl: Decimal
    unrealized_pnl_pct: Decimal | None = None
    daily_change_pct: Decimal | None = None
    weight_pct: Decimal
    is_sample_price: bool = True


class EquityCurvePoint(BaseModel):
    date_label: str
    portfolio_value: Decimal
    portfolio_return_pct: Decimal
    benchmark_return_pct: Decimal | None = None


class AllocationSlice(BaseModel):
    label: str
    category: Literal["SECTOR", "HOLDING", "CASH"]
    value: Decimal
    weight_pct: Decimal


class RebalanceDriftItem(BaseModel):
    target_id: uuid.UUID | None = None
    target_type: Literal["SECTOR", "CASH", "HOLDING"]
    target_key: str
    current_weight_pct: Decimal
    target_weight_pct: Decimal
    drift_pct: Decimal
    illustrative_delta_amount: Decimal


class PortfolioRiskSummary(BaseModel):
    invested_exposure_pct: Decimal
    cash_reserve_pct: Decimal
    largest_holding_symbol: str | None = None
    largest_holding_weight_pct: Decimal
    largest_sector_name: str | None = None
    largest_sector_weight_pct: Decimal
    hhi_concentration_index: Decimal
    diversification_rating: Literal["WELL_DIVERSIFIED", "MODERATE", "CONCENTRATED", "CASH_ONLY"]
    max_drawdown_pct: Decimal
    total_simulated_fees_paid: Decimal
    total_simulated_slippage: Decimal
    risk_notes: list[str] = []


class PortfolioAnalyticsResponse(BaseModel):
    market: Literal["IN", "US"]
    currency: Literal["INR", "USD"]
    has_paper_account: bool
    account_id: uuid.UUID | None = None
    account_name: str | None = None
    is_simulated: bool = True
    initial_capital: Decimal
    available_cash: Decimal
    reserved_cash: Decimal
    cash_balance: Decimal
    invested_cost_basis: Decimal
    holdings_market_value: Decimal
    total_portfolio_value: Decimal
    realized_pnl: Decimal
    unrealized_pnl: Decimal
    total_pnl: Decimal
    total_return_pct: Decimal
    daily_pnl_estimate: Decimal
    daily_return_pct: Decimal
    benchmark_symbol: str
    benchmark_return_pct: Decimal | None = None
    holdings: list[PortfolioHoldingAnalyticsItem] = []
    sector_allocation: list[AllocationSlice] = []
    holding_allocation: list[AllocationSlice] = []
    equity_curve: list[EquityCurvePoint] = []
    risk_summary: PortfolioRiskSummary
    rebalance_drift: list[RebalanceDriftItem] = []
    top_winner_symbol: str | None = None
    top_loser_symbol: str | None = None
    open_orders_count: int = 0
    total_executions_count: int = 0
    journal_entries_count: int = 0
    watchlist_count: int = 0
    data_mode: str = "SAMPLE"
    is_sample_data: bool = True
    disclaimer: str = (
        "Simulated virtual portfolio analytics strictly isolated by currency. "
        "Reconciled deterministically from your TRADEWISE paper trading ledger; "
        "not real-money custody or investment advice."
    )


class CreateTrackedHoldingRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    symbol: str = Field(min_length=1, max_length=32)
    exchange: str = Field(min_length=2, max_length=16)
    market: Literal["IN", "US"]
    sector: str | None = Field(default=None, max_length=80)
    quantity: Decimal = Field(gt=Decimal("0"))
    avg_cost_price: Decimal = Field(gt=Decimal("0"))
    notes: str | None = Field(default=None, max_length=500)


class TrackedHoldingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    symbol: str
    exchange: str
    market: Literal["IN", "US"]
    currency: Literal["INR", "USD"]
    sector: str | None
    quantity: Decimal
    avg_cost_price: Decimal
    cost_basis: Decimal
    notes: str | None
    source_label: str = "MANUAL_TRACKED"
    created_at: datetime


class UpsertAllocationTargetRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    market: Literal["IN", "US"]
    target_type: Literal["SECTOR", "CASH", "HOLDING"] = "SECTOR"
    target_key: str = Field(min_length=1, max_length=80)
    target_weight_pct: Decimal = Field(ge=Decimal("0"), le=Decimal("100"))


class AllocationTargetResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    market: Literal["IN", "US"]
    currency: Literal["INR", "USD"]
    target_type: Literal["SECTOR", "CASH", "HOLDING"]
    target_key: str
    target_weight_pct: Decimal


class SipProjectionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    market: Literal["IN", "US"] = "IN"
    initial_lump_sum: Decimal = Field(default=Decimal("0"), ge=Decimal("0"))
    monthly_sip_amount: Decimal = Field(ge=Decimal("0"))
    annual_step_up_pct: Decimal = Field(default=Decimal("0"), ge=Decimal("0"), le=Decimal("50"))
    horizon_years: int = Field(ge=1, le=50)
    conservative_return_pct: Decimal = Field(
        default=Decimal("8.00"), ge=Decimal("0"), le=Decimal("40")
    )
    moderate_return_pct: Decimal = Field(
        default=Decimal("12.00"), ge=Decimal("0"), le=Decimal("40")
    )
    optimistic_return_pct: Decimal = Field(
        default=Decimal("15.00"), ge=Decimal("0"), le=Decimal("40")
    )
    inflation_rate_pct: Decimal = Field(default=Decimal("5.00"), ge=Decimal("0"), le=Decimal("25"))
    target_goal_amount: Decimal | None = Field(default=None, gt=Decimal("0"))
    actual_invested_so_far: Decimal = Field(default=Decimal("0"), ge=Decimal("0"))
    actual_current_value: Decimal = Field(default=Decimal("0"), ge=Decimal("0"))


class SipYearlySchedulePoint(BaseModel):
    year: int
    annual_contribution: Decimal
    cumulative_invested: Decimal
    conservative_value: Decimal
    moderate_value: Decimal
    optimistic_value: Decimal
    inflation_adjusted_moderate_value: Decimal


class SipScenarioSummary(BaseModel):
    label: Literal["CONSERVATIVE", "MODERATE", "OPTIMISTIC"]
    annual_return_pct: Decimal
    total_invested: Decimal
    projected_value: Decimal
    estimated_wealth_gain: Decimal
    inflation_adjusted_value: Decimal
    goal_gap: Decimal | None = None
    goal_achieved: bool | None = None


class SipProjectionResponse(BaseModel):
    market: Literal["IN", "US"]
    currency: Literal["INR", "USD"]
    total_invested: Decimal
    scenarios: list[SipScenarioSummary]
    yearly_schedule: list[SipYearlySchedulePoint]
    required_monthly_sip_for_goal: Decimal | None = None
    actual_invested_so_far: Decimal
    actual_current_value: Decimal
    actual_vs_target_progress_pct: Decimal | None = None
    assumptions: list[str]
    disclaimer: str = (
        "Illustrative mathematical compounding estimate only — market returns fluctuate "
        "and are never guaranteed. Past or assumed returns do not guarantee future outcomes."
    )


class CreateInvestmentPlanRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=2, max_length=120)
    market: Literal["IN", "US"]
    initial_lump_sum: Decimal = Field(default=Decimal("0"), ge=Decimal("0"))
    monthly_sip_amount: Decimal = Field(ge=Decimal("0"))
    annual_step_up_pct: Decimal = Field(default=Decimal("0"), ge=Decimal("0"), le=Decimal("50"))
    horizon_years: int = Field(ge=1, le=50)
    expected_return_conservative_pct: Decimal = Field(
        default=Decimal("8.00"), ge=Decimal("0"), le=Decimal("40")
    )
    expected_return_moderate_pct: Decimal = Field(
        default=Decimal("12.00"), ge=Decimal("0"), le=Decimal("40")
    )
    expected_return_optimistic_pct: Decimal = Field(
        default=Decimal("15.00"), ge=Decimal("0"), le=Decimal("40")
    )
    inflation_rate_pct: Decimal = Field(default=Decimal("5.00"), ge=Decimal("0"), le=Decimal("25"))
    target_goal_amount: Decimal | None = Field(default=None, gt=Decimal("0"))
    actual_invested_so_far: Decimal = Field(default=Decimal("0"), ge=Decimal("0"))
    actual_current_value: Decimal = Field(default=Decimal("0"), ge=Decimal("0"))
    notes: str | None = Field(default=None, max_length=1000)


class UpdateInvestmentPlanProgressRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    actual_invested_so_far: Decimal = Field(ge=Decimal("0"))
    actual_current_value: Decimal = Field(ge=Decimal("0"))
    notes: str | None = Field(default=None, max_length=1000)


class InvestmentPlanResponse(BaseModel):
    id: uuid.UUID
    name: str
    market: Literal["IN", "US"]
    currency: Literal["INR", "USD"]
    initial_lump_sum: Decimal
    monthly_sip_amount: Decimal
    annual_step_up_pct: Decimal
    horizon_years: int
    expected_return_conservative_pct: Decimal
    expected_return_moderate_pct: Decimal
    expected_return_optimistic_pct: Decimal
    inflation_rate_pct: Decimal
    target_goal_amount: Decimal | None
    actual_invested_so_far: Decimal
    actual_current_value: Decimal
    notes: str | None
    projection: SipProjectionResponse
    created_at: datetime
    updated_at: datetime
