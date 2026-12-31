"""create news and events tables

Revision ID: c3d4e5f6a7b8
Revises: b2c3d4e5f6a7
Create Date: 2026-12-31 15:00:00.000000
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c3d4e5f6a7b8"
down_revision: str | Sequence[str] | None = "b2c3d4e5f6a7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "news_articles",
        sa.Column("provider_key", sa.String(length=48), nullable=False),
        sa.Column("external_id", sa.String(length=160), nullable=False),
        sa.Column("headline", sa.String(length=360), nullable=False),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column("publisher", sa.String(length=120), nullable=False),
        sa.Column("source_url", sa.String(length=500), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "fetched_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("market", sa.String(length=16), nullable=False),
        sa.Column("category", sa.String(length=32), nullable=False),
        sa.Column("is_official_filing", sa.Boolean(), nullable=False),
        sa.Column("is_sample", sa.Boolean(), nullable=False),
        sa.Column("redistribution_scope", sa.String(length=32), nullable=False),
        sa.Column("provenance_source", sa.String(length=96), nullable=False),
        sa.Column("related_symbols_csv", sa.String(length=255), nullable=False),
        sa.Column("relevance_note", sa.String(length=320), nullable=True),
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
        sa.CheckConstraint("market IN ('IN', 'US', 'GLOBAL')", name="news_article_market_valid"),
        sa.CheckConstraint(
            "category IN ('TOP_STORIES', 'EARNINGS', 'EXCHANGE_FILING', "
            "'MACRO', 'SECTOR', 'CORPORATE_ACTION')",
            name="news_article_category_valid",
        ),
        sa.CheckConstraint(
            "redistribution_scope IN "
            "('SAMPLE_ONLY', 'PERSONAL_ONLY', 'PUBLIC_DOMAIN', 'COMMERCIAL_DISPLAY')",
            name="news_article_scope_valid",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_news_articles"),
        sa.UniqueConstraint("provider_key", "external_id", name="uq_news_articles_provider_ext_id"),
    )
    op.create_index("ix_news_articles_published_at", "news_articles", ["published_at"])
    op.create_index("ix_news_articles_market_pub", "news_articles", ["market", "published_at"])
    op.create_index("ix_news_articles_sample_pub", "news_articles", ["is_sample", "published_at"])

    op.create_table(
        "corporate_events",
        sa.Column("instrument_id", sa.Uuid(), nullable=True),
        sa.Column("symbol", sa.String(length=32), nullable=False),
        sa.Column("exchange", sa.String(length=16), nullable=False),
        sa.Column("market", sa.String(length=8), nullable=False),
        sa.Column("event_type", sa.String(length=24), nullable=False),
        sa.Column("event_date", sa.Date(), nullable=False),
        sa.Column("title", sa.String(length=240), nullable=False),
        sa.Column("details", sa.Text(), nullable=True),
        sa.Column("source", sa.String(length=96), nullable=False),
        sa.Column("source_url", sa.String(length=500), nullable=True),
        sa.Column("is_sample", sa.Boolean(), nullable=False),
        sa.Column(
            "fetched_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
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
        sa.CheckConstraint("market IN ('IN', 'US')", name="corp_event_market_valid"),
        sa.CheckConstraint(
            "event_type IN ('EARNINGS', 'DIVIDEND', 'SPLIT', 'BONUS', 'AGM', 'BOARD_MEETING')",
            name="corp_event_type_valid",
        ),
        sa.ForeignKeyConstraint(
            ["instrument_id"],
            ["instruments.id"],
            name="fk_corporate_events_instrument_id_instruments",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_corporate_events"),
        sa.UniqueConstraint(
            "source",
            "symbol",
            "event_type",
            "event_date",
            "is_sample",
            name="uq_corporate_events_dedup",
        ),
    )
    op.create_index("ix_corporate_events_event_date", "corporate_events", ["event_date"])
    op.create_index(
        "ix_corporate_events_market_date",
        "corporate_events",
        ["market", "event_date"],
    )
    op.create_index(
        "ix_corporate_events_symbol_date",
        "corporate_events",
        ["symbol", "event_date"],
    )

    op.create_table(
        "macro_economic_events",
        sa.Column("region", sa.String(length=16), nullable=False),
        sa.Column("event_name", sa.String(length=200), nullable=False),
        sa.Column("category", sa.String(length=24), nullable=False),
        sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("importance", sa.String(length=16), nullable=False),
        sa.Column("previous_value", sa.String(length=64), nullable=True),
        sa.Column("consensus_value", sa.String(length=64), nullable=True),
        sa.Column("actual_value", sa.String(length=64), nullable=True),
        sa.Column("source", sa.String(length=96), nullable=False),
        sa.Column("source_url", sa.String(length=500), nullable=True),
        sa.Column("is_sample", sa.Boolean(), nullable=False),
        sa.Column(
            "fetched_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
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
        sa.CheckConstraint("region IN ('IN', 'US', 'GLOBAL')", name="macro_event_region_valid"),
        sa.CheckConstraint(
            "category IN ('CENTRAL_BANK', 'INFLATION', 'EMPLOYMENT', 'GDP', 'POLICY')",
            name="macro_event_category_valid",
        ),
        sa.CheckConstraint(
            "importance IN ('HIGH', 'MEDIUM', 'LOW')",
            name="macro_event_importance_valid",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_macro_economic_events"),
        sa.UniqueConstraint(
            "source",
            "region",
            "event_name",
            "scheduled_at",
            "is_sample",
            name="uq_macro_events_dedup",
        ),
    )
    op.create_index(
        "ix_macro_economic_events_scheduled_at",
        "macro_economic_events",
        ["scheduled_at"],
    )
    op.create_index(
        "ix_macro_events_region_sched",
        "macro_economic_events",
        ["region", "scheduled_at"],
    )

    op.create_table(
        "news_refresh_logs",
        sa.Column("provider_key", sa.String(length=48), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("articles_ingested", sa.Integer(), nullable=False),
        sa.Column("events_ingested", sa.Integer(), nullable=False),
        sa.Column("error_message", sa.String(length=300), nullable=True),
        sa.Column(
            "refreshed_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint("status IN ('COMPLETED', 'PARTIAL', 'FAILED')", name="news_refresh_status"),
        sa.PrimaryKeyConstraint("id", name="pk_news_refresh_logs"),
    )
    op.create_index("ix_news_refresh_logs_refreshed", "news_refresh_logs", ["refreshed_at"])


def downgrade() -> None:
    op.drop_index("ix_news_refresh_logs_refreshed", table_name="news_refresh_logs")
    op.drop_table("news_refresh_logs")

    op.drop_index("ix_macro_events_region_sched", table_name="macro_economic_events")
    op.drop_index("ix_macro_economic_events_scheduled_at", table_name="macro_economic_events")
    op.drop_table("macro_economic_events")

    op.drop_index("ix_corporate_events_symbol_date", table_name="corporate_events")
    op.drop_index("ix_corporate_events_market_date", table_name="corporate_events")
    op.drop_index("ix_corporate_events_event_date", table_name="corporate_events")
    op.drop_table("corporate_events")

    op.drop_index("ix_news_articles_sample_pub", table_name="news_articles")
    op.drop_index("ix_news_articles_market_pub", table_name="news_articles")
    op.drop_index("ix_news_articles_published_at", table_name="news_articles")
    op.drop_table("news_articles")
