from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

MarketValue = Literal["IN", "US"]
CurrencyValue = Literal["INR", "USD"]
StrategyKeyValue = Literal[
    "sma_crossover",
    "ema_crossover",
    "rsi_threshold",
    "bollinger_bands",
]
BacktestTimeframe = Literal["1d", "1w"]


class BacktestInstrumentOption(BaseModel):
    id: uuid.UUID
    symbol: str
    exchange: str
    market: MarketValue
    currency: CurrencyValue
    name: str
    asset_class: str
    available_start_date: date
    available_end_date: date
    total_daily_candles: int
    supported_timeframes: list[BacktestTimeframe]
    data_source: str
    dataset_version: str
    is_sample: bool = True
    as_of: datetime


class StrategyParamSpecResponse(BaseModel):
    name: str
    label: str
    param_type: Literal["int", "float", "choice"]
    default: int | float | str
    min_value: float | None = None
    max_value: float | None = None
    step: float | None = None
    choices: list[str] = Field(default_factory=list)
    description: str


class StrategyDefinitionResponse(BaseModel):
    key: StrategyKeyValue
    name: str
    summary: str
    beginner_explanation: str
    entry_rule: str
    exit_rule: str
    academy_lesson_slug: str
    academy_lesson_title: str
    parameters: list[StrategyParamSpecResponse]


class RunBacktestRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    instrument_id: uuid.UUID
    strategy_key: StrategyKeyValue
    strategy_params: dict[str, Any] = Field(default_factory=dict)
    timeframe: BacktestTimeframe = "1d"
    start_date: date
    end_date: date
    initial_capital: Decimal = Field(
        gt=0,
        le=Decimal("1000000000"),
        max_digits=18,
        decimal_places=4,
    )
    fee_bps: Decimal = Field(
        default=Decimal("10"),
        ge=0,
        le=500,
        max_digits=8,
        decimal_places=4,
    )
    flat_fee: Decimal = Field(
        default=Decimal("0"),
        ge=0,
        le=10000,
        max_digits=18,
        decimal_places=4,
    )
    slippage_bps: Decimal = Field(
        default=Decimal("5"),
        ge=0,
        le=500,
        max_digits=8,
        decimal_places=4,
    )
    save_run: bool = True

    @model_validator(mode="after")
    def validate_dates(self) -> RunBacktestRequest:
        if self.end_date <= self.start_date:
            raise ValueError("End date must be strictly after start date.")
        return self


class BacktestTradeResponse(BaseModel):
    id: uuid.UUID
    trade_number: int
    direction: Literal["LONG"] = "LONG"
    entry_signal_time: datetime
    entry_time: datetime
    entry_reference_open: Decimal
    entry_price: Decimal
    entry_fee: Decimal
    entry_reason: str
    exit_signal_time: datetime
    exit_time: datetime
    exit_reference_price: Decimal
    exit_price: Decimal
    exit_fee: Decimal
    exit_reason: str
    quantity: int
    gross_pnl: Decimal
    total_fees: Decimal
    total_slippage: Decimal
    net_pnl: Decimal
    return_percent: Decimal
    holding_bars: int
    is_forced_final_exit: bool


class BacktestEquityPointResponse(BaseModel):
    timestamp: datetime
    equity: Decimal
    cash: Decimal
    position_value: Decimal
    drawdown_percent: Decimal
    close_price: Decimal


class BacktestPriceCandleResponse(BaseModel):
    time: int
    timestamp: datetime
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: int


class BacktestChartMarkerResponse(BaseModel):
    time: int
    timestamp: datetime
    position: Literal["belowBar", "aboveBar"]
    action: Literal["BUY", "SELL"]
    price: Decimal
    label: str
    reason: str
    trade_number: int


class BacktestProvenanceResponse(BaseModel):
    data_source: str
    dataset_version: str
    is_sample: bool = True
    data_as_of: datetime
    market: MarketValue
    currency: CurrencyValue
    candles_evaluated: int
    warmup_candles: int
    disclaimers: list[str]


class BacktestSummaryResponse(BaseModel):
    id: uuid.UUID
    instrument_id: uuid.UUID
    symbol: str
    exchange: str
    market: MarketValue
    currency: CurrencyValue
    strategy_key: StrategyKeyValue
    strategy_name: str
    strategy_params: dict[str, int | float | str]
    timeframe: BacktestTimeframe
    start_date: datetime
    end_date: datetime
    initial_capital: Decimal
    final_capital: Decimal
    net_pnl: Decimal
    total_return_percent: Decimal
    benchmark_symbol: str | None = None
    benchmark_return_percent: Decimal | None = None
    total_trades: int
    winning_trades: int
    losing_trades: int
    breakeven_trades: int
    win_rate_percent: Decimal | None = None
    average_profit: Decimal | None = None
    average_loss: Decimal | None = None
    profit_factor: Decimal | None = None
    max_drawdown_percent: Decimal
    average_rr: Decimal | None = None
    expectancy_per_trade: Decimal | None = None
    total_fees_and_slippage: Decimal
    exposure_percent: Decimal
    fee_bps: Decimal
    flat_fee: Decimal
    slippage_bps: Decimal
    status: Literal["COMPLETED", "FAILED"]
    is_saved: bool = True
    created_at: datetime


class BacktestDetailResponse(BacktestSummaryResponse):
    provenance: BacktestProvenanceResponse
    assumptions: list[str]
    warnings: list[str]
    trades: list[BacktestTradeResponse]
    equity_curve: list[BacktestEquityPointResponse]
    price_candles: list[BacktestPriceCandleResponse]
    markers: list[BacktestChartMarkerResponse]


class CompareStrategySpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    strategy_key: StrategyKeyValue
    strategy_params: dict[str, Any] = Field(default_factory=dict)


class CompareStrategiesRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    instrument_id: uuid.UUID
    timeframe: BacktestTimeframe = "1d"
    start_date: date
    end_date: date
    initial_capital: Decimal = Field(
        gt=0,
        le=Decimal("1000000000"),
        max_digits=18,
        decimal_places=4,
    )
    fee_bps: Decimal = Field(default=Decimal("10"), ge=0, le=500, max_digits=8, decimal_places=4)
    flat_fee: Decimal = Field(default=Decimal("0"), ge=0, le=10000, max_digits=18, decimal_places=4)
    slippage_bps: Decimal = Field(
        default=Decimal("5"),
        ge=0,
        le=500,
        max_digits=8,
        decimal_places=4,
    )
    strategies: list[CompareStrategySpec] = Field(min_length=2, max_length=4)

    @model_validator(mode="after")
    def validate_dates(self) -> CompareStrategiesRequest:
        if self.end_date <= self.start_date:
            raise ValueError("End date must be strictly after start date.")
        return self


class CompareStrategiesResponse(BaseModel):
    instrument_id: uuid.UUID
    symbol: str
    exchange: str
    market: MarketValue
    currency: CurrencyValue
    timeframe: BacktestTimeframe
    start_date: date
    end_date: date
    benchmark_symbol: str | None = None
    benchmark_return_percent: Decimal | None = None
    provenance: BacktestProvenanceResponse
    results: list[BacktestSummaryResponse]
