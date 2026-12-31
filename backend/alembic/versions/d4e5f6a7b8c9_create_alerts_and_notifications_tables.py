"""create alerts and notifications tables

Revision ID: d4e5f6a7b8c9
Revises: c3d4e5f6a7b8
Create Date: 2026-12-31 15:20:00.000000
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "d4e5f6a7b8c9"
down_revision: str | Sequence[str] | None = "c3d4e5f6a7b8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "user_alert_rules",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("market", sa.String(length=8), nullable=False),
        sa.Column("symbol", sa.String(length=32), nullable=True),
        sa.Column("rule_type", sa.String(length=32), nullable=False),
        sa.Column("threshold_value", sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column("secondary_param", sa.String(length=64), nullable=True),
        sa.Column("cooldown_minutes", sa.Integer(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("notify_in_app", sa.Boolean(), nullable=False),
        sa.Column("notify_push", sa.Boolean(), nullable=False),
        sa.Column("last_triggered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("trigger_count", sa.Integer(), nullable=False),
        sa.Column("notes", sa.String(length=240), nullable=True),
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
        sa.CheckConstraint("market IN ('IN', 'US')", name="alert_rule_market_valid"),
        sa.CheckConstraint(
            "rule_type IN ('PRICE_ABOVE', 'PRICE_BELOW', 'PCT_CHANGE', 'VOLUME_SPIKE', "
            "'INDICATOR_RSI_ABOVE', 'INDICATOR_RSI_BELOW', 'INDICATOR_MA_CROSS', "
            "'WATCHLIST_MOVE', 'PORTFOLIO_DRAWDOWN', 'EARNINGS_EVENT', "
            "'MARKET_NEWS', 'PROVIDER_TOKEN_EXPIRY')",
            name="alert_rule_type_valid",
        ),
        sa.CheckConstraint("cooldown_minutes >= 1 AND cooldown_minutes <= 10080", name="alert_cd"),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_user_alert_rules_user_id_users",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_user_alert_rules"),
    )
    op.create_index("ix_user_alert_rules_user_id", "user_alert_rules", ["user_id"])
    op.create_index(
        "ix_user_alert_rules_user_active",
        "user_alert_rules",
        ["user_id", "is_active"],
    )
    op.create_index(
        "ix_user_alert_rules_user_market",
        "user_alert_rules",
        ["user_id", "market"],
    )

    op.create_table(
        "user_notifications",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("alert_rule_id", sa.Uuid(), nullable=True),
        sa.Column("category", sa.String(length=24), nullable=False),
        sa.Column("severity", sa.String(length=16), nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("action_url", sa.String(length=240), nullable=True),
        sa.Column("dedup_key", sa.String(length=160), nullable=False),
        sa.Column("is_read", sa.Boolean(), nullable=False),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("delivered_push", sa.Boolean(), nullable=False),
        sa.Column("provenance_label", sa.String(length=48), nullable=False),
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
            "category IN ('PRICE_ALERT', 'INDICATOR_ALERT', 'WATCHLIST', 'PORTFOLIO', "
            "'EVENT', 'NEWS', 'SYSTEM_PROVIDER')",
            name="notif_category_valid",
        ),
        sa.CheckConstraint("severity IN ('INFO', 'WARNING', 'HIGH')", name="notif_severity_valid"),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_user_notifications_user_id_users",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["alert_rule_id"],
            ["user_alert_rules.id"],
            name="fk_user_notifications_alert_rule_id_user_alert_rules",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_user_notifications"),
    )
    op.create_index("ix_user_notifications_user_id", "user_notifications", ["user_id"])
    op.create_index(
        "ix_user_notifications_user_read",
        "user_notifications",
        ["user_id", "is_read", "created_at"],
    )
    op.create_index(
        "ix_user_notifications_user_dedup",
        "user_notifications",
        ["user_id", "dedup_key"],
    )

    op.create_table(
        "user_notification_preferences",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("in_app_enabled", sa.Boolean(), nullable=False),
        sa.Column("push_enabled", sa.Boolean(), nullable=False),
        sa.Column("quiet_hours_enabled", sa.Boolean(), nullable=False),
        sa.Column("quiet_start_hour_utc", sa.Integer(), nullable=False),
        sa.Column("quiet_end_hour_utc", sa.Integer(), nullable=False),
        sa.Column("max_notifications_per_hour", sa.Integer(), nullable=False),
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
            "quiet_start_hour_utc >= 0 AND quiet_start_hour_utc <= 23",
            name="notif_pref_qstart",
        ),
        sa.CheckConstraint(
            "quiet_end_hour_utc >= 0 AND quiet_end_hour_utc <= 23",
            name="notif_pref_qend",
        ),
        sa.CheckConstraint(
            "max_notifications_per_hour >= 1 AND max_notifications_per_hour <= 100",
            name="notif_pref_rate",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_user_notification_preferences_user_id_users",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_user_notification_preferences"),
        sa.UniqueConstraint("user_id", name="uq_user_notif_prefs_user"),
    )

    op.create_table(
        "user_push_subscriptions",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("endpoint", sa.String(length=500), nullable=False),
        sa.Column("p256dh_key", sa.String(length=255), nullable=False),
        sa.Column("auth_secret_encrypted", sa.Text(), nullable=False),
        sa.Column("user_agent", sa.String(length=200), nullable=True),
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
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_user_push_subscriptions_user_id_users",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_user_push_subscriptions"),
        sa.UniqueConstraint("user_id", "endpoint", name="uq_user_push_sub_endpoint"),
    )
    op.create_index("ix_user_push_subs_user_active", "user_push_subscriptions", ["user_id", "is_active"])
    op.create_index("ix_user_push_subscriptions_user_id", "user_push_subscriptions", ["user_id"])


def downgrade() -> None:
    op.drop_index("ix_user_push_subscriptions_user_id", table_name="user_push_subscriptions")
    op.drop_index("ix_user_push_subs_user_active", table_name="user_push_subscriptions")
    op.drop_table("user_push_subscriptions")

    op.drop_table("user_notification_preferences")

    op.drop_index("ix_user_notifications_user_dedup", table_name="user_notifications")
    op.drop_index("ix_user_notifications_user_read", table_name="user_notifications")
    op.drop_index("ix_user_notifications_user_id", table_name="user_notifications")
    op.drop_table("user_notifications")

    op.drop_index("ix_user_alert_rules_user_market", table_name="user_alert_rules")
    op.drop_index("ix_user_alert_rules_user_active", table_name="user_alert_rules")
    op.drop_index("ix_user_alert_rules_user_id", table_name="user_alert_rules")
    op.drop_table("user_alert_rules")
