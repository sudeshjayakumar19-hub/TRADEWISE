from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

MarketValue = Literal["IN", "US"]
CurrencyValue = Literal["INR", "USD"]
OrderSideValue = Literal["BUY", "SELL"]
OrderTypeValue = Literal["MARKET", "LIMIT"]
OrderStatusValue = Literal["PENDING", "FILLED", "CANCELLED", "REJECTED"]

MIN_VIRTUAL_CAPITAL = Decimal("1000.0000")
MAX_VIRTUAL_CAPITAL = Decimal("100000000.0000")


class CreatePaperAccountRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    market: MarketValue
    name: str | None = Field(default=None, min_length=2, max_length=80)
    initial_capital: Decimal = Field(ge=MIN_VIRTUAL_CAPITAL, le=MAX_VIRTUAL_CAPITAL)
    simulated_fee_bps: Decimal | None = Field(default=None, ge=Decimal("0"), le=Decimal("500"))
    simulated_flat_fee: Decimal | None = Field(default=None, ge=Decimal("0"), le=Decimal("1000"))
    simulated_slippage_bps: Decimal | None = Field(
        default=None,
        ge=Decimal("0"),
        le=Decimal("500"),
    )


class UpdatePaperAccountConfigRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=2, max_length=80)
    simulated_fee_bps: Decimal | None = Field(default=None, ge=Decimal("0"), le=Decimal("500"))
    simulated_flat_fee: Decimal | None = Field(default=None, ge=Decimal("0"), le=Decimal("1000"))
    simulated_slippage_bps: Decimal | None = Field(
        default=None,
        ge=Decimal("0"),
        le=Decimal("500"),
    )


class PlacePaperOrderRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    instrument_id: uuid.UUID
    side: OrderSideValue
    order_type: OrderTypeValue
    quantity: Decimal = Field(gt=Decimal("0"), le=Decimal("1000000"))
    limit_price: Decimal | None = Field(default=None, gt=Decimal("0"))
    client_order_id: str | None = Field(default=None, min_length=8, max_length=64)
    confirmed: bool = Field(
        default=False,
        description="Explicit user confirmation required before submitting a simulated order.",
    )
    simulated_trade_date: datetime | None = None

    @field_validator("quantity")
    @classmethod
    def require_whole_equity_shares(cls, value: Decimal) -> Decimal:
        if value != value.to_integral_value():
            raise ValueError(
                "Phase 1 long-only equity orders require whole-number share quantities."
            )
        return value

    @model_validator(mode="after")
    def validate_order_fields(self) -> PlacePaperOrderRequest:
        if not self.confirmed:
            raise ValueError(
                "Explicit confirmation (confirmed=true) is required to submit a simulated order."
            )
        if self.order_type == "LIMIT" and self.limit_price is None:
            raise ValueError("Limit orders require a positive limit_price.")
        if self.order_type == "MARKET" and self.limit_price is not None:
            raise ValueError("Market orders must not specify a limit_price.")
        return self


class ResetPaperAccountRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    confirm_reset: bool = Field(
        description="Explicit confirmation required to reset the paper trading account."
    )
    new_initial_capital: Decimal | None = Field(
        default=None,
        ge=MIN_VIRTUAL_CAPITAL,
        le=MAX_VIRTUAL_CAPITAL,
    )
    reason: str | None = Field(default=None, max_length=255)

    @model_validator(mode="after")
    def require_explicit_confirmation(self) -> ResetPaperAccountRequest:
        if not self.confirm_reset:
            raise ValueError("Explicit reset confirmation (confirm_reset=true) is required.")
        return self


class PaperAccountResponse(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    name: str
    market: MarketValue
    currency: CurrencyValue
    broker_type: Literal["PAPER"] = "PAPER"
    initial_capital: Decimal
    cash_balance: Decimal
    reserved_cash: Decimal
    available_cash: Decimal
    realized_pnl: Decimal
    simulated_fee_bps: Decimal
    simulated_flat_fee: Decimal
    simulated_slippage_bps: Decimal
    reset_count: int
    last_reset_at: datetime | None
    is_simulated: bool = True
    created_at: datetime
    updated_at: datetime


class PaperHoldingResponse(BaseModel):
    id: uuid.UUID
    instrument_id: uuid.UUID
    symbol: str
    name: str
    exchange: str
    market: MarketValue
    currency: CurrencyValue
    quantity: Decimal
    reserved_quantity: Decimal
    available_quantity: Decimal
    avg_cost_price: Decimal
    invested_value: Decimal
    reference_price: Decimal | None
    reference_as_of: datetime | None
    price_source: str | None
    is_sample_price: bool
    current_value: Decimal | None
    unrealized_pnl: Decimal | None
    unrealized_pnl_percent: Decimal | None
    allocation_percent: Decimal
    is_simulated: bool = True


class PortfolioSummaryResponse(BaseModel):
    account: PaperAccountResponse
    total_virtual_capital: Decimal
    available_cash: Decimal
    reserved_cash: Decimal
    cash_balance: Decimal
    invested_value: Decimal
    holdings_market_value: Decimal
    total_portfolio_value: Decimal
    unrealized_pnl: Decimal
    realized_pnl: Decimal
    total_pnl: Decimal
    total_pnl_percent: Decimal
    cash_allocation_percent: Decimal
    holdings_allocation_percent: Decimal
    ledger_balance: Decimal
    ledger_reconciled: bool
    is_simulated: bool = True
    disclaimer: str
    holdings: list[PaperHoldingResponse]


class PaperTradeExecutionResponse(BaseModel):
    id: uuid.UUID
    order_id: uuid.UUID
    account_id: uuid.UUID
    instrument_id: uuid.UUID
    symbol: str
    exchange: str
    market: MarketValue
    currency: CurrencyValue
    side: OrderSideValue
    executed_qty: Decimal
    reference_price: Decimal
    simulated_slippage_total: Decimal
    executed_price: Decimal
    gross_amount: Decimal
    simulated_fee: Decimal
    net_amount: Decimal
    simulated_realized_pnl: Decimal | None
    price_source: str
    is_sample_price: bool
    is_simulated: bool = True
    executed_at: datetime


class PaperOrderResponse(BaseModel):
    id: uuid.UUID
    account_id: uuid.UUID
    instrument_id: uuid.UUID
    symbol: str
    name: str
    exchange: str
    market: MarketValue
    currency: CurrencyValue
    client_order_id: str | None
    side: OrderSideValue
    order_type: OrderTypeValue
    quantity: Decimal
    filled_quantity: Decimal
    limit_price: Decimal | None
    reserved_cash_amount: Decimal
    status: OrderStatusValue
    rejection_reason: str | None
    reference_price: Decimal | None
    reference_as_of: datetime | None
    price_source: str | None
    is_sample_price: bool
    is_simulated: bool = True
    executed_price: Decimal | None
    executed_at: datetime | None
    cancelled_at: datetime | None
    broker_order_ref: str | None
    created_at: datetime
    updated_at: datetime
    execution: PaperTradeExecutionResponse | None = None


class PaperLedgerEntryResponse(BaseModel):
    id: uuid.UUID
    account_id: uuid.UUID
    market: MarketValue
    currency: CurrencyValue
    reset_generation: int
    entry_type: str
    amount: Decimal
    balance_after: Decimal
    reference_order_id: uuid.UUID | None
    is_simulated: bool = True
    note: str
    created_at: datetime


class PaperLedgerResponse(BaseModel):
    account_id: uuid.UUID
    market: MarketValue
    currency: CurrencyValue
    cash_balance: Decimal
    ledger_balance: Decimal
    ledger_reconciled: bool
    entries: list[PaperLedgerEntryResponse]


class PaperResetAuditResponse(BaseModel):
    id: uuid.UUID
    account_id: uuid.UUID
    market: MarketValue
    currency: CurrencyValue
    reset_generation: int
    previous_initial_capital: Decimal
    new_initial_capital: Decimal
    previous_cash_balance: Decimal
    previous_realized_pnl: Decimal
    cleared_positions_count: int
    cleared_orders_count: int
    cleared_trades_count: int
    reason: str | None
    reset_at: datetime


class EvaluateOrdersResponse(BaseModel):
    evaluated_count: int
    filled_count: int
    skipped_count: int
    filled_orders: list[PaperOrderResponse]


class ResetPaperAccountResponse(BaseModel):
    message: str
    account: PaperAccountResponse
    audit: PaperResetAuditResponse
