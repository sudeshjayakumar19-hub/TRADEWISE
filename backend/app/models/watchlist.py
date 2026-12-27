from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, UTCDateTime, UUIDMixin
from app.models.market import Instrument


class Watchlist(UUIDMixin, TimestampMixin, Base):
    """User-owned, market-isolated stock watchlist."""

    __tablename__ = "watchlists"
    __table_args__ = (
        CheckConstraint("market IN ('IN', 'US')", name="market_valid"),
        CheckConstraint("currency IN ('INR', 'USD')", name="currency_valid"),
        CheckConstraint(
            "(market = 'IN' AND currency = 'INR') OR (market = 'US' AND currency = 'USD')",
            name="market_currency_match",
        ),
        UniqueConstraint("id", "user_id", "market", name="uq_watchlists_id_user_market"),
        UniqueConstraint("user_id", "market", "name", name="uq_watchlists_user_market_name"),
        Index("ix_watchlists_user_market", "user_id", "market"),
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
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    items: Mapped[list[WatchlistItem]] = relationship(
        back_populates="watchlist",
        cascade="all, delete-orphan",
        order_by="WatchlistItem.position_order.asc(), WatchlistItem.created_at.asc()",
        lazy="selectin",
    )


class WatchlistItem(UUIDMixin, Base):
    """Watchlist membership item with DB-enforced tenant and market/currency consistency."""

    __tablename__ = "watchlist_items"
    __table_args__ = (
        CheckConstraint("market IN ('IN', 'US')", name="market_valid"),
        CheckConstraint("currency IN ('INR', 'USD')", name="currency_valid"),
        CheckConstraint(
            "(market = 'IN' AND currency = 'INR') OR (market = 'US' AND currency = 'USD')",
            name="market_currency_match",
        ),
        ForeignKeyConstraint(
            ["watchlist_id", "user_id", "market"],
            ["watchlists.id", "watchlists.user_id", "watchlists.market"],
            ondelete="CASCADE",
            name="fk_watchlist_items_watchlist_owner_market",
        ),
        ForeignKeyConstraint(
            ["instrument_id", "market", "currency"],
            ["instruments.id", "instruments.market", "instruments.currency"],
            ondelete="CASCADE",
            name="fk_watchlist_items_instrument_market_currency",
        ),
        UniqueConstraint("watchlist_id", "instrument_id", name="uq_watchlist_items_unique"),
        Index("ix_watchlist_items_user_watchlist", "user_id", "watchlist_id"),
    )

    watchlist_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), index=True, nullable=False)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), index=True, nullable=False)
    instrument_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), index=True, nullable=False)
    market: Mapped[str] = mapped_column(String(8), nullable=False)
    currency: Mapped[str] = mapped_column(String(8), nullable=False)
    position_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        UTCDateTime(),
        server_default=func.now(),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )

    watchlist: Mapped[Watchlist] = relationship(back_populates="items")
    instrument: Mapped[Instrument] = relationship(lazy="selectin", viewonly=True)
