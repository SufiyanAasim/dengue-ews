"""Transactional persistence service for complete model runs (Proposal + D14)."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from dengue_ews import __version__ as CODE_VERSION
from dengue_ews.db.models import (
    BurdenResultRow,
    CalibrationTrace,
    ErrorMetric,
    ForecastRow,
    ModelRun,
    PeakResult,
    ThresholdResult,
)
from dengue_ews.forecast.bands import ErrorBand
from dengue_ews.forecast.forecaster import ForecastResult
from dengue_ews.forecast.risk import RiskAssessment
from dengue_ews.model.calibration import CalibrationResult


def _delete_existing_run(session: Session, run_id: str) -> None:
    existing = session.execute(
        select(ModelRun).where(ModelRun.run_id == run_id)
    ).scalar_one_or_none()
    if existing is not None:
        session.delete(existing)
        session.flush()


def persist_calibration_run(
    session: Session,
    *,
    run_id: str,
    region_id: int,
    cal: CalibrationResult,
    step_h: float,
    train_start: date | None,
    train_end: date,
    params_json: dict[str, Any] | None = None,
) -> ModelRun:
    """Persist a calibration ModelRun and its CalibrationTrace rows in one transaction."""
    _delete_existing_run(session, run_id)

    run = ModelRun(
        run_id=run_id,
        region_id=region_id,
        run_type="calibration",
        status="completed",
        method="golden_section_rk4",
        step_h=float(step_h),
        beta0=float(cal.beta0),
        reporting_frac=None if cal.rho is None else float(cal.rho),
        train_start=train_start,
        train_end=train_end,
        forecast_origin=None,
        weather_mode=None,
        code_version=CODE_VERSION,
        params={
            "kappa_hat": float(cal.kappa_hat),
            "sse": float(cal.sse),
            "rmse_train": float(cal.rmse_train),
            "n_train_obs": int(cal.n_train_obs),
            "n_evals": int(cal.n_evals),
            "physically_inconsistent": bool(cal.physically_inconsistent),
            "calibration_mode": cal.mode,
            **(params_json or {}),
        },
    )
    for row in cal.trace:
        run.calibration_traces.append(
            CalibrationTrace(
                iteration=int(row.iteration),
                a=float(row.a),
                b=float(row.b),
                c=float(row.c),
                d=float(row.d),
                error_c=float(row.fc),
                error_d=float(row.fd),
            )
        )
    session.add(run)
    session.flush()
    return run


def persist_forecast_run(
    session: Session,
    *,
    run_id: str,
    region_id: int,
    fc: ForecastResult,
    step_h: float = 0.25,
    train_start: date | None = None,
    bands: Sequence[ErrorBand] | None = None,
    risk: RiskAssessment | None = None,
    params_json: dict[str, Any] | None = None,
) -> ModelRun:
    """Persist a full forecast run (calibration, thresholds, peak, burden, forecasts) atomically."""
    _delete_existing_run(session, run_id)

    origin_date = fc.origin.date()
    t_end_date = fc.train_end.date()
    run = ModelRun(
        run_id=run_id,
        region_id=region_id,
        run_type="forecast",
        status="completed",
        method="rk4_golden_section",
        step_h=float(step_h),
        beta0=float(fc.calibration.beta0),
        reporting_frac=(
            None if fc.calibration.rho is None else float(fc.calibration.rho)
        ),
        train_start=train_start,
        train_end=t_end_date,
        forecast_origin=origin_date,
        weather_mode=fc.weather_mode,
        code_version=CODE_VERSION,
        params={
            "kappa_hat": float(fc.calibration.kappa_hat),
            "calibration_mode": fc.calibration.mode,
            "is_hindcast": bool(fc.is_hindcast),
            "weather_mode_label": fc.weather_mode_label,
            "horizon_weeks": int(fc.horizon_weeks),
            "peak_status": fc.peaks.status,
            "primary_peak_week": float(fc.peaks.primary_peak_week),
            "primary_peak_cases": float(fc.peaks.primary_peak_cases),
            **(params_json or {}),
        },
    )

    for row in fc.calibration.trace:
        run.calibration_traces.append(
            CalibrationTrace(
                iteration=int(row.iteration),
                a=float(row.a),
                b=float(row.b),
                c=float(row.c),
                d=float(row.d),
                error_c=float(row.fc),
                error_d=float(row.fd),
            )
        )

    # Threshold traces (Newton & Bisection for lower & upper)
    for cmp_obj, side in (
        (fc.thresholds.lower_comparison, "lower"),
        (fc.thresholds.upper_comparison, "upper"),
    ):
        if cmp_obj is None:
            continue
        for nr in cmp_obj.newton_result.trace:
            run.threshold_results.append(
                ThresholdResult(
                    root_type=f"{side}_newton",
                    start_guess=float(cmp_obj.newton_result.trace[0].x),
                    iteration=int(nr.iteration),
                    t_value=float(nr.x),
                    residual=float(nr.fx),
                )
            )
        for br in cmp_obj.bisection_result.trace:
            run.threshold_results.append(
                ThresholdResult(
                    root_type=f"{side}_bisection",
                    start_guess=float(cmp_obj.bisection_result.trace[0].mid),
                    iteration=int(br.iteration),
                    t_value=float(br.mid),
                    residual=float(br.f_mid),
                )
            )

    # Peak bisection trace
    if fc.peaks.all_incidence_peaks:
        best_peak = max(fc.peaks.all_incidence_peaks, key=lambda p: p.peak_reported_cases)
        if best_peak.bisection_result is not None:
            for pr in best_peak.bisection_result.trace:
                run.peak_results.append(
                    PeakResult(
                        iteration=int(pr.iteration),
                        week_low=float(pr.a),
                        week_high=float(pr.b),
                        mid=float(pr.mid),
                        slope=float(pr.f_mid),
                        peak_week=float(fc.peaks.primary_peak_week),
                        peak_cases=float(fc.peaks.primary_peak_cases),
                    )
                )

    # Burden rows (Trapezoid + Simpson)
    run.burden_results.append(
        BurdenResultRow(
            scenario=fc.weather_mode_label,
            rule="trapezoid",
            total_new_cases=float(fc.burden.total_cases_trapezoid),
            weeks_above_capacity=float(fc.burden.refined_weeks_above_capacity),
        )
    )
    run.burden_results.append(
        BurdenResultRow(
            scenario=fc.weather_mode_label,
            rule="simpson_composite",
            total_new_cases=float(fc.burden.total_cases_simpson),
            weeks_above_capacity=float(fc.burden.refined_weeks_above_capacity),
        )
    )

    risk_lvl = risk.level if risk is not None else "Low"
    for idx, tw in enumerate(fc.target_weeks):
        lo_val: float | None = None
        hi_val: float | None = None
        if bands is not None and idx < len(bands):
            lo_val = bands[idx].lower_bound
            hi_val = bands[idx].upper_bound
        run.forecasts.append(
            ForecastRow(
                week_start=tw.date(),
                predicted_cases=max(0.0, float(fc.predicted_cases[idx])),
                lower=lo_val,
                upper=hi_val,
                risk_level=risk_lvl,
            )
        )

    session.add(run)
    session.flush()
    return run


def persist_backtest_summary(
    session: Session,
    *,
    run_id: str,
    region_id: int,
    backtest_payload: dict[str, Any],
) -> ModelRun:
    """Persist a back-test ModelRun and aggregated ErrorMetric rows in one transaction."""
    _delete_existing_run(session, run_id)

    cfg = backtest_payload["config"]
    run = ModelRun(
        run_id=run_id,
        region_id=region_id,
        run_type="backtest",
        status="completed",
        method="expanding_window_rk4",
        step_h=float(cfg["step_h"]),
        beta0=None,
        reporting_frac=None,
        train_start=None,
        train_end=None,
        forecast_origin=None,
        weather_mode="climatology",
        code_version=str(backtest_payload["code_version"]),
        params={
            "config_hash": backtest_payload["config_hash"],
            "seasons": backtest_payload["seasons"],
            "n_origins": backtest_payload["n_origins"],
            "runtime_seconds": backtest_payload["runtime_seconds"],
            "verdict": backtest_payload["verdict"],
            "risk_timeline": backtest_payload["risk_timeline"],
        },
    )

    # Aggregate mean MAE, RMSE, and relative error across seasons per (mode, horizon)
    grouped: dict[tuple[str, int], list[dict[str, Any]]] = {}
    for row in backtest_payload["per_season_horizon"]:
        key = (str(row["mode"]), int(row["horizon"]))
        grouped.setdefault(key, []).append(row)

    for (mode, horizon), rows in sorted(grouped.items()):
        if not (1 <= horizon <= 12):
            continue
        mean_mae = sum(float(r["mae"]) for r in rows) / len(rows)
        mean_rmse = sum(float(r["rmse"]) for r in rows) / len(rows)
        rels = [
            float(r["mean_relative_error_ge5"])
            for r in rows
            if r.get("mean_relative_error_ge5") is not None
        ]
        mean_rel = (sum(rels) / len(rels)) if rels else None
        run.error_metrics.append(
            ErrorMetric(
                horizon_weeks=horizon,
                mae=mean_mae,
                rmse=mean_rmse,
                relative_error=mean_rel,
                method=mode,
            )
        )

    session.add(run)
    session.flush()
    return run
