"""Typed SQLAlchemy 2.0 ORM models for dengue EWS (Proposal + D14)."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from dengue_ews.db.base import Base


class DataSource(Base):
    """Provenance metadata for external datasets (D14, Rule c)."""

    __tablename__ = "data_sources"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    url: Mapped[str] = mapped_column(Text, nullable=False)
    licence: Mapped[str] = mapped_column(String(255), nullable=False)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)


class Region(Base):
    """Study region and spatial/temporal proxy metadata (D1)."""

    __tablename__ = "regions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    admin_level: Mapped[str] = mapped_column(String(32), nullable=False)
    weather_proxy: Mapped[str] = mapped_column(Text, nullable=False)
    limitation_statement: Mapped[str] = mapped_column(Text, nullable=False)


class DengueCase(Base):
    """Weekly (or monthly) reported dengue case observations."""

    __tablename__ = "dengue_cases"
    __table_args__ = (
        UniqueConstraint("region_id", "week_start", name="uq_dengue_cases_region_week"),
        CheckConstraint(
            "reported_cases IS NULL OR reported_cases >= 0",
            name="ck_dengue_cases_nonneg",
        ),
        Index("ix_dengue_cases_region_week", "region_id", "week_start"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    region_id: Mapped[int] = mapped_column(
        ForeignKey("regions.id", ondelete="CASCADE"), nullable=False
    )
    week_start: Mapped[date] = mapped_column(Date, nullable=False)
    reported_cases: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_interpolated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    case_definition: Mapped[str] = mapped_column(String(64), nullable=False)
    source_id: Mapped[str] = mapped_column(
        ForeignKey("data_sources.id", ondelete="RESTRICT"), nullable=False
    )


class WeatherData(Base):
    """Weekly meteorological forcing observations."""

    __tablename__ = "weather_data"
    __table_args__ = (
        UniqueConstraint("region_id", "week_start", name="uq_weather_data_region_week"),
        CheckConstraint("rainfall >= 0", name="ck_weather_rainfall_nonneg"),
        CheckConstraint("humidity >= 0 AND humidity <= 100", name="ck_weather_humidity_range"),
        Index("ix_weather_data_region_week", "region_id", "week_start"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    region_id: Mapped[int] = mapped_column(
        ForeignKey("regions.id", ondelete="CASCADE"), nullable=False
    )
    week_start: Mapped[date] = mapped_column(Date, nullable=False)
    avg_temp: Mapped[float] = mapped_column(Float, nullable=False)
    rainfall: Mapped[float] = mapped_column(Float, nullable=False)
    humidity: Mapped[float] = mapped_column(Float, nullable=False)
    is_interpolated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    source_id: Mapped[str] = mapped_column(
        ForeignKey("data_sources.id", ondelete="RESTRICT"), nullable=False
    )


class WeatherHistory(Base):
    """Long-run weekly weather (NASA POWER 1981+) used only to build causal climatology."""

    __tablename__ = "weather_history"
    __table_args__ = (
        UniqueConstraint("region_id", "week_start", name="uq_weather_history_region_week"),
        CheckConstraint("rainfall >= 0", name="ck_weather_history_rainfall_nonneg"),
        CheckConstraint(
            "humidity >= 0 AND humidity <= 100", name="ck_weather_history_humidity_range"
        ),
        Index("ix_weather_history_region_week", "region_id", "week_start"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    region_id: Mapped[int] = mapped_column(
        ForeignKey("regions.id", ondelete="CASCADE"), nullable=False
    )
    week_start: Mapped[date] = mapped_column(Date, nullable=False)
    avg_temp: Mapped[float] = mapped_column(Float, nullable=False)
    rainfall: Mapped[float] = mapped_column(Float, nullable=False)
    humidity: Mapped[float] = mapped_column(Float, nullable=False)
    source_id: Mapped[str] = mapped_column(
        ForeignKey("data_sources.id", ondelete="RESTRICT"), nullable=False
    )


class ModelRun(Base):
    """Master record for a calibration, forecast, back-test, or solver-study run (D14, D15)."""

    __tablename__ = "model_runs"
    __table_args__ = (
        CheckConstraint("step_h > 0", name="ck_model_runs_step_h_pos"),
        Index("ix_model_runs_region_created", "region_id", "created_at"),
        Index("ix_model_runs_type_origin", "run_type", "forecast_origin"),
    )

    run_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    region_id: Mapped[int] = mapped_column(
        ForeignKey("regions.id", ondelete="CASCADE"), nullable=False
    )
    run_type: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="completed")
    method: Mapped[str] = mapped_column(String(64), nullable=False)
    step_h: Mapped[float] = mapped_column(Float, nullable=False)
    beta0: Mapped[float | None] = mapped_column(Float, nullable=True)
    reporting_frac: Mapped[float | None] = mapped_column(Float, nullable=True)
    train_start: Mapped[date | None] = mapped_column(Date, nullable=True)
    train_end: Mapped[date | None] = mapped_column(Date, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    forecast_origin: Mapped[date | None] = mapped_column(Date, nullable=True)
    weather_mode: Mapped[str | None] = mapped_column(String(32), nullable=True)
    code_version: Mapped[str] = mapped_column(String(32), nullable=False)
    params: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)

    calibration_traces: Mapped[list[CalibrationTrace]] = relationship(
        back_populates="run", cascade="all, delete-orphan", passive_deletes=True
    )
    threshold_results: Mapped[list[ThresholdResult]] = relationship(
        back_populates="run", cascade="all, delete-orphan", passive_deletes=True
    )
    peak_results: Mapped[list[PeakResult]] = relationship(
        back_populates="run", cascade="all, delete-orphan", passive_deletes=True
    )
    forecasts: Mapped[list[ForecastRow]] = relationship(
        back_populates="run", cascade="all, delete-orphan", passive_deletes=True
    )
    burden_results: Mapped[list[BurdenResultRow]] = relationship(
        back_populates="run", cascade="all, delete-orphan", passive_deletes=True
    )
    error_metrics: Mapped[list[ErrorMetric]] = relationship(
        back_populates="run", cascade="all, delete-orphan", passive_deletes=True
    )


class CalibrationTrace(Base):
    """Golden Section Search iteration trace for log(beta0) calibration."""

    __tablename__ = "calibration_trace"
    __table_args__ = (Index("ix_calibration_trace_run_iter", "run_id", "iteration"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(
        ForeignKey("model_runs.run_id", ondelete="CASCADE"), nullable=False
    )
    iteration: Mapped[int] = mapped_column(Integer, nullable=False)
    a: Mapped[float] = mapped_column(Float, nullable=False)
    b: Mapped[float] = mapped_column(Float, nullable=False)
    c: Mapped[float] = mapped_column(Float, nullable=False)
    d: Mapped[float] = mapped_column(Float, nullable=False)
    error_c: Mapped[float] = mapped_column(Float, nullable=False)
    error_d: Mapped[float] = mapped_column(Float, nullable=False)

    run: Mapped[ModelRun] = relationship(back_populates="calibration_traces")


class ThresholdResult(Base):
    """Newton-Raphson and Bisection iteration traces for R0^2(T) - 1 = 0."""

    __tablename__ = "threshold_results"
    __table_args__ = (Index("ix_threshold_results_run_type", "run_id", "root_type"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(
        ForeignKey("model_runs.run_id", ondelete="CASCADE"), nullable=False
    )
    root_type: Mapped[str] = mapped_column(String(32), nullable=False)
    start_guess: Mapped[float] = mapped_column(Float, nullable=False)
    iteration: Mapped[int] = mapped_column(Integer, nullable=False)
    t_value: Mapped[float] = mapped_column("T_value", Float, nullable=False)
    residual: Mapped[float] = mapped_column(Float, nullable=False)

    run: Mapped[ModelRun] = relationship(back_populates="threshold_results")


class PeakResult(Base):
    """Bisection trace and final peak week/cases for d(incidence)/dt = 0."""

    __tablename__ = "peak_results"
    __table_args__ = (Index("ix_peak_results_run_iter", "run_id", "iteration"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(
        ForeignKey("model_runs.run_id", ondelete="CASCADE"), nullable=False
    )
    iteration: Mapped[int] = mapped_column(Integer, nullable=False)
    week_low: Mapped[float] = mapped_column(Float, nullable=False)
    week_high: Mapped[float] = mapped_column(Float, nullable=False)
    mid: Mapped[float] = mapped_column(Float, nullable=False)
    slope: Mapped[float] = mapped_column(Float, nullable=False)
    peak_week: Mapped[float] = mapped_column(Float, nullable=False)
    peak_cases: Mapped[float] = mapped_column(Float, nullable=False)

    run: Mapped[ModelRun] = relationship(back_populates="peak_results")


class ForecastRow(Base):
    """Weekly forecast values, empirical error bounds, and heuristic risk level."""

    __tablename__ = "forecasts"
    __table_args__ = (
        CheckConstraint("predicted_cases >= 0", name="ck_forecasts_pred_nonneg"),
        Index("ix_forecasts_run_week", "run_id", "week_start"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(
        ForeignKey("model_runs.run_id", ondelete="CASCADE"), nullable=False
    )
    week_start: Mapped[date] = mapped_column(Date, nullable=False)
    predicted_cases: Mapped[float] = mapped_column(Float, nullable=False)
    lower: Mapped[float | None] = mapped_column(Float, nullable=True)
    upper: Mapped[float | None] = mapped_column(Float, nullable=True)
    risk_level: Mapped[str] = mapped_column(String(16), nullable=False)

    run: Mapped[ModelRun] = relationship(back_populates="forecasts")


class BurdenResultRow(Base):
    """Numerical integration burden estimates and weeks above hospital capacity."""

    __tablename__ = "burden_results"
    __table_args__ = (
        CheckConstraint(
            "total_new_cases >= 0 AND weeks_above_capacity >= 0",
            name="ck_burden_nonneg",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(
        ForeignKey("model_runs.run_id", ondelete="CASCADE"), nullable=False
    )
    scenario: Mapped[str] = mapped_column(String(64), nullable=False)
    rule: Mapped[str] = mapped_column(String(32), nullable=False)
    total_new_cases: Mapped[float] = mapped_column(Float, nullable=False)
    weeks_above_capacity: Mapped[float] = mapped_column(Float, nullable=False)

    run: Mapped[ModelRun] = relationship(back_populates="burden_results")


class ErrorMetric(Base):
    """Out-of-sample back-test error metrics by horizon (1..12) and method."""

    __tablename__ = "error_metrics"
    __table_args__ = (
        CheckConstraint(
            "horizon_weeks >= 1 AND horizon_weeks <= 12",
            name="ck_error_metrics_horizon",
        ),
        CheckConstraint("mae >= 0 AND rmse >= 0", name="ck_error_metrics_nonneg"),
        Index("ix_error_metrics_run_horizon", "run_id", "horizon_weeks"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(
        ForeignKey("model_runs.run_id", ondelete="CASCADE"), nullable=False
    )
    horizon_weeks: Mapped[int] = mapped_column(Integer, nullable=False)
    mae: Mapped[float] = mapped_column(Float, nullable=False)
    rmse: Mapped[float] = mapped_column(Float, nullable=False)
    relative_error: Mapped[float | None] = mapped_column(Float, nullable=True)
    method: Mapped[str] = mapped_column(String(64), nullable=False)

    run: Mapped[ModelRun] = relationship(back_populates="error_metrics")
