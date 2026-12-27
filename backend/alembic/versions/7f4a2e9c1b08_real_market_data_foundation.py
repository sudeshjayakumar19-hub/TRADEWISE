"""real market data foundation tables and candle constraints

Revision ID: 7f4a2e9c1b08
Revises: 3458b7ecd5e6
Create Date: 2026-12-28 00:18:00.000000
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "7f4a2e9c1b08"
down_revision: str | Sequence[str] | None = "3458b7ecd5e6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # 1. Add optional ISIN column on instruments (useful for Indian NSE/BSE & corporate actions)
    with op.batch_alter_table("instruments", schema=None) as batch_op:
        batch_op.add_column(sa.Column("isin", sa.String(length=16), nullable=True))
        batch_op.create_index(batch_op.f("ix_instruments_isin"), ["isin"], unique=False)

    # 2. Extend market_candles for intraday intervals and data_source-aware uniqueness
    with op.batch_alter_table("market_candles", schema=None) as batch_op:
        batch_op.drop_constraint(op.f("ck_market_candles_interval_valid"), type_="check")
        batch_op.create_check_constraint(
            op.f("ck_market_candles_interval_valid"),
            "interval IN ('1m', '5m', '15m', '1h', '1d', '1w', '1mo')",
        )
        batch_op.drop_constraint("uq_market_candles_series_point", type_="unique")
        batch_op.create_unique_constraint(
            "uq_market_candles_series_point",
            ["instrument_id", "interval", "timestamp", "is_sample", "data_source"],
        )

    # 3. Provider symbol/token mappings table
    op.create_table(
        "instrument_provider_mappings",
        sa.Column("instrument_id", sa.Uuid(), nullable=False),
        sa.Column("provider_key", sa.String(length=40), nullable=False),
        sa.Column("provider_symbol", sa.String(length=64), nullable=False),
        sa.Column("provider_token", sa.String(length=80), nullable=False),
        sa.Column("exchange_segment", sa.String(length=32), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["instrument_id"], ["instruments.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_instrument_provider_mappings")),
        sa.UniqueConstraint(
            "instrument_id",
            "provider_key",
            name="uq_inst_provider_map_inst_provider",
        ),
        sa.UniqueConstraint(
            "provider_key",
            "provider_token",
            name="uq_inst_provider_map_provider_token",
        ),
    )
    op.create_index(
        op.f("ix_instrument_provider_mappings_instrument_id"),
        "instrument_provider_mappings",
        ["instrument_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_instrument_provider_mappings_provider_key"),
        "instrument_provider_mappings",
        ["provider_key"],
        unique=False,
    )
    op.create_index(
        "ix_inst_provider_map_provider_symbol",
        "instrument_provider_mappings",
        ["provider_key", "provider_symbol"],
        unique=False,
    )

    # 4. Persisted quote cache table with strict provenance
    op.create_table(
        "market_quotes_cache",
        sa.Column("instrument_id", sa.Uuid(), nullable=False),
        sa.Column("provider_key", sa.String(length=40), nullable=False),
        sa.Column("exchange", sa.String(length=16), nullable=False),
        sa.Column("currency", sa.String(length=8), nullable=False),
        sa.Column("data_mode", sa.String(length=16), nullable=False),
        sa.Column("is_sample", sa.Boolean(), nullable=False),
        sa.Column("last_price", sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column("previous_close", sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column("open_price", sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column("high_price", sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column("low_price", sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column("bid_price", sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column("ask_price", sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column("volume", sa.BigInteger(), nullable=True),
        sa.Column("delay_minutes", sa.Integer(), nullable=True),
        sa.Column("quoted_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "fetched_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("is_stale", sa.Boolean(), nullable=False),
        sa.Column("stale_reason", sa.String(length=255), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint("currency IN ('INR', 'USD')", name=op.f("ck_market_quotes_cache_quote_cache_currency_valid")),
        sa.CheckConstraint(
            "exchange IN ('NSE', 'BSE', 'NYSE', 'NASDAQ')",
            name=op.f("ck_market_quotes_cache_quote_cache_exchange_valid"),
        ),
        sa.CheckConstraint(
            "data_mode IN ('REALTIME', 'DELAYED', 'EOD', 'SAMPLE', 'UNAVAILABLE')",
            name=op.f("ck_market_quotes_cache_quote_cache_data_mode_valid"),
        ),
        sa.CheckConstraint(
            "last_price IS NULL OR last_price > 0",
            name=op.f("ck_market_quotes_cache_quote_cache_ltp_positive"),
        ),
        sa.CheckConstraint(
            "previous_close IS NULL OR previous_close > 0",
            name=op.f("ck_market_quotes_cache_quote_cache_prev_close_positive"),
        ),
        sa.CheckConstraint(
            "volume IS NULL OR volume >= 0",
            name=op.f("ck_market_quotes_cache_quote_cache_volume_non_negative"),
        ),
        sa.ForeignKeyConstraint(["instrument_id"], ["instruments.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_market_quotes_cache")),
        sa.UniqueConstraint(
            "instrument_id",
            "provider_key",
            name="uq_market_quotes_cache_inst_provider",
        ),
    )
    op.create_index(
        op.f("ix_market_quotes_cache_instrument_id"),
        "market_quotes_cache",
        ["instrument_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_market_quotes_cache_provider_key"),
        "market_quotes_cache",
        ["provider_key"],
        unique=False,
    )
    op.create_index(
        "ix_market_quotes_cache_provider_fetched",
        "market_quotes_cache",
        ["provider_key", "fetched_at"],
        unique=False,
    )

    # 5. Provider health snapshots table
    op.create_table(
        "provider_health_snapshots",
        sa.Column("provider_key", sa.String(length=40), nullable=False),
        sa.Column("market", sa.String(length=8), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("ws_state", sa.String(length=24), nullable=False),
        sa.Column("last_success_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error_message", sa.String(length=255), nullable=True),
        sa.Column("avg_latency_ms", sa.Integer(), nullable=True),
        sa.Column("error_count_1h", sa.Integer(), nullable=False),
        sa.Column("token_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "market IN ('IN', 'US')",
            name=op.f("ck_provider_health_snapshots_provider_health_market_valid"),
        ),
        sa.CheckConstraint(
            "status IN ('HEALTHY', 'DEGRADED', 'TOKEN_EXPIRED', 'CIRCUIT_OPEN', "
            "'UNCONFIGURED', 'SAMPLE_ONLY')",
            name=op.f("ck_provider_health_snapshots_provider_health_status_valid"),
        ),
        sa.CheckConstraint(
            "ws_state IN ('CONNECTED', 'CONNECTING', 'POLLING_FALLBACK', "
            "'DISCONNECTED', 'UNSUPPORTED')",
            name=op.f("ck_provider_health_snapshots_provider_health_ws_state_valid"),
        ),
        sa.CheckConstraint(
            "error_count_1h >= 0",
            name=op.f("ck_provider_health_snapshots_provider_health_error_count_non_negative"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_provider_health_snapshots")),
    )
    op.create_index(
        op.f("ix_provider_health_snapshots_provider_key"),
        "provider_health_snapshots",
        ["provider_key"],
        unique=True,
    )

    # 6. Encrypted backend OAuth token store (for daily-expiry personal/commercial feeds)
    op.create_table(
        "provider_oauth_tokens",
        sa.Column("provider_key", sa.String(length=40), nullable=False),
        sa.Column("encrypted_access_token", sa.Text(), nullable=False),
        sa.Column("encrypted_refresh_token", sa.Text(), nullable=True),
        sa.Column("token_type", sa.String(length=24), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["updated_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_provider_oauth_tokens")),
    )
    op.create_index(
        op.f("ix_provider_oauth_tokens_provider_key"),
        "provider_oauth_tokens",
        ["provider_key"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_provider_oauth_tokens_provider_key"), table_name="provider_oauth_tokens")
    op.drop_table("provider_oauth_tokens")

    op.drop_index(
        op.f("ix_provider_health_snapshots_provider_key"),
        table_name="provider_health_snapshots",
    )
    op.drop_table("provider_health_snapshots")

    op.drop_index("ix_market_quotes_cache_provider_fetched", table_name="market_quotes_cache")
    op.drop_index(op.f("ix_market_quotes_cache_provider_key"), table_name="market_quotes_cache")
    op.drop_index(op.f("ix_market_quotes_cache_instrument_id"), table_name="market_quotes_cache")
    op.drop_table("market_quotes_cache")

    op.drop_index("ix_inst_provider_map_provider_symbol", table_name="instrument_provider_mappings")
    op.drop_index(
        op.f("ix_instrument_provider_mappings_provider_key"),
        table_name="instrument_provider_mappings",
    )
    op.drop_index(
        op.f("ix_instrument_provider_mappings_instrument_id"),
        table_name="instrument_provider_mappings",
    )
    op.drop_table("instrument_provider_mappings")

    with op.batch_alter_table("market_candles", schema=None) as batch_op:
        batch_op.drop_constraint("uq_market_candles_series_point", type_="unique")
        batch_op.create_unique_constraint(
            "uq_market_candles_series_point",
            ["instrument_id", "interval", "timestamp", "is_sample"],
        )
        batch_op.drop_constraint(op.f("ck_market_candles_interval_valid"), type_="check")
        batch_op.create_check_constraint(
            op.f("ck_market_candles_interval_valid"),
            "interval IN ('1d', '1w', '1mo')",
        )

    with op.batch_alter_table("instruments", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_instruments_isin"))
        batch_op.drop_column("isin")
