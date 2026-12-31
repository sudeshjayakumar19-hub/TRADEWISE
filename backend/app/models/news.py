from __future__ import annotations

import uuid
from datetime import UTC, date, datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.base import TimestampMixin, UTCDateTime, UUIDMixin


class NewsArticle(UUIDMixin, TimestampMixin, Base):
    """Attributed, deduplicated market news or official exchange announcement record."""

    __tablename__ = "news_articles"
    __table_args__ = (
        CheckConstraint("market IN ('IN', 'US', 'GLOBAL')", name="news_article_market_valid"),
        CheckConstraint(
            "category IN ('TOP_STORIES', 'EARNINGS', 'EXCHANGE_FILING', "
            "'MACRO', 'SECTOR', 'CORPORATE_ACTION')",
            name="news_article_category_valid",
        ),
        CheckConstraint(
            "redistribution_scope IN "
            "('SAMPLE_ONLY', 'PERSONAL_ONLY', 'PUBLIC_DOMAIN', 'COMMERCIAL_DISPLAY')",
            name="news_article_scope_valid",
        ),
        UniqueConstraint("provider_key", "external_id", name="uq_news_articles_provider_ext_id"),
        Index("ix_news_articles_market_pub", "market", "published_at"),
        Index("ix_news_articles_sample_pub", "is_sample", "published_at"),
    )

    provider_key: Mapped[str] = mapped_column(String(48), nullable=False)
    external_id: Mapped[str] = mapped_column(String(160), nullable=False)
    headline: Mapped[str] = mapped_column(String(360), nullable=False)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    publisher: Mapped[str] = mapped_column(String(120), nullable=False)
    source_url: Mapped[str] = mapped_column(String(500), nullable=False)
    published_at: Mapped[datetime] = mapped_column(UTCDateTime(), index=True, nullable=False)
    fetched_at: Mapped[datetime] = mapped_column(
        UTCDateTime(),
        server_default=func.now(),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )
    market: Mapped[str] = mapped_column(String(16), nullable=False)
    category: Mapped[str] = mapped_column(String(32), nullable=False)
    is_official_filing: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_sample: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    redistribution_scope: Mapped[str] = mapped_column(
        String(32),
        default="SAMPLE_ONLY",
        nullable=False,
    )
    provenance_source: Mapped[str] = mapped_column(String(96), nullable=False)
    related_symbols_csv: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    relevance_note: Mapped[str | None] = mapped_column(String(320), nullable=True)


class CorporateEvent(UUIDMixin, TimestampMixin, Base):
    """Structured earnings, dividends, splits, bonuses, AGMs and board meetings."""

    __tablename__ = "corporate_events"
    __table_args__ = (
        CheckConstraint("market IN ('IN', 'US')", name="corp_event_market_valid"),
        CheckConstraint(
            "event_type IN ('EARNINGS', 'DIVIDEND', 'SPLIT', 'BONUS', 'AGM', 'BOARD_MEETING')",
            name="corp_event_type_valid",
        ),
        UniqueConstraint(
            "source",
            "symbol",
            "event_type",
            "event_date",
            "is_sample",
            name="uq_corporate_events_dedup",
        ),
        Index("ix_corporate_events_market_date", "market", "event_date"),
        Index("ix_corporate_events_symbol_date", "symbol", "event_date"),
    )

    instrument_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("instruments.id", ondelete="SET NULL"),
        nullable=True,
    )
    symbol: Mapped[str] = mapped_column(String(32), nullable=False)
    exchange: Mapped[str] = mapped_column(String(16), nullable=False)
    market: Mapped[str] = mapped_column(String(8), nullable=False)
    event_type: Mapped[str] = mapped_column(String(24), nullable=False)
    event_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    details: Mapped[str | None] = mapped_column(Text, nullable=True)
    source: Mapped[str] = mapped_column(String(96), nullable=False)
    source_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    is_sample: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    fetched_at: Mapped[datetime] = mapped_column(
        UTCDateTime(),
        server_default=func.now(),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )


class MacroEconomicEvent(UUIDMixin, TimestampMixin, Base):
    """Macroeconomic calendar releases: RBI MPC, US FOMC, CPI, Employment, GDP."""

    __tablename__ = "macro_economic_events"
    __table_args__ = (
        CheckConstraint("region IN ('IN', 'US', 'GLOBAL')", name="macro_event_region_valid"),
        CheckConstraint(
            "category IN ('CENTRAL_BANK', 'INFLATION', 'EMPLOYMENT', 'GDP', 'POLICY')",
            name="macro_event_category_valid",
        ),
        CheckConstraint(
            "importance IN ('HIGH', 'MEDIUM', 'LOW')",
            name="macro_event_importance_valid",
        ),
        UniqueConstraint(
            "source",
            "region",
            "event_name",
            "scheduled_at",
            "is_sample",
            name="uq_macro_events_dedup",
        ),
        Index("ix_macro_events_region_sched", "region", "scheduled_at"),
    )

    region: Mapped[str] = mapped_column(String(16), nullable=False)
    event_name: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(String(24), nullable=False)
    scheduled_at: Mapped[datetime] = mapped_column(UTCDateTime(), index=True, nullable=False)
    importance: Mapped[str] = mapped_column(String(16), default="HIGH", nullable=False)
    previous_value: Mapped[str | None] = mapped_column(String(64), nullable=True)
    consensus_value: Mapped[str | None] = mapped_column(String(64), nullable=True)
    actual_value: Mapped[str | None] = mapped_column(String(64), nullable=True)
    source: Mapped[str] = mapped_column(String(96), nullable=False)
    source_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    is_sample: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    fetched_at: Mapped[datetime] = mapped_column(
        UTCDateTime(),
        server_default=func.now(),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )


class NewsRefreshLog(UUIDMixin, Base):
    """Audit log of scheduled and owner-triggered news & events refresh cycles."""

    __tablename__ = "news_refresh_logs"
    __table_args__ = (
        CheckConstraint("status IN ('COMPLETED', 'PARTIAL', 'FAILED')", name="news_refresh_status"),
        Index("ix_news_refresh_logs_refreshed", "refreshed_at"),
    )

    provider_key: Mapped[str] = mapped_column(String(48), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    articles_ingested: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    events_ingested: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_message: Mapped[str | None] = mapped_column(String(300), nullable=True)
    refreshed_at: Mapped[datetime] = mapped_column(
        UTCDateTime(),
        server_default=func.now(),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )
