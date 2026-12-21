"""Add weather_history: long-run weekly weather used for causal climatology forecasts.

Revision ID: 0002_weather_history
Revises: 0001_initial_schema
Create Date: 2026-12-21
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002_weather_history"
down_revision: str | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "weather_history",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("region_id", sa.Integer(), nullable=False),
        sa.Column("week_start", sa.Date(), nullable=False),
        sa.Column("avg_temp", sa.Float(), nullable=False),
        sa.Column("rainfall", sa.Float(), nullable=False),
        sa.Column("humidity", sa.Float(), nullable=False),
        sa.Column("source_id", sa.String(length=64), nullable=False),
        sa.CheckConstraint("rainfall >= 0", name="ck_weather_history_rainfall_nonneg"),
        sa.CheckConstraint(
            "humidity >= 0 AND humidity <= 100", name="ck_weather_history_humidity_range"
        ),
        sa.ForeignKeyConstraint(["region_id"], ["regions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_id"], ["data_sources.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("region_id", "week_start", name="uq_weather_history_region_week"),
    )
    op.create_index(
        "ix_weather_history_region_week", "weather_history", ["region_id", "week_start"]
    )


def downgrade() -> None:
    op.drop_index("ix_weather_history_region_week", table_name="weather_history")
    op.drop_table("weather_history")
