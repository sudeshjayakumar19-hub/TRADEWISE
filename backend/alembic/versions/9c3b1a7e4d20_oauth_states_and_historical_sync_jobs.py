"""add provider_oauth_states and historical_sync_jobs tables (M1.5a)

Revision ID: 9c3b1a7e4d20
Revises: 7f4a2e9c1b08
Create Date: 2026-12-28 13:35:00.000000
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "9c3b1a7e4d20"
down_revision: str | Sequence[str] | None = "7f4a2e9c1b08"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "provider_oauth_states",
        sa.Column("provider_key", sa.String(length=40), nullable=False),
        sa.Column("state_hash", sa.String(length=64), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("session_id", sa.Uuid(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["session_id"], ["user_sessions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_provider_oauth_states")),
    )
    op.create_index(
        op.f("ix_provider_oauth_states_provider_key"),
        "provider_oauth_states",
        ["provider_key"],
        unique=False,
    )
    op.create_index(
        op.f("ix_provider_oauth_states_state_hash"),
        "provider_oauth_states",
        ["state_hash"],
        unique=True,
    )
    op.create_index(
        op.f("ix_provider_oauth_states_user_id"),
        "provider_oauth_states",
        ["user_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_provider_oauth_states_session_id"),
        "provider_oauth_states",
        ["session_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_provider_oauth_states_expires_at"),
        "provider_oauth_states",
        ["expires_at"],
        unique=False,
    )
    op.create_index(
        "ix_provider_oauth_states_provider_user",
        "provider_oauth_states",
        ["provider_key", "user_id"],
        unique=False,
    )

    op.create_table(
        "historical_sync_jobs",
        sa.Column("instrument_id", sa.Uuid(), nullable=False),
        sa.Column("provider_key", sa.String(length=40), nullable=False),
        sa.Column("interval", sa.String(length=8), nullable=False),
        sa.Column("range_code", sa.String(length=8), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("inserted_count", sa.Integer(), nullable=False),
        sa.Column("updated_count", sa.Integer(), nullable=False),
        sa.Column("skipped_duplicate_count", sa.Integer(), nullable=False),
        sa.Column("rejected_invalid_count", sa.Integer(), nullable=False),
        sa.Column("missing_trading_days_count", sa.Integer(), nullable=False),
        sa.Column("is_partial", sa.Boolean(), nullable=False),
        sa.Column("error_message", sa.String(length=255), nullable=True),
        sa.Column("triggered_by_user_id", sa.Uuid(), nullable=True),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.CheckConstraint(
            "status IN ('RUNNING', 'COMPLETED', 'PARTIAL', 'FAILED')",
            name=op.f("ck_historical_sync_jobs_sync_job_status_valid"),
        ),
        sa.CheckConstraint(
            "interval IN ('1m', '5m', '15m', '1h', '1d', '1w', '1mo')",
            name=op.f("ck_historical_sync_jobs_sync_job_interval_valid"),
        ),
        sa.CheckConstraint(
            "inserted_count >= 0",
            name=op.f("ck_historical_sync_jobs_sync_job_inserted_non_negative"),
        ),
        sa.CheckConstraint(
            "updated_count >= 0",
            name=op.f("ck_historical_sync_jobs_sync_job_updated_non_negative"),
        ),
        sa.CheckConstraint(
            "skipped_duplicate_count >= 0",
            name=op.f("ck_historical_sync_jobs_sync_job_skipped_non_negative"),
        ),
        sa.CheckConstraint(
            "rejected_invalid_count >= 0",
            name=op.f("ck_historical_sync_jobs_sync_job_rejected_non_negative"),
        ),
        sa.CheckConstraint(
            "missing_trading_days_count >= 0",
            name=op.f("ck_historical_sync_jobs_sync_job_missing_days_non_negative"),
        ),
        sa.ForeignKeyConstraint(["instrument_id"], ["instruments.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["triggered_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_historical_sync_jobs")),
    )
    op.create_index(
        op.f("ix_historical_sync_jobs_instrument_id"),
        "historical_sync_jobs",
        ["instrument_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_historical_sync_jobs_provider_key"),
        "historical_sync_jobs",
        ["provider_key"],
        unique=False,
    )
    op.create_index(
        "ix_historical_sync_jobs_provider_started",
        "historical_sync_jobs",
        ["provider_key", "started_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_historical_sync_jobs_provider_started", table_name="historical_sync_jobs")
    op.drop_index(op.f("ix_historical_sync_jobs_provider_key"), table_name="historical_sync_jobs")
    op.drop_index(op.f("ix_historical_sync_jobs_instrument_id"), table_name="historical_sync_jobs")
    op.drop_table("historical_sync_jobs")

    op.drop_index("ix_provider_oauth_states_provider_user", table_name="provider_oauth_states")
    op.drop_index(op.f("ix_provider_oauth_states_expires_at"), table_name="provider_oauth_states")
    op.drop_index(op.f("ix_provider_oauth_states_session_id"), table_name="provider_oauth_states")
    op.drop_index(op.f("ix_provider_oauth_states_user_id"), table_name="provider_oauth_states")
    op.drop_index(op.f("ix_provider_oauth_states_state_hash"), table_name="provider_oauth_states")
    op.drop_index(
        op.f("ix_provider_oauth_states_provider_key"),
        table_name="provider_oauth_states",
    )
    op.drop_table("provider_oauth_states")
