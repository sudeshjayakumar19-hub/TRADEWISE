"""add workspace density and dashboard layout preferences to user_preferences (M2.4)

Revision ID: a1b2c3d4e5f6
Revises: 4e8b2c9a1f30
Create Date: 2026-12-31 14:35:00.000000
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a1b2c3d4e5f6"
down_revision: str | Sequence[str] | None = "4e8b2c9a1f30"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("user_preferences") as batch_op:
        batch_op.add_column(
            sa.Column(
                "density_mode",
                sa.String(length=16),
                nullable=False,
                server_default="comfortable",
            )
        )
        batch_op.add_column(
            sa.Column("dashboard_config_json", sa.Text(), nullable=True)
        )
        batch_op.create_check_constraint(
            "density_mode_valid",
            "density_mode IN ('comfortable', 'compact')",
        )


def downgrade() -> None:
    with op.batch_alter_table("user_preferences") as batch_op:
        batch_op.drop_constraint("density_mode_valid", type_="check")
        batch_op.drop_column("dashboard_config_json")
        batch_op.drop_column("density_mode")
