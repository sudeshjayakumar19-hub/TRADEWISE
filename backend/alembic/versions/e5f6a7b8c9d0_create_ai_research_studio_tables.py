"""create ai research studio tables

Revision ID: e5f6a7b8c9d0
Revises: d4e5f6a7b8c9
Create Date: 2026-12-31 15:40:00.000000
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "e5f6a7b8c9d0"
down_revision: str | Sequence[str] | None = "d4e5f6a7b8c9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "ai_research_sessions",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("context_symbol", sa.String(length=32), nullable=True),
        sa.Column("context_market", sa.String(length=8), nullable=True),
        sa.Column("provider_name", sa.String(length=48), nullable=False),
        sa.Column("model_name", sa.String(length=80), nullable=False),
        sa.Column(
            "last_message_at",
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
        sa.CheckConstraint(
            "context_market IS NULL OR context_market IN ('IN', 'US')",
            name="ai_session_market_valid",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_ai_research_sessions_user_id_users",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_ai_research_sessions"),
    )
    op.create_index("ix_ai_research_sessions_user_id", "ai_research_sessions", ["user_id"])
    op.create_index(
        "ix_ai_sessions_user_updated",
        "ai_research_sessions",
        ["user_id", "last_message_at"],
    )

    op.create_table(
        "ai_research_messages",
        sa.Column("session_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("role", sa.String(length=16), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("citations_json", sa.Text(), nullable=False),
        sa.Column("data_mode", sa.String(length=32), nullable=False),
        sa.Column("prompt_sanitized", sa.Boolean(), nullable=False),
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
        sa.CheckConstraint("role IN ('USER', 'ASSISTANT')", name="ai_msg_role_valid"),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["ai_research_sessions.id"],
            name="fk_ai_research_messages_session_id_ai_research_sessions",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_ai_research_messages_user_id_users",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_ai_research_messages"),
    )
    op.create_index("ix_ai_research_messages_session_id", "ai_research_messages", ["session_id"])
    op.create_index("ix_ai_research_messages_user_id", "ai_research_messages", ["user_id"])
    op.create_index(
        "ix_ai_messages_session_created",
        "ai_research_messages",
        ["session_id", "created_at"],
    )

    op.create_table(
        "ai_saved_briefs",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("brief_type", sa.String(length=32), nullable=False),
        sa.Column("market", sa.String(length=8), nullable=False),
        sa.Column("symbol", sa.String(length=32), nullable=True),
        sa.Column("title", sa.String(length=180), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("payload_json", sa.Text(), nullable=False),
        sa.Column("exported_journal_entry_id", sa.Uuid(), nullable=True),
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
        sa.CheckConstraint(
            "brief_type IN ('STOCK_ANALYSIS', 'PEER_COMPARE', 'MARKET_INTEL', "
            "'STRATEGY_COMPARE', 'PERSONAL_COACH')",
            name="ai_brief_type_valid",
        ),
        sa.CheckConstraint("market IN ('IN', 'US')", name="ai_brief_market_valid"),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_ai_saved_briefs_user_id_users",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["exported_journal_entry_id"],
            ["journal_entries.id"],
            name="fk_ai_saved_briefs_exported_journal_entry_id_journal_entries",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_ai_saved_briefs"),
    )
    op.create_index("ix_ai_saved_briefs_user_id", "ai_saved_briefs", ["user_id"])
    op.create_index("ix_ai_briefs_user_created", "ai_saved_briefs", ["user_id", "created_at"])

    op.create_table(
        "ai_usage_quotas",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("usage_date", sa.Date(), nullable=False),
        sa.Column("request_count", sa.Integer(), nullable=False),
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
        sa.CheckConstraint("request_count >= 0", name="ai_quota_non_neg"),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_ai_usage_quotas_user_id_users",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_ai_usage_quotas"),
        sa.UniqueConstraint("user_id", "usage_date", name="uq_ai_usage_quota_user_date"),
    )
    op.create_index("ix_ai_usage_quotas_user_id", "ai_usage_quotas", ["user_id"])


def downgrade() -> None:
    op.drop_index("ix_ai_usage_quotas_user_id", table_name="ai_usage_quotas")
    op.drop_table("ai_usage_quotas")

    op.drop_index("ix_ai_briefs_user_created", table_name="ai_saved_briefs")
    op.drop_index("ix_ai_saved_briefs_user_id", table_name="ai_saved_briefs")
    op.drop_table("ai_saved_briefs")

    op.drop_index("ix_ai_messages_session_created", table_name="ai_research_messages")
    op.drop_index("ix_ai_research_messages_user_id", table_name="ai_research_messages")
    op.drop_index("ix_ai_research_messages_session_id", table_name="ai_research_messages")
    op.drop_table("ai_research_messages")

    op.drop_index("ix_ai_sessions_user_updated", table_name="ai_research_sessions")
    op.drop_index("ix_ai_research_sessions_user_id", table_name="ai_research_sessions")
    op.drop_table("ai_research_sessions")
