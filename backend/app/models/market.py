from __future__ import annotations

import uuid
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    ForeignKey,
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


class Instrument(UUIDMixin, TimestampMixin, Base):
    """Tradable or tracked equity/index instrument strictly scoped to a market and currency."""

    __tablename__ = "instruments"
    __table_args__ = (
        CheckConstraint("market IN ('IN', 'US')", name="market_valid"),
        CheckConstraint("currency IN ('INR', 'USD')", name="currency_valid"),
        CheckConstraint("exchange IN ('NSE', 'BSE', 'NYSE', 'NASDAQ')", name="exchange_valid"),
        CheckConstraint("asset_class IN ('EQUITY', 'INDEX', 'ETF')", name="asset_class_valid"),
        CheckConstraint(
            "(market = 'IN' AND currency = 'INR' AND exchange IN ('NSE', 'BSE')) "
            "OR (market = 'US' AND currency = 'USD' AND exchange IN ('NYSE', 'NASDAQ'))",
            name="market_currency_exchange_match",
        ),
        CheckConstraint("tick_size > 0", name="tick_size_positive"),
        CheckConstraint("lot_size >= 1", name="lot_size_positive"),
        UniqueConstraint("exchange", "symbol", name="uq_instruments_exchange_symbol"),
        UniqueConstraint("id", "market", "currency", name="uq_instruments_id_market_currency"),
        Index("ix_instruments_market_exchange", "market", "exchange"),
    )

    symbol: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    exchange: Mapped[str] = mapped_column(String(16), index=True, nullable=False)
    market: Mapped[str] = mapped_column(String(8), index=True, nullable=False)
    currency: Mapped[str] = mapped_column(String(8), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    isin: Mapped[str | None] = mapped_column(String(16), index=True, nullable=True)
    asset_class: Mapped[str] = mapped_column(String(16), default="EQUITY", nullable=False)
    sector: Mapped[str | None] = mapped_column(String(80), nullable=True)
    tick_size: Mapped[Decimal] = mapped_column(
        Numeric(18, 4, asdecimal=True),
        default=Decimal("0.0500"),
        nullable=False,
    )
    lot_size: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    candles: Mapped[list[MarketCandle]] = relationship(
        back_populates="instrument",
        cascade="all, delete-orphan",
    )


class MarketCandle(Base):
    """Historical OHLCV bar with mandatory provenance flag (is_sample) and OHLC invariants."""

    __tablename__ = "market_candles"
    __table_args__ = (
        CheckConstraint(
            "interval IN ('1m', '5m', '15m', '1h', '1d', '1w', '1mo')",
            name="interval_valid",
        ),
        CheckConstraint("open > 0 AND high > 0 AND low > 0 AND close > 0", name="prices_positive"),
        CheckConstraint(
            "high >= low AND high >= open AND high >= close AND low <= open AND low <= close",
            name="ohlc_bounds_valid",
        ),
        CheckConstraint("volume >= 0", name="volume_non_negative"),
        UniqueConstraint(
            "instrument_id",
            "interval",
            "timestamp",
            "is_sample",
            "data_source",
            name="uq_market_candles_series_point",
        ),
        Index(
            "ix_market_candles_lookup",
            "instrument_id",
            "interval",
            "is_sample",
            "timestamp",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    instrument_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("instruments.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    interval: Mapped[str] = mapped_column(String(16), default="1d", nullable=False)
    timestamp: Mapped[datetime] = mapped_column(UTCDateTime(), index=True, nullable=False)
    open: Mapped[Decimal] = mapped_column(Numeric(18, 4, asdecimal=True), nullable=False)
    high: Mapped[Decimal] = mapped_column(Numeric(18, 4, asdecimal=True), nullable=False)
    low: Mapped[Decimal] = mapped_column(Numeric(18, 4, asdecimal=True), nullable=False)
    close: Mapped[Decimal] = mapped_column(Numeric(18, 4, asdecimal=True), nullable=False)
    volume: Mapped[int] = mapped_column(BigInteger, nullable=False)
    data_source: Mapped[str] = mapped_column(String(64), nullable=False)
    is_sample: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    fetched_at: Mapped[datetime] = mapped_column(
        UTCDateTime(),
        server_default=func.now(),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )

    instrument: Mapped[Instrument] = relationship(back_populates="candles")
