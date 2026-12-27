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
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, UTCDateTime, UUIDMixin
from app.models.market import Instrument


class PaperTradingAccount(UUIDMixin, TimestampMixin, Base):
    """User-owned, market- and currency-isolated simulated paper trading account."""

    __tablename__ = "paper_trading_accounts"
    __table_args__ = (
        CheckConstraint("market IN ('IN', 'US')", name="market_valid"),
        CheckConstraint("currency IN ('INR', 'USD')", name="currency_valid"),
        CheckConstraint("broker_type = 'PAPER'", name="broker_type_paper_only"),
        CheckConstraint(
            "(market = 'IN' AND currency = 'INR') OR (market = 'US' AND currency = 'USD')",
            name="market_currency_match",
        ),
        CheckConstraint("initial_capital > 0", name="initial_capital_positive"),
        CheckConstraint("cash_balance >= 0", name="cash_balance_non_negative"),
        CheckConstraint("reserved_cash >= 0", name="reserved_cash_non_negative"),
        CheckConstraint("reserved_cash <= cash_balance", name="reserved_le_cash"),
        CheckConstraint("simulated_fee_bps >= 0", name="fee_bps_non_negative"),
        CheckConstraint("simulated_flat_fee >= 0", name="flat_fee_non_negative"),
        CheckConstraint("simulated_slippage_bps >= 0", name="slippage_bps_non_negative"),
        CheckConstraint("reset_count >= 0", name="reset_count_non_negative"),
        UniqueConstraint("user_id", "market", name="uq_paper_accounts_user_market"),
        UniqueConstraint(
            "id",
            "user_id",
            "market",
            "currency",
            name="uq_paper_accounts_owner_market_currency",
        ),
        Index("ix_paper_accounts_user_market", "user_id", "market"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    market: Mapped[str] = mapped_column(String(8), nullable=False)
    currency: Mapped[str] = mapped_column(String(8), nullable=False)
    broker_type: Mapped[str] = mapped_column(String(16), default="PAPER", nullable=False)
    initial_capital: Mapped[Decimal] = mapped_column(
        Numeric(18, 4, asdecimal=True),
        nullable=False,
    )
    cash_balance: Mapped[Decimal] = mapped_column(
        Numeric(18, 4, asdecimal=True),
        nullable=False,
    )
    reserved_cash: Mapped[Decimal] = mapped_column(
        Numeric(18, 4, asdecimal=True),
        default=Decimal("0.0000"),
        nullable=False,
    )
    realized_pnl: Mapped[Decimal] = mapped_column(
        Numeric(18, 4, asdecimal=True),
        default=Decimal("0.0000"),
        nullable=False,
    )
    simulated_fee_bps: Mapped[Decimal] = mapped_column(
        Numeric(8, 4, asdecimal=True),
        default=Decimal("0.0000"),
        nullable=False,
    )
    simulated_flat_fee: Mapped[Decimal] = mapped_column(
        Numeric(18, 4, asdecimal=True),
        default=Decimal("0.0000"),
        nullable=False,
    )
    simulated_slippage_bps: Mapped[Decimal] = mapped_column(
        Numeric(8, 4, asdecimal=True),
        default=Decimal("5.0000"),
        nullable=False,
    )
    reset_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_reset_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    positions: Mapped[list[PaperPosition]] = relationship(
        back_populates="account",
        cascade="all, delete-orphan",
    )
    orders: Mapped[list[PaperOrder]] = relationship(
        back_populates="account",
        cascade="all, delete-orphan",
    )
    trades: Mapped[list[PaperTradeExecution]] = relationship(
        back_populates="account",
        cascade="all, delete-orphan",
    )
    ledger_entries: Mapped[list[PaperCashLedgerEntry]] = relationship(
        back_populates="account",
        cascade="all, delete-orphan",
    )
    reset_audits: Mapped[list[PaperAccountResetAudit]] = relationship(
        back_populates="account",
        cascade="all, delete-orphan",
    )


class PaperPosition(UUIDMixin, TimestampMixin, Base):
    """Long-only equity holding with DB-enforced tenant, market, currency, and quantity checks."""

    __tablename__ = "paper_positions"
    __table_args__ = (
        CheckConstraint("market IN ('IN', 'US')", name="market_valid"),
        CheckConstraint("currency IN ('INR', 'USD')", name="currency_valid"),
        CheckConstraint("quantity >= 0", name="quantity_non_negative"),
        CheckConstraint("reserved_quantity >= 0", name="reserved_qty_non_negative"),
        CheckConstraint("reserved_quantity <= quantity", name="reserved_qty_le_quantity"),
        CheckConstraint("avg_cost_price >= 0", name="avg_cost_non_negative"),
        ForeignKeyConstraint(
            ["account_id", "user_id", "market", "currency"],
            [
                "paper_trading_accounts.id",
                "paper_trading_accounts.user_id",
                "paper_trading_accounts.market",
                "paper_trading_accounts.currency",
            ],
            ondelete="CASCADE",
            name="fk_paper_positions_account_owner_market_currency",
        ),
        ForeignKeyConstraint(
            ["instrument_id", "market", "currency"],
            ["instruments.id", "instruments.market", "instruments.currency"],
            ondelete="CASCADE",
            name="fk_paper_positions_instrument_market_currency",
        ),
        UniqueConstraint(
            "account_id",
            "instrument_id",
            name="uq_paper_positions_account_instrument",
        ),
        Index("ix_paper_positions_user_account", "user_id", "account_id"),
    )

    account_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), index=True, nullable=False)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), index=True, nullable=False)
    instrument_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), index=True, nullable=False)
    market: Mapped[str] = mapped_column(String(8), nullable=False)
    currency: Mapped[str] = mapped_column(String(8), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(18, 6, asdecimal=True), nullable=False)
    reserved_quantity: Mapped[Decimal] = mapped_column(
        Numeric(18, 6, asdecimal=True),
        default=Decimal("0.000000"),
        nullable=False,
    )
    avg_cost_price: Mapped[Decimal] = mapped_column(
        Numeric(18, 4, asdecimal=True),
        nullable=False,
    )

    account: Mapped[PaperTradingAccount] = relationship(back_populates="positions")
    instrument: Mapped[Instrument] = relationship(lazy="selectin", viewonly=True)


class PaperOrder(UUIDMixin, TimestampMixin, Base):
    """Simulated long-only equity order (Market or Limit) with idempotency and audit provenance."""

    __tablename__ = "paper_orders"
    __table_args__ = (
        CheckConstraint("market IN ('IN', 'US')", name="market_valid"),
        CheckConstraint("currency IN ('INR', 'USD')", name="currency_valid"),
        CheckConstraint("side IN ('BUY', 'SELL')", name="side_valid"),
        CheckConstraint("order_type IN ('MARKET', 'LIMIT')", name="order_type_valid"),
        CheckConstraint(
            "status IN ('PENDING', 'FILLED', 'CANCELLED', 'REJECTED')",
            name="status_valid",
        ),
        CheckConstraint("quantity > 0", name="quantity_positive"),
        CheckConstraint(
            "filled_quantity >= 0 AND filled_quantity <= quantity",
            name="filled_bounds",
        ),
        CheckConstraint(
            "(order_type = 'MARKET' AND limit_price IS NULL) "
            "OR (order_type = 'LIMIT' AND limit_price IS NOT NULL AND limit_price > 0)",
            name="limit_price_valid",
        ),
        CheckConstraint("reserved_cash_amount >= 0", name="reserved_cash_non_negative"),
        ForeignKeyConstraint(
            ["account_id", "user_id", "market", "currency"],
            [
                "paper_trading_accounts.id",
                "paper_trading_accounts.user_id",
                "paper_trading_accounts.market",
                "paper_trading_accounts.currency",
            ],
            ondelete="CASCADE",
            name="fk_paper_orders_account_owner_market_currency",
        ),
        ForeignKeyConstraint(
            ["instrument_id", "market", "currency"],
            ["instruments.id", "instruments.market", "instruments.currency"],
            ondelete="CASCADE",
            name="fk_paper_orders_instrument_market_currency",
        ),
        UniqueConstraint("account_id", "client_order_id", name="uq_paper_orders_idempotency"),
        Index("ix_paper_orders_account_status_created", "account_id", "status", "created_at"),
    )

    account_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), index=True, nullable=False)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), index=True, nullable=False)
    instrument_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), index=True, nullable=False)
    market: Mapped[str] = mapped_column(String(8), nullable=False)
    currency: Mapped[str] = mapped_column(String(8), nullable=False)
    client_order_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    side: Mapped[str] = mapped_column(String(8), nullable=False)
    order_type: Mapped[str] = mapped_column(String(16), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(18, 6, asdecimal=True), nullable=False)
    filled_quantity: Mapped[Decimal] = mapped_column(
        Numeric(18, 6, asdecimal=True),
        default=Decimal("0.000000"),
        nullable=False,
    )
    limit_price: Mapped[Decimal | None] = mapped_column(
        Numeric(18, 4, asdecimal=True),
        nullable=True,
    )
    reserved_cash_amount: Mapped[Decimal] = mapped_column(
        Numeric(18, 4, asdecimal=True),
        default=Decimal("0.0000"),
        nullable=False,
    )
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    rejection_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    reference_price: Mapped[Decimal | None] = mapped_column(
        Numeric(18, 4, asdecimal=True),
        nullable=True,
    )
    reference_as_of: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    price_source: Mapped[str | None] = mapped_column(String(64), nullable=True)
    is_sample_price: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    executed_price: Mapped[Decimal | None] = mapped_column(
        Numeric(18, 4, asdecimal=True),
        nullable=True,
    )
    executed_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    broker_order_ref: Mapped[str | None] = mapped_column(String(64), nullable=True)

    account: Mapped[PaperTradingAccount] = relationship(back_populates="orders")
    instrument: Mapped[Instrument] = relationship(lazy="selectin", viewonly=True)
    execution: Mapped[PaperTradeExecution | None] = relationship(
        back_populates="order",
        uselist=False,
        lazy="selectin",
    )


class PaperTradeExecution(UUIDMixin, Base):
    """Immutable simulated trade execution fill (1:1 per filled order prevents duplicate fills)."""

    __tablename__ = "paper_trade_executions"
    __table_args__ = (
        CheckConstraint("market IN ('IN', 'US')", name="market_valid"),
        CheckConstraint("currency IN ('INR', 'USD')", name="currency_valid"),
        CheckConstraint("side IN ('BUY', 'SELL')", name="side_valid"),
        CheckConstraint("executed_qty > 0", name="executed_qty_positive"),
        CheckConstraint("reference_price > 0 AND executed_price > 0", name="prices_positive"),
        CheckConstraint("gross_amount > 0 AND simulated_fee >= 0", name="amounts_valid"),
        ForeignKeyConstraint(
            ["account_id", "user_id", "market", "currency"],
            [
                "paper_trading_accounts.id",
                "paper_trading_accounts.user_id",
                "paper_trading_accounts.market",
                "paper_trading_accounts.currency",
            ],
            ondelete="CASCADE",
            name="fk_paper_trades_account_owner_market_currency",
        ),
        ForeignKeyConstraint(
            ["instrument_id", "market", "currency"],
            ["instruments.id", "instruments.market", "instruments.currency"],
            ondelete="CASCADE",
            name="fk_paper_trades_instrument_market_currency",
        ),
        UniqueConstraint("order_id", name="uq_paper_trades_single_fill_per_order"),
        Index("ix_paper_trades_account_executed", "account_id", "executed_at"),
    )

    order_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("paper_orders.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    account_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), index=True, nullable=False)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), index=True, nullable=False)
    instrument_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), index=True, nullable=False)
    market: Mapped[str] = mapped_column(String(8), nullable=False)
    currency: Mapped[str] = mapped_column(String(8), nullable=False)
    side: Mapped[str] = mapped_column(String(8), nullable=False)
    executed_qty: Mapped[Decimal] = mapped_column(Numeric(18, 6, asdecimal=True), nullable=False)
    reference_price: Mapped[Decimal] = mapped_column(Numeric(18, 4, asdecimal=True), nullable=False)
    simulated_slippage_total: Mapped[Decimal] = mapped_column(
        Numeric(18, 4, asdecimal=True),
        default=Decimal("0.0000"),
        nullable=False,
    )
    executed_price: Mapped[Decimal] = mapped_column(Numeric(18, 4, asdecimal=True), nullable=False)
    gross_amount: Mapped[Decimal] = mapped_column(Numeric(18, 4, asdecimal=True), nullable=False)
    simulated_fee: Mapped[Decimal] = mapped_column(Numeric(18, 4, asdecimal=True), nullable=False)
    net_amount: Mapped[Decimal] = mapped_column(Numeric(18, 4, asdecimal=True), nullable=False)
    simulated_realized_pnl: Mapped[Decimal | None] = mapped_column(
        Numeric(18, 4, asdecimal=True),
        nullable=True,
    )
    price_source: Mapped[str] = mapped_column(String(64), nullable=False)
    is_sample_price: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    executed_at: Mapped[datetime] = mapped_column(
        UTCDateTime(),
        server_default=func.now(),
        default=lambda: datetime.now(UTC),
        index=True,
        nullable=False,
    )

    order: Mapped[PaperOrder] = relationship(back_populates="execution", viewonly=True)
    account: Mapped[PaperTradingAccount] = relationship(back_populates="trades")
    instrument: Mapped[Instrument] = relationship(lazy="selectin", viewonly=True)


class PaperCashLedgerEntry(UUIDMixin, Base):
    """Append-only immutable financial ledger enabling exact cash reconciliation."""

    __tablename__ = "paper_cash_ledger_entries"
    __table_args__ = (
        CheckConstraint("market IN ('IN', 'US')", name="market_valid"),
        CheckConstraint("currency IN ('INR', 'USD')", name="currency_valid"),
        CheckConstraint(
            "entry_type IN ("
            "'INITIAL_DEPOSIT', 'BUY_DEBIT', 'SELL_CREDIT', "
            "'SIMULATED_FEE_DEBIT', 'RESET_ADJUSTMENT')",
            name="entry_type_valid",
        ),
        CheckConstraint("balance_after >= 0", name="balance_after_non_negative"),
        ForeignKeyConstraint(
            ["account_id", "user_id", "market", "currency"],
            [
                "paper_trading_accounts.id",
                "paper_trading_accounts.user_id",
                "paper_trading_accounts.market",
                "paper_trading_accounts.currency",
            ],
            ondelete="CASCADE",
            name="fk_paper_ledger_account_owner_market_currency",
        ),
        Index("ix_paper_ledger_account_created", "account_id", "created_at"),
    )

    account_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), index=True, nullable=False)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), index=True, nullable=False)
    market: Mapped[str] = mapped_column(String(8), nullable=False)
    currency: Mapped[str] = mapped_column(String(8), nullable=False)
    reset_generation: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    entry_type: Mapped[str] = mapped_column(String(32), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 4, asdecimal=True), nullable=False)
    balance_after: Mapped[Decimal] = mapped_column(Numeric(18, 4, asdecimal=True), nullable=False)
    reference_order_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    note: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        UTCDateTime(),
        server_default=func.now(),
        default=lambda: datetime.now(UTC),
        index=True,
        nullable=False,
    )

    account: Mapped[PaperTradingAccount] = relationship(back_populates="ledger_entries")


class PaperAccountResetAudit(UUIDMixin, Base):
    """Immutable audit record preserved whenever a user resets a paper trading account."""

    __tablename__ = "paper_account_reset_audits"
    __table_args__ = (
        CheckConstraint("market IN ('IN', 'US')", name="market_valid"),
        CheckConstraint("currency IN ('INR', 'USD')", name="currency_valid"),
        ForeignKeyConstraint(
            ["account_id", "user_id", "market", "currency"],
            [
                "paper_trading_accounts.id",
                "paper_trading_accounts.user_id",
                "paper_trading_accounts.market",
                "paper_trading_accounts.currency",
            ],
            ondelete="CASCADE",
            name="fk_paper_reset_audit_account_owner_market_currency",
        ),
        Index("ix_paper_reset_audit_account_reset_at", "account_id", "reset_at"),
    )

    account_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), index=True, nullable=False)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), index=True, nullable=False)
    market: Mapped[str] = mapped_column(String(8), nullable=False)
    currency: Mapped[str] = mapped_column(String(8), nullable=False)
    reset_generation: Mapped[int] = mapped_column(Integer, nullable=False)
    previous_initial_capital: Mapped[Decimal] = mapped_column(
        Numeric(18, 4, asdecimal=True),
        nullable=False,
    )
    new_initial_capital: Mapped[Decimal] = mapped_column(
        Numeric(18, 4, asdecimal=True),
        nullable=False,
    )
    previous_cash_balance: Mapped[Decimal] = mapped_column(
        Numeric(18, 4, asdecimal=True),
        nullable=False,
    )
    previous_realized_pnl: Mapped[Decimal] = mapped_column(
        Numeric(18, 4, asdecimal=True),
        nullable=False,
    )
    cleared_positions_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    cleared_orders_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    cleared_trades_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    reset_at: Mapped[datetime] = mapped_column(
        UTCDateTime(),
        server_default=func.now(),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )

    account: Mapped[PaperTradingAccount] = relationship(back_populates="reset_audits")
