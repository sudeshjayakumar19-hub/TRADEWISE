from __future__ import annotations

from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

MarketValue = Literal["IN", "US"]
CurrencyValue = Literal["INR", "USD"]
ConstraintReason = Literal["RISK_BUDGET", "CAPITAL_LIMIT"]


class RiskCalculationRequest(BaseModel):
    """Inputs for a hypothetical long-only equity position-sizing calculation."""

    model_config = ConfigDict(extra="forbid")

    market: MarketValue
    symbol: str | None = Field(default=None, max_length=24)
    account_capital: Decimal = Field(gt=0, max_digits=18, decimal_places=4)
    risk_percent: Decimal = Field(gt=0, le=100, max_digits=6, decimal_places=4)
    entry_price: Decimal = Field(gt=0, max_digits=18, decimal_places=4)
    stop_loss_price: Decimal = Field(gt=0, max_digits=18, decimal_places=4)
    target_price: Decimal = Field(gt=0, max_digits=18, decimal_places=4)
    brokerage_fee_bps: Decimal = Field(
        default=Decimal("0"),
        ge=0,
        le=500,
        max_digits=8,
        decimal_places=4,
    )
    flat_fee_per_order: Decimal = Field(
        default=Decimal("0"),
        ge=0,
        max_digits=18,
        decimal_places=4,
    )
    other_fees: Decimal = Field(
        default=Decimal("0"),
        ge=0,
        max_digits=18,
        decimal_places=4,
    )

    @model_validator(mode="after")
    def validate_long_price_ordering(self) -> RiskCalculationRequest:
        if self.stop_loss_price >= self.entry_price:
            raise ValueError(
                "For a long-only equity trade, stop-loss price must be strictly below entry price."
            )
        if self.target_price <= self.entry_price:
            raise ValueError(
                "For a long-only equity trade, target price must be strictly above entry price."
            )
        return self


class CalculationExplanationItem(BaseModel):
    label: str
    formula: str
    value: str
    meaning: str


class RiskCalculationResponse(BaseModel):
    market: MarketValue
    currency: CurrencyValue
    symbol: str | None = None
    direction: Literal["LONG"] = "LONG"

    account_capital: Decimal
    risk_percent: Decimal
    entry_price: Decimal
    stop_loss_price: Decimal
    target_price: Decimal
    brokerage_fee_bps: Decimal
    flat_fee_per_order: Decimal
    other_fees: Decimal

    max_risk_amount: Decimal
    risk_per_share: Decimal
    reward_per_share: Decimal
    suggested_quantity: int
    raw_risk_based_quantity: int
    max_affordable_quantity: int
    constrained_by: ConstraintReason

    total_position_value: Decimal
    estimated_entry_fee: Decimal
    estimated_stop_exit_fee: Decimal
    estimated_target_exit_fee: Decimal
    estimated_total_fees_at_stop: Decimal
    estimated_total_fees_at_target: Decimal
    estimated_max_loss: Decimal
    gross_potential_profit: Decimal
    potential_profit_at_target: Decimal
    risk_reward_ratio: Decimal
    net_risk_reward_ratio: Decimal
    capital_exposed_percent: Decimal
    remaining_capital: Decimal

    warnings: list[str]
    explanations: list[CalculationExplanationItem]
    is_estimate: bool = True
    disclaimer: str


class RiskWorkedExampleResponse(BaseModel):
    id: str
    title: str
    market: MarketValue
    currency: CurrencyValue
    symbol: str
    scenario_summary: str
    inputs: RiskCalculationRequest
    result: RiskCalculationResponse
