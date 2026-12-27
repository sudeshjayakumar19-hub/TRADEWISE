from __future__ import annotations

import uuid
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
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
from app.models.base import UTCDateTime, UUIDMixin


class BacktestRun(UUIDMixin, Base):
    """Saved historical strategy backtest configuration, provenance, and metric snapshot."""

    __tablename__ = "backtest_runs"
    __table_args__ = (
        CheckConstraint("market IN ('IN', 'US')", name="market_valid"),
        CheckConstraint("currency IN ('INR', 'USD')", name="currency_valid"),
        CheckConstraint(
            "(market = 'IN' AND currency = 'INR') OR (market = 'US' AND currency = 'USD')",
            name="market_currency_match",
        ),
        CheckConstraint(
            "strategy_key IN ('sma_crossover', 'ema_crossover', "
            "'rsi_threshold', 'bollinger_bands')",
            name="strategy_key_valid",
        ),
        CheckConstraint("timeframe IN ('1d', '1w')", name="timeframe_valid"),
        CheckConstraint("status IN ('COMPLETED', 'FAILED')", name="status_valid"),
        CheckConstraint("initial_capital > 0", name="initial_capital_positive"),
        CheckConstraint("final_capital >= 0", name="final_capital_non_negative"),
        CheckConstraint("fee_bps >= 0 AND flat_fee >= 0 AND slippage_bps >= 0", name="costs_valid"),
        CheckConstraint("total_trades >= 0", name="total_trades_non_negative"),
        UniqueConstraint("id", "user_id", name="uq_backtest_runs_id_user"),
        Index("ix_backtest_runs_user_created", "user_id", "created_at"),
        Index(
            "ix_backtest_runs_user_instrument_window",
            "user_id",
            "instrument_id",
            "start_date",
            "end_date",
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    instrument_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("instruments.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    symbol: Mapped[str] = mapped_column(String(32), nullable=False)
    exchange: Mapped[str] = mapped_column(String(16), nullable=False)
    market: Mapped[str] = mapped_column(String(8), nullable=False)
    currency: Mapped[str] = mapped_column(String(8), nullable=False)

    strategy_key: Mapped[str] = mapped_column(String(32), nullable=False)
    strategy_name: Mapped[str] = mapped_column(String(80), nullable=False)
    strategy_params_json: Mapped[str] = mapped_column(Text, nullable=False)
    timeframe: Mapped[str] = mapped_column(String(8), default="1d", nullable=False)

    start_date: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    end_date: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)

    initial_capital: Mapped[Decimal] = mapped_column(Numeric(18, 4, asdecimal=True), nullable=False)
    fee_bps: Mapped[Decimal] = mapped_column(Numeric(8, 4, asdecimal=True), nullable=False)
    flat_fee: Mapped[Decimal] = mapped_column(Numeric(18, 4, asdecimal=True), nullable=False)
    slippage_bps: Mapped[Decimal] = mapped_column(Numeric(8, 4, asdecimal=True), nullable=False)

    status: Mapped[str] = mapped_column(String(16), default="COMPLETED", nullable=False)

    # Historical sample dataset provenance
    data_source: Mapped[str] = mapped_column(String(64), nullable=False)
    dataset_version: Mapped[str] = mapped_column(String(64), nullable=False)
    is_sample: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    data_as_of: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    candles_evaluated: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    warmup_candles: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Performance summary snapshot (Decimal-computed from simulated trades)
    final_capital: Mapped[Decimal] = mapped_column(Numeric(18, 4, asdecimal=True), nullable=False)
    net_pnl: Mapped[Decimal] = mapped_column(Numeric(18, 4, asdecimal=True), nullable=False)
    total_return_percent: Mapped[Decimal] = mapped_column(
        Numeric(10, 4, asdecimal=True),
        nullable=False,
    )
    benchmark_symbol: Mapped[str | None] = mapped_column(String(32), nullable=True)
    benchmark_return_percent: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 4, asdecimal=True),
        nullable=True,
    )

    total_trades: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    winning_trades: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    losing_trades: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    breakeven_trades: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    win_rate_percent: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 4, asdecimal=True),
        nullable=True,
    )
    average_profit: Mapped[Decimal | None] = mapped_column(
        Numeric(18, 4, asdecimal=True),
        nullable=True,
    )
    average_loss: Mapped[Decimal | None] = mapped_column(
        Numeric(18, 4, asdecimal=True),
        nullable=True,
    )
    profit_factor: Mapped[Decimal | None] = mapped_column(
        Numeric(12, 4, asdecimal=True),
        nullable=True,
    )
    max_drawdown_percent: Mapped[Decimal] = mapped_column(
        Numeric(10, 4, asdecimal=True),
        default=Decimal("0.0000"),
        nullable=False,
    )
    average_rr: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 4, asdecimal=True),
        nullable=True,
    )
    expectancy_per_trade: Mapped[Decimal | None] = mapped_column(
        Numeric(18, 4, asdecimal=True),
        nullable=True,
    )
    total_fees_and_slippage: Mapped[Decimal] = mapped_column(
        Numeric(18, 4, asdecimal=True),
        default=Decimal("0.0000"),
        nullable=False,
    )
    exposure_percent: Mapped[Decimal] = mapped_column(
        Numeric(10, 4, asdecimal=True),
        default=Decimal("0.0000"),
        nullable=False,
    )

    equity_curve_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    assumptions_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    warnings_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        UTCDateTime(),
        server_default=func.now(),
        default=lambda: datetime.now(UTC),
        index=True,
        nullable=False,
    )

    trades: Mapped[list[BacktestTrade]] = relationship(
        back_populates="run",
        cascade="all, delete-orphan",
        order_by="BacktestTrade.trade_number",
    )


class BacktestTrade(UUIDMixin, Base):
    """Individual simulated round-trip equity trade belonging strictly to one BacktestRun."""

    __tablename__ = "backtest_trades"
    __table_args__ = (
        CheckConstraint("direction = 'LONG'", name="direction_long_only"),
        CheckConstraint("quantity > 0", name="quantity_positive"),
        CheckConstraint("entry_price > 0 AND exit_price > 0", name="prices_positive"),
        CheckConstraint("total_fees >= 0 AND total_slippage >= 0", name="costs_non_negative"),
        ForeignKeyConstraint(
            ["run_id", "user_id"],
            ["backtest_runs.id", "backtest_runs.user_id"],
            ondelete="CASCADE",
            name="fk_backtest_trades_run_owner",
        ),
        Index("ix_backtest_trades_run_number", "run_id", "trade_number"),
    )

    run_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), index=True, nullable=False)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), index=True, nullable=False)
    trade_number: Mapped[int] = mapped_column(Integer, nullable=False)
    direction: Mapped[str] = mapped_column(String(8), default="LONG", nullable=False)

    entry_signal_time: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    entry_time: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    entry_reference_open: Mapped[Decimal] = mapped_column(
        Numeric(18, 4, asdecimal=True),
        nullable=False,
    )
    entry_price: Mapped[Decimal] = mapped_column(Numeric(18, 4, asdecimal=True), nullable=False)
    entry_fee: Mapped[Decimal] = mapped_column(Numeric(18, 4, asdecimal=True), nullable=False)
    entry_reason: Mapped[str] = mapped_column(String(255), nullable=False)

    exit_signal_time: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    exit_time: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    exit_reference_price: Mapped[Decimal] = mapped_column(
        Numeric(18, 4, asdecimal=True),
        nullable=False,
    )
    exit_price: Mapped[Decimal] = mapped_column(Numeric(18, 4, asdecimal=True), nullable=False)
    exit_fee: Mapped[Decimal] = mapped_column(Numeric(18, 4, asdecimal=True), nullable=False)
    exit_reason: Mapped[str] = mapped_column(String(255), nullable=False)

    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    gross_pnl: Mapped[Decimal] = mapped_column(Numeric(18, 4, asdecimal=True), nullable=False)
    total_fees: Mapped[Decimal] = mapped_column(Numeric(18, 4, asdecimal=True), nullable=False)
    total_slippage: Mapped[Decimal] = mapped_column(Numeric(18, 4, asdecimal=True), nullable=False)
    net_pnl: Mapped[Decimal] = mapped_column(Numeric(18, 4, asdecimal=True), nullable=False)
    return_percent: Mapped[Decimal] = mapped_column(Numeric(10, 4, asdecimal=True), nullable=False)
    holding_bars: Mapped[int] = mapped_column(Integer, nullable=False)
    is_forced_final_exit: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    run: Mapped[BacktestRun] = relationship(back_populates="trades")
