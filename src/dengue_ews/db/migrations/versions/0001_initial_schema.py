"""Initial schema for dengue EWS (10 proposal tables + data_sources D14).

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-12
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial_schema"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "data_sources",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("url", sa.Text(), nullable=False),
        sa.Column("licence", sa.String(length=255), nullable=False),
        sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "regions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("admin_level", sa.String(length=32), nullable=False),
        sa.Column("weather_proxy", sa.Text(), nullable=False),
        sa.Column("limitation_statement", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
    )

    op.create_table(
        "dengue_cases",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("region_id", sa.Integer(), nullable=False),
        sa.Column("week_start", sa.Date(), nullable=False),
        sa.Column("reported_cases", sa.Float(), nullable=True),
        sa.Column("is_interpolated", sa.Boolean(), nullable=False),
        sa.Column("case_definition", sa.String(length=64), nullable=False),
        sa.Column("source_id", sa.String(length=64), nullable=False),
        sa.CheckConstraint(
            "reported_cases IS NULL OR reported_cases >= 0",
            name="ck_dengue_cases_nonneg",
        ),
        sa.ForeignKeyConstraint(["region_id"], ["regions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_id"], ["data_sources.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("region_id", "week_start", name="uq_dengue_cases_region_week"),
    )
    op.create_index(
        "ix_dengue_cases_region_week", "dengue_cases", ["region_id", "week_start"]
    )

    op.create_table(
        "weather_data",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("region_id", sa.Integer(), nullable=False),
        sa.Column("week_start", sa.Date(), nullable=False),
        sa.Column("avg_temp", sa.Float(), nullable=False),
        sa.Column("rainfall", sa.Float(), nullable=False),
        sa.Column("humidity", sa.Float(), nullable=False),
        sa.Column("is_interpolated", sa.Boolean(), nullable=False),
        sa.Column("source_id", sa.String(length=64), nullable=False),
        sa.CheckConstraint("rainfall >= 0", name="ck_weather_rainfall_nonneg"),
        sa.CheckConstraint(
            "humidity >= 0 AND humidity <= 100",
            name="ck_weather_humidity_range",
        ),
        sa.ForeignKeyConstraint(["region_id"], ["regions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_id"], ["data_sources.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("region_id", "week_start", name="uq_weather_data_region_week"),
    )
    op.create_index(
        "ix_weather_data_region_week", "weather_data", ["region_id", "week_start"]
    )

    op.create_table(
        "model_runs",
        sa.Column("run_id", sa.String(length=64), nullable=False),
        sa.Column("region_id", sa.Integer(), nullable=False),
        sa.Column("run_type", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("method", sa.String(length=64), nullable=False),
        sa.Column("step_h", sa.Float(), nullable=False),
        sa.Column("beta0", sa.Float(), nullable=True),
        sa.Column("reporting_frac", sa.Float(), nullable=True),
        sa.Column("train_start", sa.Date(), nullable=True),
        sa.Column("train_end", sa.Date(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("forecast_origin", sa.Date(), nullable=True),
        sa.Column("weather_mode", sa.String(length=32), nullable=True),
        sa.Column("code_version", sa.String(length=32), nullable=False),
        sa.Column(
            "params",
            postgresql.JSONB(astext_type=sa.Text()),  # type: ignore[no-untyped-call]
            nullable=False,
        ),
        sa.CheckConstraint("step_h > 0", name="ck_model_runs_step_h_pos"),
        sa.ForeignKeyConstraint(["region_id"], ["regions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("run_id"),
    )
    op.create_index(
        "ix_model_runs_region_created", "model_runs", ["region_id", "created_at"]
    )
    op.create_index(
        "ix_model_runs_type_origin", "model_runs", ["run_type", "forecast_origin"]
    )

    op.create_table(
        "calibration_trace",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("run_id", sa.String(length=64), nullable=False),
        sa.Column("iteration", sa.Integer(), nullable=False),
        sa.Column("a", sa.Float(), nullable=False),
        sa.Column("b", sa.Float(), nullable=False),
        sa.Column("c", sa.Float(), nullable=False),
        sa.Column("d", sa.Float(), nullable=False),
        sa.Column("error_c", sa.Float(), nullable=False),
        sa.Column("error_d", sa.Float(), nullable=False),
        sa.ForeignKeyConstraint(["run_id"], ["model_runs.run_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_calibration_trace_run_iter", "calibration_trace", ["run_id", "iteration"]
    )

    op.create_table(
        "threshold_results",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("run_id", sa.String(length=64), nullable=False),
        sa.Column("root_type", sa.String(length=32), nullable=False),
        sa.Column("start_guess", sa.Float(), nullable=False),
        sa.Column("iteration", sa.Integer(), nullable=False),
        sa.Column("T_value", sa.Float(), nullable=False),
        sa.Column("residual", sa.Float(), nullable=False),
        sa.ForeignKeyConstraint(["run_id"], ["model_runs.run_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_threshold_results_run_type", "threshold_results", ["run_id", "root_type"]
    )

    op.create_table(
        "peak_results",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("run_id", sa.String(length=64), nullable=False),
        sa.Column("iteration", sa.Integer(), nullable=False),
        sa.Column("week_low", sa.Float(), nullable=False),
        sa.Column("week_high", sa.Float(), nullable=False),
        sa.Column("mid", sa.Float(), nullable=False),
        sa.Column("slope", sa.Float(), nullable=False),
        sa.Column("peak_week", sa.Float(), nullable=False),
        sa.Column("peak_cases", sa.Float(), nullable=False),
        sa.ForeignKeyConstraint(["run_id"], ["model_runs.run_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_peak_results_run_iter", "peak_results", ["run_id", "iteration"])

    op.create_table(
        "forecasts",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("run_id", sa.String(length=64), nullable=False),
        sa.Column("week_start", sa.Date(), nullable=False),
        sa.Column("predicted_cases", sa.Float(), nullable=False),
        sa.Column("lower", sa.Float(), nullable=True),
        sa.Column("upper", sa.Float(), nullable=True),
        sa.Column("risk_level", sa.String(length=16), nullable=False),
        sa.CheckConstraint("predicted_cases >= 0", name="ck_forecasts_pred_nonneg"),
        sa.ForeignKeyConstraint(["run_id"], ["model_runs.run_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_forecasts_run_week", "forecasts", ["run_id", "week_start"])

    op.create_table(
        "burden_results",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("run_id", sa.String(length=64), nullable=False),
        sa.Column("scenario", sa.String(length=64), nullable=False),
        sa.Column("rule", sa.String(length=32), nullable=False),
        sa.Column("total_new_cases", sa.Float(), nullable=False),
        sa.Column("weeks_above_capacity", sa.Float(), nullable=False),
        sa.CheckConstraint(
            "total_new_cases >= 0 AND weeks_above_capacity >= 0",
            name="ck_burden_nonneg",
        ),
        sa.ForeignKeyConstraint(["run_id"], ["model_runs.run_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "error_metrics",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("run_id", sa.String(length=64), nullable=False),
        sa.Column("horizon_weeks", sa.Integer(), nullable=False),
        sa.Column("mae", sa.Float(), nullable=False),
        sa.Column("rmse", sa.Float(), nullable=False),
        sa.Column("relative_error", sa.Float(), nullable=True),
        sa.Column("method", sa.String(length=64), nullable=False),
        sa.CheckConstraint(
            "horizon_weeks >= 1 AND horizon_weeks <= 12",
            name="ck_error_metrics_horizon",
        ),
        sa.CheckConstraint("mae >= 0 AND rmse >= 0", name="ck_error_metrics_nonneg"),
        sa.ForeignKeyConstraint(["run_id"], ["model_runs.run_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_error_metrics_run_horizon", "error_metrics", ["run_id", "horizon_weeks"]
    )


def downgrade() -> None:
    op.drop_index("ix_error_metrics_run_horizon", table_name="error_metrics")
    op.drop_table("error_metrics")
    op.drop_table("burden_results")
    op.drop_index("ix_forecasts_run_week", table_name="forecasts")
    op.drop_table("forecasts")
    op.drop_index("ix_peak_results_run_iter", table_name="peak_results")
    op.drop_table("peak_results")
    op.drop_index("ix_threshold_results_run_type", table_name="threshold_results")
    op.drop_table("threshold_results")
    op.drop_index("ix_calibration_trace_run_iter", table_name="calibration_trace")
    op.drop_table("calibration_trace")
    op.drop_index("ix_model_runs_type_origin", table_name="model_runs")
    op.drop_index("ix_model_runs_region_created", table_name="model_runs")
    op.drop_table("model_runs")
    op.drop_index("ix_weather_data_region_week", table_name="weather_data")
    op.drop_table("weather_data")
    op.drop_index("ix_dengue_cases_region_week", table_name="dengue_cases")
    op.drop_table("dengue_cases")
    op.drop_table("regions")
    op.drop_table("data_sources")
