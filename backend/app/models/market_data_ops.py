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
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.base import TimestampMixin, UTCDateTime, UUIDMixin


class InstrumentProviderMapping(UUIDMixin, TimestampMixin, Base):
    """Maps an internal TRADEWISE instrument UUID to a provider's native symbol/token."""

    __tablename__ = "instrument_provider_mappings"
    __table_args__ = (
        UniqueConstraint(
            "instrument_id",
            "provider_key",
            name="uq_inst_provider_map_inst_provider",
        ),
        UniqueConstraint(
            "provider_key",
            "provider_token",
            name="uq_inst_provider_map_provider_token",
        ),
        Index("ix_inst_provider_map_provider_symbol", "provider_key", "provider_symbol"),
    )

    instrument_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("instruments.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    provider_key: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    provider_symbol: Mapped[str] = mapped_column(String(64), nullable=False)
    provider_token: Mapped[str] = mapped_column(String(80), nullable=False)
    exchange_segment: Mapped[str] = mapped_column(String(32), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class MarketQuoteCache(UUIDMixin, Base):
    """Latest verified quote snapshot persisted per (instrument, provider) with provenance."""

    __tablename__ = "market_quotes_cache"
    __table_args__ = (
        CheckConstraint("currency IN ('INR', 'USD')", name="quote_cache_currency_valid"),
        CheckConstraint(
            "exchange IN ('NSE', 'BSE', 'NYSE', 'NASDAQ')",
            name="quote_cache_exchange_valid",
        ),
        CheckConstraint(
            "data_mode IN ('REALTIME', 'DELAYED', 'EOD', 'SAMPLE', 'UNAVAILABLE')",
            name="quote_cache_data_mode_valid",
        ),
        CheckConstraint("last_price IS NULL OR last_price > 0", name="quote_cache_ltp_positive"),
        CheckConstraint(
            "previous_close IS NULL OR previous_close > 0",
            name="quote_cache_prev_close_positive",
        ),
        CheckConstraint("volume IS NULL OR volume >= 0", name="quote_cache_volume_non_negative"),
        UniqueConstraint(
            "instrument_id",
            "provider_key",
            name="uq_market_quotes_cache_inst_provider",
        ),
        Index("ix_market_quotes_cache_provider_fetched", "provider_key", "fetched_at"),
    )

    instrument_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("instruments.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    provider_key: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    exchange: Mapped[str] = mapped_column(String(16), nullable=False)
    currency: Mapped[str] = mapped_column(String(8), nullable=False)
    data_mode: Mapped[str] = mapped_column(String(16), nullable=False)
    is_sample: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    last_price: Mapped[Decimal | None] = mapped_column(
        Numeric(18, 4, asdecimal=True), nullable=True
    )
    previous_close: Mapped[Decimal | None] = mapped_column(
        Numeric(18, 4, asdecimal=True), nullable=True
    )
    open_price: Mapped[Decimal | None] = mapped_column(
        Numeric(18, 4, asdecimal=True), nullable=True
    )
    high_price: Mapped[Decimal | None] = mapped_column(
        Numeric(18, 4, asdecimal=True), nullable=True
    )
    low_price: Mapped[Decimal | None] = mapped_column(
        Numeric(18, 4, asdecimal=True), nullable=True
    )
    bid_price: Mapped[Decimal | None] = mapped_column(
        Numeric(18, 4, asdecimal=True), nullable=True
    )
    ask_price: Mapped[Decimal | None] = mapped_column(
        Numeric(18, 4, asdecimal=True), nullable=True
    )
    volume: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    delay_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    quoted_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    fetched_at: Mapped[datetime] = mapped_column(
        UTCDateTime(),
        server_default=func.now(),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )
    is_stale: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    stale_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)


class ProviderHealthSnapshot(UUIDMixin, Base):
    """Secret-free provider health, latency, WebSocket state, and token expiry monitor."""

    __tablename__ = "provider_health_snapshots"
    __table_args__ = (
        CheckConstraint("market IN ('IN', 'US')", name="provider_health_market_valid"),
        CheckConstraint(
            "status IN ('HEALTHY', 'DEGRADED', 'TOKEN_EXPIRED', 'CIRCUIT_OPEN', "
            "'UNCONFIGURED', 'SAMPLE_ONLY')",
            name="provider_health_status_valid",
        ),
        CheckConstraint(
            "ws_state IN ('CONNECTED', 'CONNECTING', 'POLLING_FALLBACK', "
            "'DISCONNECTED', 'UNSUPPORTED')",
            name="provider_health_ws_state_valid",
        ),
        CheckConstraint("error_count_1h >= 0", name="provider_health_error_count_non_negative"),
    )

    provider_key: Mapped[str] = mapped_column(String(40), unique=True, index=True, nullable=False)
    market: Mapped[str] = mapped_column(String(8), nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="UNCONFIGURED", nullable=False)
    ws_state: Mapped[str] = mapped_column(String(24), default="UNSUPPORTED", nullable=False)
    last_success_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    last_error_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    last_error_message: Mapped[str | None] = mapped_column(String(255), nullable=True)
    avg_latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    error_count_1h: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    token_expires_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime(),
        server_default=func.now(),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        nullable=False,
    )


class ProviderOAuthToken(UUIDMixin, TimestampMixin, Base):
    """Encrypted-at-rest backend OAuth token storage for daily-expiry broker feeds (M1.3+)."""

    __tablename__ = "provider_oauth_tokens"

    provider_key: Mapped[str] = mapped_column(String(40), unique=True, index=True, nullable=False)
    encrypted_access_token: Mapped[str] = mapped_column(Text, nullable=False)
    encrypted_refresh_token: Mapped[str | None] = mapped_column(Text, nullable=True)
    token_type: Mapped[str] = mapped_column(String(24), default="Bearer", nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    updated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )


class ProviderOAuthState(UUIDMixin, Base):
    """Single-use, expiring, session-bound OAuth CSRF state token (stored as SHA-256 hash)."""

    __tablename__ = "provider_oauth_states"
    __table_args__ = (
        Index("ix_provider_oauth_states_provider_user", "provider_key", "user_id"),
    )

    provider_key: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    state_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    session_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("user_sessions.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime(), index=True, nullable=False)
    consumed_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        UTCDateTime(),
        server_default=func.now(),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )


class HistoricalSyncJob(UUIDMixin, Base):
    """Persistent audit and status record of historical OHLCV synchronization runs."""

    __tablename__ = "historical_sync_jobs"
    __table_args__ = (
        CheckConstraint(
            "status IN ('RUNNING', 'COMPLETED', 'PARTIAL', 'FAILED')",
            name="sync_job_status_valid",
        ),
        CheckConstraint(
            "interval IN ('1m', '5m', '15m', '1h', '1d', '1w', '1mo')",
            name="sync_job_interval_valid",
        ),
        CheckConstraint("inserted_count >= 0", name="sync_job_inserted_non_negative"),
        CheckConstraint("updated_count >= 0", name="sync_job_updated_non_negative"),
        CheckConstraint("skipped_duplicate_count >= 0", name="sync_job_skipped_non_negative"),
        CheckConstraint("rejected_invalid_count >= 0", name="sync_job_rejected_non_negative"),
        CheckConstraint(
            "missing_trading_days_count >= 0",
            name="sync_job_missing_days_non_negative",
        ),
        Index("ix_historical_sync_jobs_provider_started", "provider_key", "started_at"),
    )

    instrument_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("instruments.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    provider_key: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    interval: Mapped[str] = mapped_column(String(8), nullable=False)
    range_code: Mapped[str] = mapped_column(String(8), nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="RUNNING", nullable=False)
    inserted_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    updated_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    skipped_duplicate_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    rejected_invalid_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    missing_trading_days_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_partial: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    error_message: Mapped[str | None] = mapped_column(String(255), nullable=True)
    triggered_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    started_at: Mapped[datetime] = mapped_column(
        UTCDateTime(),
        server_default=func.now(),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )
    completed_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
