from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

MarketValue = Literal["IN", "US"]
CurrencyValue = Literal["INR", "USD"]
JournalSourceType = Literal["MANUAL", "PAPER_TRADE"]
JournalStatus = Literal["OPEN", "COMPLETED"]


class JournalTagResponse(BaseModel):
    id: uuid.UUID
    name: str
    slug: str
    usage_count: int = 0


class LinkedPaperTradeSummary(BaseModel):
    id: uuid.UUID
    order_id: uuid.UUID
    account_id: uuid.UUID
    symbol: str
    exchange: str
    market: MarketValue
    currency: CurrencyValue
    side: Literal["BUY", "SELL"]
    executed_qty: Decimal
    executed_price: Decimal
    simulated_fee: Decimal
    simulated_realized_pnl: Decimal | None = None
    is_simulated: bool = True
    executed_at: datetime


class EligiblePaperTradeResponse(LinkedPaperTradeSummary):
    already_linked: bool = False
    linked_journal_entry_id: uuid.UUID | None = None


class CreateJournalEntryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    symbol: str = Field(min_length=1, max_length=24)
    market: MarketValue
    strategy_name: str | None = Field(default=None, max_length=80)
    status: JournalStatus = "OPEN"
    entry_date: datetime
    exit_date: datetime | None = None
    entry_price: Decimal = Field(gt=0, max_digits=18, decimal_places=4)
    exit_price: Decimal | None = Field(default=None, gt=0, max_digits=18, decimal_places=4)
    quantity: Decimal = Field(gt=0, max_digits=18, decimal_places=6)
    stop_loss: Decimal | None = Field(default=None, gt=0, max_digits=18, decimal_places=4)
    target_price: Decimal | None = Field(default=None, gt=0, max_digits=18, decimal_places=4)
    expected_rr: Decimal | None = Field(default=None, gt=0, max_digits=10, decimal_places=4)
    fees: Decimal = Field(default=Decimal("0"), ge=0, max_digits=18, decimal_places=4)
    actual_pnl: Decimal | None = Field(default=None, max_digits=18, decimal_places=4)
    entry_reason: str | None = Field(default=None, max_length=2000)
    exit_reason: str | None = Field(default=None, max_length=2000)
    notes: str | None = Field(default=None, max_length=4000)
    emotional_state: str | None = Field(default=None, max_length=64)
    lessons_learned: str | None = Field(default=None, max_length=2000)
    tags: list[str] = Field(default_factory=list, max_length=15)
    mistakes: list[str] = Field(default_factory=list, max_length=15)
    linked_trade_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def validate_entry_consistency(self) -> CreateJournalEntryRequest:
        if self.stop_loss is not None and self.stop_loss >= self.entry_price:
            raise ValueError("For a long trade, stop-loss must be strictly below entry price.")
        if self.target_price is not None and self.target_price <= self.entry_price:
            raise ValueError("For a long trade, target price must be strictly above entry price.")
        if self.exit_date is not None and self.exit_date < self.entry_date:
            raise ValueError("Exit date cannot be earlier than entry date.")
        if self.status == "OPEN" and self.actual_pnl is not None:
            raise ValueError(
                "Open journal entries cannot record final actual P&L; mark the entry COMPLETED."
            )
        return self


class UpdateJournalEntryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    symbol: str | None = Field(default=None, min_length=1, max_length=24)
    market: MarketValue | None = None
    strategy_name: str | None = Field(default=None, max_length=80)
    status: JournalStatus | None = None
    entry_date: datetime | None = None
    exit_date: datetime | None = None
    entry_price: Decimal | None = Field(default=None, gt=0, max_digits=18, decimal_places=4)
    exit_price: Decimal | None = Field(default=None, gt=0, max_digits=18, decimal_places=4)
    quantity: Decimal | None = Field(default=None, gt=0, max_digits=18, decimal_places=6)
    stop_loss: Decimal | None = Field(default=None, gt=0, max_digits=18, decimal_places=4)
    target_price: Decimal | None = Field(default=None, gt=0, max_digits=18, decimal_places=4)
    expected_rr: Decimal | None = Field(default=None, gt=0, max_digits=10, decimal_places=4)
    fees: Decimal | None = Field(default=None, ge=0, max_digits=18, decimal_places=4)
    actual_pnl: Decimal | None = Field(default=None, max_digits=18, decimal_places=4)
    clear_actual_pnl: bool = False
    clear_exit_fields: bool = False
    entry_reason: str | None = Field(default=None, max_length=2000)
    exit_reason: str | None = Field(default=None, max_length=2000)
    notes: str | None = Field(default=None, max_length=4000)
    emotional_state: str | None = Field(default=None, max_length=64)
    lessons_learned: str | None = Field(default=None, max_length=2000)
    tags: list[str] | None = Field(default=None, max_length=15)
    mistakes: list[str] | None = Field(default=None, max_length=15)


class LinkPaperTradeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    paper_trade_id: uuid.UUID
    sync_trade_fields: bool = True


class JournalEntryResponse(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    source_type: JournalSourceType
    source_label: str
    linked_trade_id: uuid.UUID | None = None
    linked_trade: LinkedPaperTradeSummary | None = None
    instrument_id: uuid.UUID | None = None
    symbol: str
    market: MarketValue
    currency: CurrencyValue
    direction: Literal["LONG"] = "LONG"
    status: JournalStatus
    strategy_name: str | None = None
    entry_date: datetime
    exit_date: datetime | None = None
    entry_price: Decimal
    exit_price: Decimal | None = None
    quantity: Decimal
    stop_loss: Decimal | None = None
    target_price: Decimal | None = None
    expected_rr: Decimal | None = None
    fees: Decimal
    actual_pnl: Decimal | None = None
    entry_reason: str | None = None
    exit_reason: str | None = None
    notes: str | None = None
    emotional_state: str | None = None
    lessons_learned: str | None = None
    tags: list[str]
    mistakes: list[str]
    created_at: datetime
    updated_at: datetime


class CurrencyPerformanceSummary(BaseModel):
    market: MarketValue
    currency: CurrencyValue
    total_entries: int
    completed_entries: int
    open_entries: int
    completed_with_pnl: int
    winning_trades: int
    losing_trades: int
    breakeven_trades: int
    win_rate_percent: Decimal | None = None
    total_recorded_pnl: Decimal | None = None
    average_pnl: Decimal | None = None


class StrategyPerformanceItem(BaseModel):
    strategy_name: str
    market: MarketValue
    currency: CurrencyValue
    total_entries: int
    completed_entries: int
    completed_with_pnl: int
    winning_trades: int
    losing_trades: int
    win_rate_percent: Decimal | None = None
    total_pnl: Decimal | None = None
    average_pnl: Decimal | None = None
    average_expected_rr: Decimal | None = None


class MistakeCountItem(BaseModel):
    mistake: str
    count: int


class EquityCurvePoint(BaseModel):
    entry_id: uuid.UUID
    symbol: str
    recorded_at: datetime
    trade_pnl: Decimal
    cumulative_pnl: Decimal
    source_type: JournalSourceType


class JournalStatsResponse(BaseModel):
    market_filter: Literal["ALL", "IN", "US"]
    currency: CurrencyValue | None = None
    total_entries: int
    completed_entries: int
    open_entries: int
    manual_entries: int
    linked_paper_entries: int
    completed_with_pnl_count: int
    completed_missing_pnl_count: int
    winning_trades: int
    losing_trades: int
    breakeven_trades: int
    win_rate_percent: Decimal | None = None
    win_rate_note: str
    total_recorded_pnl: Decimal | None = None
    average_pnl: Decimal | None = None
    average_risk_reward: Decimal | None = None
    pnl_aggregation_note: str | None = None
    currency_summaries: list[CurrencyPerformanceSummary]
    strategy_performance: list[StrategyPerformanceItem]
    common_mistakes: list[MistakeCountItem]
    equity_curve: list[EquityCurvePoint]
