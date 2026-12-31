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


class AIResearchSession(UUIDMixin, TimestampMixin, Base):
    """User-isolated interactive AI Research Studio & Copilot conversation session."""

    __tablename__ = "ai_research_sessions"
    __table_args__ = (
        CheckConstraint(
            "context_market IS NULL OR context_market IN ('IN', 'US')",
            name="ai_session_market_valid",
        ),
        Index("ix_ai_sessions_user_updated", "user_id", "last_message_at"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    context_symbol: Mapped[str | None] = mapped_column(String(32), nullable=True)
    context_market: Mapped[str | None] = mapped_column(String(8), nullable=True)
    provider_name: Mapped[str] = mapped_column(String(48), default="deterministic", nullable=False)
    model_name: Mapped[str] = mapped_column(
        String(80), default="tradewise-grounded-v1", nullable=False
    )
    last_message_at: Mapped[datetime] = mapped_column(
        UTCDateTime(),
        server_default=func.now(),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )


class AIResearchMessage(UUIDMixin, TimestampMixin, Base):
    """Individual user or assistant turn in a grounded AI research session."""

    __tablename__ = "ai_research_messages"
    __table_args__ = (
        CheckConstraint("role IN ('USER', 'ASSISTANT')", name="ai_msg_role_valid"),
        Index("ix_ai_messages_session_created", "session_id", "created_at"),
    )

    session_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("ai_research_sessions.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    citations_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    data_mode: Mapped[str] = mapped_column(String(32), default="SAMPLE", nullable=False)
    prompt_sanitized: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class AISavedBrief(UUIDMixin, TimestampMixin, Base):
    """User-saved grounded AI research brief with optional export link to Trading Journal."""

    __tablename__ = "ai_saved_briefs"
    __table_args__ = (
        CheckConstraint(
            "brief_type IN ('STOCK_ANALYSIS', 'PEER_COMPARE', 'MARKET_INTEL', "
            "'STRATEGY_COMPARE', 'PERSONAL_COACH')",
            name="ai_brief_type_valid",
        ),
        CheckConstraint("market IN ('IN', 'US')", name="ai_brief_market_valid"),
        Index("ix_ai_briefs_user_created", "user_id", "created_at"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    brief_type: Mapped[str] = mapped_column(String(32), nullable=False)
    market: Mapped[str] = mapped_column(String(8), nullable=False)
    symbol: Mapped[str | None] = mapped_column(String(32), nullable=True)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    payload_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    exported_journal_entry_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("journal_entries.id", ondelete="SET NULL"),
        nullable=True,
    )


class AIUsageQuota(UUIDMixin, TimestampMixin, Base):
    """Per-user daily request counter enforcing fair AI Research Studio usage caps."""

    __tablename__ = "ai_usage_quotas"
    __table_args__ = (
        UniqueConstraint("user_id", "usage_date", name="uq_ai_usage_quota_user_date"),
        CheckConstraint("request_count >= 0", name="ai_quota_non_neg"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    usage_date: Mapped[date] = mapped_column(Date, nullable=False)
    request_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
