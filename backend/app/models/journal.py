from __future__ import annotations

import uuid
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, UTCDateTime, UUIDMixin
from app.models.trading import PaperTradeExecution


class JournalTag(UUIDMixin, Base):
    """User-owned reusable tag for categorizing trading journal entries."""

    __tablename__ = "journal_tags"
    __table_args__ = (
        UniqueConstraint("user_id", "slug", name="uq_journal_tags_user_slug"),
        UniqueConstraint("id", "user_id", name="uq_journal_tags_id_user"),
        Index("ix_journal_tags_user_name", "user_id", "name"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(48), nullable=False)
    slug: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        UTCDateTime(),
        server_default=func.now(),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )

    entry_links: Mapped[list[JournalEntryTag]] = relationship(
        back_populates="tag",
        cascade="all, delete-orphan",
    )


class JournalEntry(UUIDMixin, TimestampMixin, Base):
    """User-owned trading journal record supporting manual entries and linked paper trades."""

    __tablename__ = "journal_entries"
    __table_args__ = (
        CheckConstraint("source_type IN ('MANUAL', 'PAPER_TRADE')", name="source_type_valid"),
        CheckConstraint("market IN ('IN', 'US')", name="market_valid"),
        CheckConstraint("currency IN ('INR', 'USD')", name="currency_valid"),
        CheckConstraint(
            "(market = 'IN' AND currency = 'INR') OR (market = 'US' AND currency = 'USD')",
            name="market_currency_match",
        ),
        CheckConstraint("direction = 'LONG'", name="direction_long_only"),
        CheckConstraint("status IN ('OPEN', 'COMPLETED')", name="status_valid"),
        CheckConstraint("entry_price > 0", name="entry_price_positive"),
        CheckConstraint("exit_price IS NULL OR exit_price > 0", name="exit_price_positive"),
        CheckConstraint("quantity > 0", name="quantity_positive"),
        CheckConstraint("stop_loss IS NULL OR stop_loss > 0", name="stop_loss_positive"),
        CheckConstraint("target_price IS NULL OR target_price > 0", name="target_price_positive"),
        CheckConstraint("fees >= 0", name="fees_non_negative"),
        CheckConstraint(
            "source_type != 'MANUAL' OR linked_trade_id IS NULL",
            name="manual_has_no_linked_trade",
        ),
        UniqueConstraint("id", "user_id", name="uq_journal_entries_id_user"),
        UniqueConstraint(
            "user_id",
            "linked_trade_id",
            name="uq_journal_entries_user_linked_trade",
        ),
        Index("ix_journal_entries_user_entry_date", "user_id", "entry_date"),
        Index("ix_journal_entries_user_market_status", "user_id", "market", "status"),
        Index("ix_journal_entries_user_strategy", "user_id", "strategy_name"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    source_type: Mapped[str] = mapped_column(String(16), default="MANUAL", nullable=False)
    linked_trade_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("paper_trade_executions.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    instrument_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("instruments.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    symbol: Mapped[str] = mapped_column(String(24), nullable=False)
    market: Mapped[str] = mapped_column(String(8), nullable=False)
    currency: Mapped[str] = mapped_column(String(8), nullable=False)
    direction: Mapped[str] = mapped_column(String(8), default="LONG", nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="OPEN", nullable=False)
    strategy_name: Mapped[str | None] = mapped_column(String(80), nullable=True)

    entry_date: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    exit_date: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)

    entry_price: Mapped[Decimal] = mapped_column(Numeric(18, 4, asdecimal=True), nullable=False)
    exit_price: Mapped[Decimal | None] = mapped_column(
        Numeric(18, 4, asdecimal=True),
        nullable=True,
    )
    quantity: Mapped[Decimal] = mapped_column(Numeric(18, 6, asdecimal=True), nullable=False)
    stop_loss: Mapped[Decimal | None] = mapped_column(
        Numeric(18, 4, asdecimal=True),
        nullable=True,
    )
    target_price: Mapped[Decimal | None] = mapped_column(
        Numeric(18, 4, asdecimal=True),
        nullable=True,
    )
    expected_rr: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 4, asdecimal=True),
        nullable=True,
    )
    fees: Mapped[Decimal] = mapped_column(
        Numeric(18, 4, asdecimal=True),
        default=Decimal("0.0000"),
        nullable=False,
    )
    actual_pnl: Mapped[Decimal | None] = mapped_column(
        Numeric(18, 4, asdecimal=True),
        nullable=True,
    )

    entry_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    exit_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    emotional_state: Mapped[str | None] = mapped_column(String(64), nullable=True)
    lessons_learned: Mapped[str | None] = mapped_column(Text, nullable=True)
    mistakes_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)

    linked_trade: Mapped[PaperTradeExecution | None] = relationship(
        lazy="selectin",
        viewonly=True,
    )
    tag_links: Mapped[list[JournalEntryTag]] = relationship(
        back_populates="entry",
        cascade="all, delete-orphan",
        lazy="selectin",
        overlaps="entry_links,tag",
    )


class JournalEntryTag(Base):
    """Many-to-many join enforcing same-owner tenant integrity between entries and tags."""

    __tablename__ = "journal_entry_tags"
    __table_args__ = (
        ForeignKeyConstraint(
            ["entry_id", "user_id"],
            ["journal_entries.id", "journal_entries.user_id"],
            ondelete="CASCADE",
            name="fk_journal_entry_tags_entry_owner",
        ),
        ForeignKeyConstraint(
            ["tag_id", "user_id"],
            ["journal_tags.id", "journal_tags.user_id"],
            ondelete="CASCADE",
            name="fk_journal_entry_tags_tag_owner",
        ),
        Index("ix_journal_entry_tags_user_tag", "user_id", "tag_id"),
    )

    entry_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    tag_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), index=True, nullable=False)

    entry: Mapped[JournalEntry] = relationship(
        back_populates="tag_links",
        overlaps="entry_links,tag",
    )
    tag: Mapped[JournalTag] = relationship(
        back_populates="entry_links",
        lazy="selectin",
        overlaps="entry,tag_links",
    )
