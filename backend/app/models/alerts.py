from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.base import TimestampMixin, UTCDateTime, UUIDMixin


class UserAlertRule(UUIDMixin, TimestampMixin, Base):
    """User-isolated smart alert rule across price, indicators, watchlists, portfolio & events."""

    __tablename__ = "user_alert_rules"
    __table_args__ = (
        CheckConstraint("market IN ('IN', 'US')", name="alert_rule_market_valid"),
        CheckConstraint(
            "rule_type IN ('PRICE_ABOVE', 'PRICE_BELOW', 'PCT_CHANGE', 'VOLUME_SPIKE', "
            "'INDICATOR_RSI_ABOVE', 'INDICATOR_RSI_BELOW', 'INDICATOR_MA_CROSS', "
            "'WATCHLIST_MOVE', 'PORTFOLIO_DRAWDOWN', 'EARNINGS_EVENT', "
            "'MARKET_NEWS', 'PROVIDER_TOKEN_EXPIRY')",
            name="alert_rule_type_valid",
        ),
        CheckConstraint("cooldown_minutes >= 1 AND cooldown_minutes <= 10080", name="alert_cd"),
        Index("ix_user_alert_rules_user_active", "user_id", "is_active"),
        Index("ix_user_alert_rules_user_market", "user_id", "market"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    market: Mapped[str] = mapped_column(String(8), nullable=False)
    symbol: Mapped[str | None] = mapped_column(String(32), nullable=True)
    rule_type: Mapped[str] = mapped_column(String(32), nullable=False)
    threshold_value: Mapped[Decimal | None] = mapped_column(
        Numeric(18, 4, asdecimal=True),
        nullable=True,
    )
    secondary_param: Mapped[str | None] = mapped_column(String(64), nullable=True)
    cooldown_minutes: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notify_in_app: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notify_push: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    last_triggered_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    trigger_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    notes: Mapped[str | None] = mapped_column(String(240), nullable=True)


class UserNotification(UUIDMixin, TimestampMixin, Base):
    """User-isolated notification delivery history with deduplication and provenance."""

    __tablename__ = "user_notifications"
    __table_args__ = (
        CheckConstraint(
            "category IN ('PRICE_ALERT', 'INDICATOR_ALERT', 'WATCHLIST', 'PORTFOLIO', "
            "'EVENT', 'NEWS', 'SYSTEM_PROVIDER')",
            name="notif_category_valid",
        ),
        CheckConstraint("severity IN ('INFO', 'WARNING', 'HIGH')", name="notif_severity_valid"),
        Index("ix_user_notifications_user_read", "user_id", "is_read", "created_at"),
        Index("ix_user_notifications_user_dedup", "user_id", "dedup_key"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    alert_rule_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("user_alert_rules.id", ondelete="SET NULL"),
        nullable=True,
    )
    category: Mapped[str] = mapped_column(String(24), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), default="INFO", nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    action_url: Mapped[str | None] = mapped_column(String(240), nullable=True)
    dedup_key: Mapped[str] = mapped_column(String(160), nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    read_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    delivered_push: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    provenance_label: Mapped[str] = mapped_column(String(48), default="SAMPLE", nullable=False)


class UserNotificationPreference(UUIDMixin, TimestampMixin, Base):
    """Per-user quiet hours, channel controls and hourly notification rate caps."""

    __tablename__ = "user_notification_preferences"
    __table_args__ = (
        UniqueConstraint("user_id", name="uq_user_notif_prefs_user"),
        CheckConstraint(
            "quiet_start_hour_utc >= 0 AND quiet_start_hour_utc <= 23",
            name="notif_pref_qstart",
        ),
        CheckConstraint(
            "quiet_end_hour_utc >= 0 AND quiet_end_hour_utc <= 23",
            name="notif_pref_qend",
        ),
        CheckConstraint(
            "max_notifications_per_hour >= 1 AND max_notifications_per_hour <= 100",
            name="notif_pref_rate",
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    in_app_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    push_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    quiet_hours_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    quiet_start_hour_utc: Mapped[int] = mapped_column(Integer, default=22, nullable=False)
    quiet_end_hour_utc: Mapped[int] = mapped_column(Integer, default=6, nullable=False)
    max_notifications_per_hour: Mapped[int] = mapped_column(Integer, default=20, nullable=False)


class UserPushSubscription(UUIDMixin, TimestampMixin, Base):
    """Opt-in Web Push subscription storing encrypted auth secrets."""

    __tablename__ = "user_push_subscriptions"
    __table_args__ = (
        UniqueConstraint("user_id", "endpoint", name="uq_user_push_sub_endpoint"),
        Index("ix_user_push_subs_user_active", "user_id", "is_active"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    endpoint: Mapped[str] = mapped_column(String(500), nullable=False)
    p256dh_key: Mapped[str] = mapped_column(String(255), nullable=False)
    auth_secret_encrypted: Mapped[str] = mapped_column(Text, nullable=False)
    user_agent: Mapped[str | None] = mapped_column(String(200), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
