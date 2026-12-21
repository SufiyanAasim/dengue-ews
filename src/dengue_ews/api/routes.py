"""FastAPI /api/v1 routes backed by PostgreSQL and from-scratch numerical engines."""

from __future__ import annotations

import json
import uuid
from collections.abc import Generator
from dataclasses import replace
from typing import Annotated, Any

import numpy as np
import pandas as pd
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from dengue_ews import __version__ as CODE_VERSION
from dengue_ews.api.errors import ProblemDetailError
from dengue_ews.api.schemas import (
    BisectionMethodRequest,
    BurdenRequest,
    ForecastRequest,
    GoldenDengueRequest,
    GoldenSectionRequest,
    IntegrationDengueRequest,
    IntegrationMethodRequest,
    InterpolationDengueRequest,
    InterpolationMethodRequest,
    NewtonMethodRequest,
    OdeCompareRequest,
    PeakBisectionRequest,
    PeakRequest,
    ScenarioRequest,
    SimulateRequest,
    ThresholdsDemoRequest,
    ThresholdsRequest,
)
from dengue_ews.data.manifest import REPO_ROOT
from dengue_ews.db.loaders import fetch_weather_history, fetch_weekly_dataframe
from dengue_ews.db.models import (
    DengueCase,
    ModelRun,
    Region,
    WeatherData,
)
from dengue_ews.db.session import get_session_factory
from dengue_ews.forecast.backtest import (
    DEFAULT_BACKTEST_DIR,
    BacktestConfig,
    load_cached_backtest,
    select_backtest_origins,
)
from dengue_ews.forecast.bands import compute_backtest_error_bands
from dengue_ews.forecast.baselines import persistence_forecast, seasonal_naive_forecast
from dengue_ews.forecast.convergence import run_dengue_solver_study
from dengue_ews.forecast.forecaster import WeatherMode, forecast, window_calibration_kwargs
from dengue_ews.forecast.risk import evaluate_risk_level, load_risk_rules
from dengue_ews.model.analysis import (
    analyze_thresholds,
    detect_peaks,
    estimate_burden,
    incidence_and_deriv,
    simulate_for_analysis,
)
from dengue_ews.model.calibration import (
    CalibrationResult,
    calibrate_beta0,
    compute_identifiability_profile,
)
from dengue_ews.model.forcing import WeatherForcing
from dengue_ews.model.rhs import rhs
from dengue_ews.model.traits import ModelParameters, load_model_parameters, r0_squared
from dengue_ews.numerics.errors import mae as num_mae
from dengue_ews.numerics.errors import observed_order
from dengue_ews.numerics.errors import relative_error as num_rel_err
from dengue_ews.numerics.errors import rmse as num_rmse
from dengue_ews.numerics.integration import simpson_composite, trapezoid
from dengue_ews.numerics.interpolation import linear_interpolate, newton_divided_difference
from dengue_ews.numerics.ode import OdeResult, euler_solve, rk4_solve
from dengue_ews.numerics.optimize import golden_section_search
from dengue_ews.numerics.roots import bisection, newton_raphson
from dengue_ews.verification.scipy_checks import (
    get_builtin_method_function,
    scipy_golden_crosscheck,
    scipy_integration_crosscheck,
    scipy_linear_interp,
    scipy_ode_dop853,
    scipy_root_brentq,
    scipy_root_newton,
)

router = APIRouter(prefix="/api/v1")

NATIONAL = "pakistan_national"  # region of the 2013-2022 host-vector study

QUALITY_REPORT_PATH = REPO_ROOT / "data" / "processed" / "quality_report.json"
SOLVER_STUDY_PATH = REPO_ROOT / "data" / "processed" / "solver_study.json"


def get_db() -> Generator[Session, None, None]:
    """Yield a SQLAlchemy Session per request."""
    factory = get_session_factory()
    session = factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


DbDep = Annotated[Session, Depends(get_db)]


def _require_weekly_df(session: Session) -> tuple[Region, pd.DataFrame]:
    region = session.execute(
        select(Region).where(Region.code == NATIONAL)
    ).scalar_one_or_none()
    if region is None:
        raise ProblemDetailError(
            status_code=status.HTTP_409_CONFLICT,
            title="Database Not Loaded",
            detail="No regions found in database; run bootstrap or load-data first.",
        )
    df = fetch_weekly_dataframe(session, region_code=region.code)
    if df.empty:
        raise ProblemDetailError(
            status_code=status.HTTP_409_CONFLICT,
            title="No Observation Data",
            detail="No weekly case/weather records found in database.",
        )
    return region, df


def _resolve_origin_and_forcing(
    df: pd.DataFrame,
    origin: str | None,
    horizon_weeks: int,
    *,
    temp_delta_c: float = 0.0,
    rain_scale: float = 1.0,
) -> tuple[str, WeatherForcing, float]:
    """Validate origin against data range and build WeatherForcing over horizon."""
    dates = pd.to_datetime(df["week_start"])
    min_d = str(dates.iloc[0].date())
    max_d = str(dates.iloc[-1].date())

    if origin is None:
        valid_dates = df.loc[
            df["cases"].notna() & (~df["cases_is_interpolated"].astype(bool)), "week_start"
        ]
        if valid_dates.empty:
            raise ProblemDetailError(
                status_code=status.HTTP_409_CONFLICT,
                title="No Valid Origin",
                detail="No non-interpolated case observations available.",
            )
        # Pick an origin with enough horizon if available, else the latest valid minus horizon
        idx_cand = max(0, len(df) - 1 - horizon_weeks)
        origin_str = str(df.iloc[idx_cand]["week_start"])
    else:
        try:
            o_ts = pd.to_datetime(origin)
        except Exception as exc:
            raise ValueError(f"Invalid origin date: {origin!r}") from exc
        if o_ts < dates.iloc[0] or o_ts > dates.iloc[-1]:
            raise ValueError(
                f"Origin {origin} is outside available data range [{min_d}, {max_d}]"
            )
        origin_str = str(o_ts.date())

    matches = df.index[df["week_start"] == origin_str].tolist()
    if not matches:
        raise ValueError(f"Origin {origin_str} does not align with a weekly knot")
    start_idx = int(matches[0])
    end_idx = start_idx + horizon_weeks
    if end_idx >= len(df):
        raise ValueError(
            f"Origin {origin_str} + {horizon_weeks} weeks exceeds available data range ({max_d})"
        )

    sub = df.iloc[start_idx : end_idx + 1]
    t_knots = np.arange(len(sub), dtype=np.float64)
    forcing = WeatherForcing.from_arrays(
        t_knots=t_knots,
        temp_knots=sub["avg_temp"].to_numpy(dtype=np.float64),
        rain_knots=sub["rainfall"].to_numpy(dtype=np.float64),
        temp_delta_c=temp_delta_c,
        rain_scale=rain_scale,
    )
    return origin_str, forcing, float(sub["cases"].iloc[0] or 0.0)


SEASON_HOLDOUT_PATH = DEFAULT_BACKTEST_DIR / "season_holdout.json"


def _season_holdout_summary() -> dict[str, Any] | None:
    """Leave-one-season-out result written by scripts/run_season_holdout.py, if present."""
    if not SEASON_HOLDOUT_PATH.exists():
        return None
    raw = json.loads(SEASON_HOLDOUT_PATH.read_text(encoding="utf-8"))
    return {
        "mean_skill_vs_persistence": raw["mean_holdout_skill_vs_persistence"],
        "mean_skill_vs_seasonal_naive": raw["mean_holdout_skill_vs_seasonal_naive"],
        "per_season": [
            {
                "season": row["held_out_season"],
                "skill_vs_persistence": row["skill_vs_persistence"],
                "skill_vs_seasonal_naive": row["skill_vs_seasonal_naive"],
            }
            for row in raw["holdout"]
        ],
    }


def _latest_backtest_payload() -> dict[str, Any] | None:
    """Load the cached back-test for the default configuration, if any."""
    return load_cached_backtest(BacktestConfig(), DEFAULT_BACKTEST_DIR)


def _calibrate_at_origin(df: pd.DataFrame, origin_str: str, params: ModelParameters) -> (
    CalibrationResult
):
    """Recent-window calibration at origin using only rows with week_start <= origin."""
    hist = df.loc[pd.to_datetime(df["week_start"]) <= pd.to_datetime(origin_str)]
    return calibrate_beta0(
        hist, base_params=params, train_end=origin_str, **window_calibration_kwargs(params)
    )


def _calibrated_hindcast(
    df: pd.DataFrame,
    origin: str | None,
    horizon_weeks: int,
    *,
    temp_delta_c: float = 0.0,
    rain_scale: float = 1.0,
    step_h: float = 0.25,
    beta0: float | None = None,
) -> tuple[str, ModelParameters, WeatherForcing, OdeResult, float, CalibrationResult]:
    """Calibrate at origin, then integrate the model over the observed horizon weather.

    Returns (origin, fitted params, forcing, ODE result, kappa, calibration). The run starts
    from the calibrated state at the origin, so peak and burden are in reported cases.
    An explicit beta0 overrides the fitted transmission scale (what-if analysis).
    """
    origin_str, forcing, _ = _resolve_origin_and_forcing(
        df, origin, horizon_weeks, temp_delta_c=temp_delta_c, rain_scale=rain_scale
    )
    params = load_model_parameters()
    cal = _calibrate_at_origin(df, origin_str, params)
    y0 = cal.final_state.copy()
    y0[4] = 0.0
    fitted, ode_res = simulate_for_analysis(
        cal.beta0 if beta0 is None else beta0,
        params,
        forcing,
        float(horizon_weeks),
        step_h=step_h,
        y0=y0,
    )
    return origin_str, fitted, forcing, ode_res, float(cal.kappa_hat), cal


def _latest_calibrated_beta0(session: Session) -> float | None:
    """beta0 of the most recent persisted forecast run, if any."""
    run = session.execute(
        select(ModelRun)
        .where(ModelRun.run_type == "forecast")
        .order_by(ModelRun.created_at.desc())
        .limit(1)
    ).scalar_one_or_none()
    return None if run is None or run.beta0 is None else float(run.beta0)


@router.get("/health")
def health(db: DbDep) -> dict[str, Any]:
    """Check database connectivity and return service status."""
    db.execute(text("SELECT 1"))
    return {"status": "ok", "database": "connected", "code_version": CODE_VERSION}


# HEAD lets uptime checks and wait-on probe the API without a body. It is kept out of
# the OpenAPI schema so the GET route's operation id stays unique.
router.add_api_route("/health", health, methods=["HEAD"], include_in_schema=False)


@router.get("/regions")
def list_regions(db: DbDep) -> list[dict[str, Any]]:
    """Return all configured study regions and D1 limitation statements."""
    rows = db.execute(select(Region).order_by(Region.id)).scalars().all()
    return [
        {
            "id": r.id,
            "code": r.code,
            "name": r.name,
            "admin_level": r.admin_level,
            "weather_proxy": r.weather_proxy,
            "limitation_statement": r.limitation_statement,
        }
        for r in rows
    ]


@router.get("/data/cases")
def get_cases(
    db: DbDep,
    region: str = Query(default=NATIONAL),
    start_date: str | None = Query(default=None),
    end_date: str | None = Query(default=None),
) -> list[dict[str, Any]]:
    """Return stored weekly dengue cases with provenance source_id."""
    stmt = (
        select(DengueCase).join(Region).where(Region.code == region).order_by(DengueCase.week_start)
    )
    if start_date is not None:
        stmt = stmt.where(DengueCase.week_start >= pd.to_datetime(start_date).date())
    if end_date is not None:
        stmt = stmt.where(DengueCase.week_start <= pd.to_datetime(end_date).date())
    rows = db.execute(stmt).scalars().all()
    return [
        {
            "week_start": str(r.week_start),
            "reported_cases": r.reported_cases,
            "is_interpolated": r.is_interpolated,
            "case_definition": r.case_definition,
            "source_id": r.source_id,
        }
        for r in rows
    ]


@router.get("/data/weather")
def get_weather(
    db: DbDep,
    region: str = Query(default=NATIONAL),
    start_date: str | None = Query(default=None),
    end_date: str | None = Query(default=None),
) -> list[dict[str, Any]]:
    """Return stored weekly meteorological observations."""
    stmt = (
        select(WeatherData)
        .join(Region)
        .where(Region.code == region)
        .order_by(WeatherData.week_start)
    )
    if start_date is not None:
        stmt = stmt.where(WeatherData.week_start >= pd.to_datetime(start_date).date())
    if end_date is not None:
        stmt = stmt.where(WeatherData.week_start <= pd.to_datetime(end_date).date())
    rows = db.execute(stmt).scalars().all()
    return [
        {
            "week_start": str(r.week_start),
            "avg_temp": r.avg_temp,
            "rainfall": r.rainfall,
            "humidity": r.humidity,
            "is_interpolated": r.is_interpolated,
            "source_id": r.source_id,
        }
        for r in rows
    ]


@router.get("/data/quality")
def get_data_quality() -> dict[str, Any]:
    """Return generated data quality report."""
    if not QUALITY_REPORT_PATH.exists():
        raise ProblemDetailError(
            status_code=status.HTTP_404_NOT_FOUND,
            title="Quality Report Not Found",
            detail="Run data pipeline build before querying /data/quality.",
        )
    return json.loads(QUALITY_REPORT_PATH.read_text(encoding="utf-8"))  # type: ignore[no-any-return]


@router.post("/simulate")
def simulate_ode(req: SimulateRequest, db: DbDep) -> dict[str, Any]:
    """Run live Euler or RK4 ODE simulation over a validated horizon and forcing."""
    _, df = _require_weekly_df(db)
    origin_str, forcing, _ = _resolve_origin_and_forcing(
        df,
        req.origin,
        req.horizon_weeks,
        temp_delta_c=req.temp_delta_c,
        rain_scale=req.rain_scale,
    )
    params = load_model_parameters()
    if req.beta0 is not None:
        params = replace(params, beta0=req.beta0)
    i0 = params.seed_i0
    y0 = np.array([1.0 - i0, i0, 0.0, i0, 0.0], dtype=np.float64)

    def f(t: float, st: Any) -> Any:
        return rhs(t, st, params, forcing)

    solver = euler_solve if req.method == "euler" else rk4_solve
    res = solver(f, (0.0, float(req.horizon_weeks)), y0, req.step_h)
    stride = int(round(1.0 / req.step_h))
    weekly = res.states[::stride]
    q_w = np.diff(weekly[:, 4])

    return {
        "origin": origin_str,
        "method": req.method,
        "step_h": req.step_h,
        "horizon_weeks": req.horizon_weeks,
        "n_evals": res.n_evals,
        "weekly_incidence_fraction": [float(v) for v in q_w],
        "final_state": [float(v) for v in res.states[-1]],
    }


@router.get("/solver-study")
def get_solver_study() -> dict[str, Any]:
    """Return stored solver convergence study."""
    if not SOLVER_STUDY_PATH.exists():
        raise ProblemDetailError(
            status_code=status.HTTP_404_NOT_FOUND,
            title="Solver Study Not Found",
            detail="No stored solver_study.json found; POST /solver-study/run to generate.",
        )
    return json.loads(SOLVER_STUDY_PATH.read_text(encoding="utf-8"))  # type: ignore[no-any-return]


@router.post("/solver-study/run", status_code=status.HTTP_202_ACCEPTED)
def run_solver_study_job(db: DbDep) -> dict[str, Any]:
    """Execute solver study job and record status in model_runs."""
    region, df = _require_weekly_df(db)
    run_id = f"solver_study_{uuid.uuid4().hex[:8]}"
    run = ModelRun(
        run_id=run_id,
        region_id=region.id,
        run_type="solver_study",
        status="running",
        method="euler_vs_rk4",
        step_h=0.25,
        code_version=CODE_VERSION,
        params={},
    )
    db.add(run)
    db.flush()

    t_knots = np.arange(len(df), dtype=np.float64)
    forcing = WeatherForcing.from_arrays(
        t_knots=t_knots,
        temp_knots=df["avg_temp"].to_numpy(dtype=np.float64),
        rain_knots=df["rainfall"].to_numpy(dtype=np.float64),
    )
    study = run_dengue_solver_study(
        load_model_parameters(), forcing, float(min(51, len(df) - 1))
    )
    SOLVER_STUDY_PATH.parent.mkdir(parents=True, exist_ok=True)
    SOLVER_STUDY_PATH.write_text(json.dumps(study, indent=2), encoding="utf-8", newline="\n")
    run.status = "completed"
    run.params = {"n_regimes": len(study.get("regimes", []))}
    return {"run_id": run_id, "status": run.status, "output_path": str(SOLVER_STUDY_PATH)}


@router.get("/calibration/{run_id}")
def get_calibration_run(run_id: str, db: DbDep) -> dict[str, Any]:
    """Return stored calibration run metadata."""
    run = db.execute(select(ModelRun).where(ModelRun.run_id == run_id)).scalar_one_or_none()
    if run is None:
        raise ProblemDetailError(
            status_code=status.HTTP_404_NOT_FOUND,
            title="Run Not Found",
            detail=f"ModelRun {run_id!r} not found.",
        )
    return {
        "run_id": run.run_id,
        "region_id": run.region_id,
        "run_type": run.run_type,
        "status": run.status,
        "method": run.method,
        "step_h": run.step_h,
        "beta0": run.beta0,
        "reporting_frac": run.reporting_frac,
        "train_start": None if run.train_start is None else str(run.train_start),
        "train_end": None if run.train_end is None else str(run.train_end),
        "code_version": run.code_version,
        "params": run.params,
    }


@router.get("/calibration/{run_id}/trace")
def get_calibration_trace(run_id: str, db: DbDep) -> list[dict[str, Any]]:
    """Return Golden Section Search iteration trace for a stored run."""
    run = db.execute(select(ModelRun).where(ModelRun.run_id == run_id)).scalar_one_or_none()
    if run is None:
        raise ProblemDetailError(
            status_code=status.HTTP_404_NOT_FOUND,
            title="Run Not Found",
            detail=f"ModelRun {run_id!r} not found.",
        )
    return [
        {
            "iteration": t.iteration,
            "a": t.a,
            "b": t.b,
            "c": t.c,
            "d": t.d,
            "error_c": t.error_c,
            "error_d": t.error_d,
        }
        for t in sorted(run.calibration_traces, key=lambda x: x.iteration)
    ]


@router.post("/thresholds")
def compute_thresholds(req: ThresholdsRequest, db: DbDep) -> dict[str, Any]:
    """Compute critical transmission temperatures via Newton-Raphson and Bisection.

    Without an explicit beta0 the latest calibrated forecast beta0 is used.
    """
    params = load_model_parameters()
    beta0 = req.beta0 if req.beta0 is not None else _latest_calibrated_beta0(db)
    if beta0 is not None:
        params = replace(params, beta0=beta0)
    res = analyze_thresholds(params, tol=req.tol, rain_mm_week=req.rain_mm_week)
    beta0_used = params.beta0

    def _ser_cmp(cmp_obj: Any) -> dict[str, Any] | None:
        if cmp_obj is None:
            return None
        return {
            "newton_root": cmp_obj.newton_result.root,
            "newton_iterations": cmp_obj.newton_result.iterations,
            "newton_trace": [
                {"iteration": r.iteration, "x": r.x, "fx": r.fx, "dfx": r.dfx}
                for r in cmp_obj.newton_result.trace
            ],
            "bisection_root": cmp_obj.bisection_result.root,
            "bisection_iterations": cmp_obj.bisection_result.iterations,
            "bisection_trace": [
                {"iteration": r.iteration, "mid": r.mid, "f_mid": r.f_mid, "width": r.width}
                for r in cmp_obj.bisection_result.trace
            ],
        }

    return {
        "status": res.status,
        "beta0": beta0_used,
        "t_opt_c": res.t_opt_c,
        "max_r0_squared": res.max_r0_squared,
        "t_low_c": res.t_low_c,
        "t_high_c": res.t_high_c,
        "lower_comparison": _ser_cmp(res.lower_comparison),
        "upper_comparison": _ser_cmp(res.upper_comparison),
    }


@router.post("/peak")
def compute_peak(req: PeakRequest, db: DbDep) -> dict[str, Any]:
    """Locate primary incidence peak and secondary prevalence peak via Bisection."""
    _, df = _require_weekly_df(db)
    origin_str, params, forcing, ode_res, kappa, cal = _calibrated_hindcast(
        df, req.origin, req.horizon_weeks, step_h=req.step_h, beta0=req.beta0
    )
    peaks = detect_peaks(ode_res, params, forcing, kappa_hat=kappa)
    return {
        "origin": origin_str,
        "beta0": params.beta0,
        "kappa_hat": kappa,
        "status": peaks.status,
        "primary_peak_week": peaks.primary_peak_week,
        "primary_peak_cases": peaks.primary_peak_cases,
        "prevalence_status": peaks.prevalence_status,
        "prevalence_peak_week": peaks.prevalence_peak_week,
        "prevalence_peak_fraction": peaks.prevalence_peak_fraction,
    }


@router.post("/burden")
def compute_burden(req: BurdenRequest, db: DbDep) -> dict[str, Any]:
    """Compute Trapezoid, composite Simpson, and ODE cumulative burden + capacity duration."""
    _, df = _require_weekly_df(db)
    origin_str, params, forcing, ode_res, kappa, _ = _calibrated_hindcast(
        df, req.origin, req.horizon_weeks, step_h=req.step_h, beta0=req.beta0
    )
    burden = estimate_burden(
        ode_res,
        params,
        forcing,
        kappa_hat=kappa,
        capacity_per_week=req.capacity_per_week,
    )
    return {
        "origin": origin_str,
        "total_cases_trapezoid": burden.total_cases_trapezoid,
        "total_cases_simpson": burden.total_cases_simpson,
        "total_cases_ode_cumulative": burden.total_cases_ode_cumulative,
        "trapezoid_minus_ode": burden.trapezoid_minus_ode,
        "simpson_minus_ode": burden.simpson_minus_ode,
        "capacity_per_week": burden.capacity_per_week,
        "discrete_weeks_above_capacity": burden.discrete_weeks_above_capacity,
        "refined_weeks_above_capacity": burden.refined_weeks_above_capacity,
    }


@router.get("/forecast/latest")
def get_latest_forecast(db: DbDep) -> dict[str, Any]:
    """Return the latest persisted forecast run and its weekly predictions."""
    run = db.execute(
        select(ModelRun)
        .where(ModelRun.run_type == "forecast")
        .order_by(ModelRun.created_at.desc())
        .limit(1)
    ).scalar_one_or_none()
    if run is None:
        raise ProblemDetailError(
            status_code=status.HTTP_404_NOT_FOUND,
            title="No Forecast Found",
            detail="No stored forecast runs exist in database.",
        )
    return {
        "run_id": run.run_id,
        "forecast_origin": None if run.forecast_origin is None else str(run.forecast_origin),
        "weather_mode": run.weather_mode,
        "beta0": run.beta0,
        "reporting_frac": run.reporting_frac,
        "code_version": run.code_version,
        "params": run.params,
        "forecasts": [
            {
                "week_start": str(f.week_start),
                "predicted_cases": f.predicted_cases,
                "lower": f.lower,
                "upper": f.upper,
                "risk_level": f.risk_level,
            }
            for f in sorted(run.forecasts, key=lambda x: x.week_start)
        ],
    }


@router.post("/forecast")
def run_live_forecast(req: ForecastRequest, db: DbDep) -> dict[str, Any]:
    """Run a strictly causal forecast from origin over 4..12 weeks."""
    _, df = _require_weekly_df(db)
    valid_dates = df.loc[
        df["cases"].notna() & (~df["cases_is_interpolated"].astype(bool)), "week_start"
    ]
    origin_str = req.origin or str(valid_dates.iloc[-1])
    if origin_str not in set(df["week_start"]):
        raise ValueError(f"Origin {origin_str} not found in weekly dataset")

    fc = forecast(
        df,
        origin=origin_str,
        horizon_weeks=req.horizon_weeks,
        weather_mode=req.weather_mode,
        step_h=req.step_h,
        capacity=req.capacity_per_week,
        weather_history=fetch_weather_history(db),
    )
    origin_row = df.loc[df["week_start"] == origin_str].iloc[0]
    risk = evaluate_risk_level(
        current_cases=float(origin_row["cases"] or 0.0),
        predicted_cases=fc.predicted_cases,
        current_temp_c=float(origin_row["avg_temp"]),
        t_low_c=fc.thresholds.t_low_c,
        t_high_c=fc.thresholds.t_high_c,
    )

    bands_out: list[dict[str, Any]] = []
    bt_payload = _latest_backtest_payload()
    if bt_payload is not None:
        mode_recs = [r for r in bt_payload["records"] if r["mode"] == req.weather_mode]
        bands = compute_backtest_error_bands(
            mode_recs,
            origin=str(fc.origin.date()),
            predicted_cases=fc.predicted_cases.tolist(),
        )
        bands_out = [
            {
                "horizon": b.horizon,
                "label": b.label,
                "n_samples": b.n_samples,
                "lower": b.lower_bound,
                "upper": b.upper_bound,
            }
            for b in bands
        ]

    return {
        "origin": str(fc.origin.date()),
        "weather_mode": fc.weather_mode,
        "weather_mode_label": fc.weather_mode_label,
        "is_hindcast": fc.is_hindcast,
        "beta0": fc.calibration.beta0,
        "kappa_hat": fc.calibration.kappa_hat,
        "risk_level": risk.level,
        "risk_reasons": risk.reasons,
        "risk_growth_ratio": risk.growth_ratio,
        "risk_peak_capacity_ratio": risk.peak_capacity_ratio,
        "target_weeks": [str(tw.date()) for tw in fc.target_weeks],
        "predicted_cases": [float(v) for v in fc.predicted_cases],
        "error_bands": bands_out,
        "peak_status": fc.peaks.status,
        "primary_peak_week": fc.peaks.primary_peak_week,
        "primary_peak_cases": fc.peaks.primary_peak_cases,
        "burden_trapezoid": fc.burden.total_cases_trapezoid,
        "burden_simpson": fc.burden.total_cases_simpson,
        "burden_ode_cumulative": fc.burden.total_cases_ode_cumulative,
        "capacity_per_week": fc.burden.capacity_per_week,
        "discrete_weeks_above_capacity": fc.burden.discrete_weeks_above_capacity,
        "refined_weeks_above_capacity": fc.burden.refined_weeks_above_capacity,
    }


@router.post("/scenario")
def run_scenario(req: ScenarioRequest, db: DbDep) -> dict[str, Any]:
    """Compare baseline vs temperature/rainfall scenario over a horizon."""
    _, df = _require_weekly_df(db)
    origin_str, params, f_base, ode_base, kappa, cal = _calibrated_hindcast(
        df, req.origin, req.horizon_weeks, step_h=req.step_h
    )
    f_scen = replace(f_base, temp_delta_c=req.temp_delta_c, rain_scale=req.rain_scale)
    y0 = cal.final_state.copy()
    y0[4] = 0.0
    _, ode_scen = simulate_for_analysis(
        params.beta0, params, f_scen, float(req.horizon_weeks), step_h=req.step_h, y0=y0
    )
    stride = int(round(1.0 / req.step_h))
    q_base = kappa * np.diff(ode_base.states[::stride, 4])
    q_scen = kappa * np.diff(ode_scen.states[::stride, 4])

    p_base = detect_peaks(ode_base, params, f_base, kappa_hat=kappa)
    p_scen = detect_peaks(ode_scen, params, f_scen, kappa_hat=kappa)
    b_base = estimate_burden(
        ode_base, params, f_base, kappa_hat=kappa, capacity_per_week=req.capacity_per_week
    )
    b_scen = estimate_burden(
        ode_scen, params, f_scen, kappa_hat=kappa, capacity_per_week=req.capacity_per_week
    )

    o_ts = pd.to_datetime(origin_str)
    target_weeks = [
        str((o_ts + pd.Timedelta(weeks=k)).date()) for k in range(1, req.horizon_weeks + 1)
    ]
    return {
        "origin": origin_str,
        "beta0": params.beta0,
        "kappa_hat": kappa,
        "target_weeks": target_weeks,
        "baseline_cases": [float(v) for v in q_base],
        "scenario_cases": [float(v) for v in q_scen],
        "baseline_peak_week": p_base.primary_peak_week,
        "scenario_peak_week": p_scen.primary_peak_week,
        "baseline_burden_simpson": b_base.total_cases_simpson,
        "scenario_burden_simpson": b_scen.total_cases_simpson,
        "peak_week_diff": p_scen.primary_peak_week - p_base.primary_peak_week,
        "peak_cases_diff": p_scen.primary_peak_cases - p_base.primary_peak_cases,
        "burden_simpson_diff": b_scen.total_cases_simpson - b_base.total_cases_simpson,
    }


@router.get("/backtest/summary")
def get_backtest_summary(db: DbDep) -> dict[str, Any]:
    """Return latest stored back-test run summary and verdict."""
    run = db.execute(
        select(ModelRun)
        .where(ModelRun.run_type == "backtest")
        .order_by(ModelRun.created_at.desc())
        .limit(1)
    ).scalar_one_or_none()
    payload = _latest_backtest_payload()
    per_sh: list[dict[str, Any]] = []
    warning_skill: dict[str, Any] = {}
    if payload is not None:
        per_sh = payload.get("per_season_horizon", [])
        warning_skill = payload.get("warning_skill", {})

    if run is not None:
        return {
            "run_id": run.run_id,
            "status": run.status,
            "params": run.params,
            "per_season_horizon": per_sh,
            "warning_skill": warning_skill,
            "season_holdout": _season_holdout_summary(),
            "error_metrics": [
                {
                    "horizon_weeks": m.horizon_weeks,
                    "method": m.method,
                    "mae": m.mae,
                    "rmse": m.rmse,
                    "relative_error": m.relative_error,
                }
                for m in sorted(run.error_metrics, key=lambda x: (x.method, x.horizon_weeks))
            ],
        }
    if payload is None:
        raise ProblemDetailError(
            status_code=status.HTTP_404_NOT_FOUND,
            title="Backtest Not Found",
            detail="No back-test runs found in database or cache.",
        )
    return {
        "run_id": f"bt_{payload['config_hash'][:12]}",
        "status": "completed",
        "params": {
            "verdict": payload["verdict"],
            "seasons": payload["seasons"],
            "risk_timeline": payload.get("risk_timeline", {}),
        },
        "per_season_horizon": per_sh,
        "warning_skill": warning_skill,
        "season_holdout": _season_holdout_summary(),
        "error_metrics": payload["per_season_horizon"],
    }


@router.get("/backtest/origins")
def get_backtest_origins(db: DbDep) -> list[dict[str, Any]]:
    """Return available chronological back-test origins."""
    payload = _latest_backtest_payload()
    if payload is not None:
        return [
            {"season": int(o["season"]), "origin": str(o["origin"])}
            for o in payload.get("origin_summaries", [])
        ]
    _, df = _require_weekly_df(db)
    return [
        {"season": s, "origin": o}
        for s, o in select_backtest_origins(df, BacktestConfig())
    ]


@router.get("/backtest/compare")
def compare_backtest_origin(
    db: DbDep,
    origin: Annotated[str, Query()],
    weather_mode: Annotated[WeatherMode, Query()] = "climatology",
    horizon_weeks: Annotated[int, Query(ge=1, le=12)] = 12,
) -> dict[str, Any]:
    """Compare causal forecast at a past origin against actual observations and baselines."""
    _, df = _require_weekly_df(db)
    if origin not in set(df["week_start"]):
        raise ValueError(f"Origin {origin} not found in weekly dataset")

    fc = forecast(
        df,
        origin=origin,
        horizon_weeks=horizon_weeks,
        weather_mode=weather_mode,
        weather_history=fetch_weather_history(db),
    )
    pers = persistence_forecast(df, origin=origin, horizon_weeks=horizon_weeks)
    sn = seasonal_naive_forecast(df, origin=origin, horizon_weeks=horizon_weeks)

    lookup = df.set_index("week_start")
    actuals: list[float | None] = []
    valid_true: list[float] = []
    valid_pred: list[float] = []
    for idx, tw in enumerate(fc.target_weeks):
        tw_s = str(tw.date())
        val: float | None = None
        if tw_s in lookup.index:
            r = lookup.loc[tw_s]
            if pd.notna(r["cases"]) and not bool(r["cases_is_interpolated"]):
                val = float(r["cases"])
                valid_true.append(val)
                valid_pred.append(float(fc.predicted_cases[idx]))
        actuals.append(val)

    mae_val: float | None = None
    rmse_val: float | None = None
    rel_val: float | None = None
    if valid_true:
        yt = np.asarray(valid_true, dtype=np.float64)
        yp = np.asarray(valid_pred, dtype=np.float64)
        mae_val = num_mae(yt, yp)
        rmse_val = num_rmse(yt, yp)
        ge5 = yt >= 5.0
        if np.any(ge5):
            rel_val = float(np.mean(num_rel_err(yt[ge5], yp[ge5], zero_policy="raise")))

    return {
        "origin": origin,
        "weather_mode": weather_mode,
        "is_hindcast": fc.is_hindcast,
        "target_weeks": [str(tw.date()) for tw in fc.target_weeks],
        "predicted_cases": [float(v) for v in fc.predicted_cases],
        "actual_cases": actuals,
        "persistence": [float(v) for v in pers],
        "seasonal_naive": [float(v) for v in sn],
        "mae": mae_val,
        "rmse": rmse_val,
        "mean_relative_error_ge5": rel_val,
    }


@router.get("/backtest/runs/{run_id}")
def get_backtest_run(run_id: str, db: DbDep) -> dict[str, Any]:
    """Return a specific stored back-test run by run_id."""
    run = db.execute(
        select(ModelRun).where(ModelRun.run_id == run_id, ModelRun.run_type == "backtest")
    ).scalar_one_or_none()
    if run is None:
        raise ProblemDetailError(
            status_code=status.HTTP_404_NOT_FOUND,
            title="Backtest Run Not Found",
            detail=f"Backtest run {run_id!r} not found.",
        )
    return {
        "run_id": run.run_id,
        "status": run.status,
        "code_version": run.code_version,
        "params": run.params,
        "error_metrics": [
            {
                "horizon_weeks": m.horizon_weeks,
                "method": m.method,
                "mae": m.mae,
                "rmse": m.rmse,
                "relative_error": m.relative_error,
            }
            for m in sorted(run.error_metrics, key=lambda x: (x.method, x.horizon_weeks))
        ],
    }


@router.get("/risk/current")
def get_current_risk(db: DbDep) -> dict[str, Any]:
    """Return the latest persisted forecast risk level (heuristic, D12)."""
    run = db.execute(
        select(ModelRun)
        .where(ModelRun.run_type == "forecast")
        .order_by(ModelRun.created_at.desc())
        .limit(1)
    ).scalar_one_or_none()
    if run is None or not run.forecasts:
        raise ProblemDetailError(
            status_code=status.HTTP_404_NOT_FOUND,
            title="Risk Assessment Not Found",
            detail="No forecast run exists in database to derive current risk.",
        )
    sorted_fc = sorted(run.forecasts, key=lambda x: x.week_start)
    first_fc = sorted_fc[0]
    rules = load_risk_rules()
    df = fetch_weekly_dataframe(db)
    origin_str = str(run.forecast_origin) if run.forecast_origin is not None else ""
    reasons: list[str] = []
    growth_ratio: float | None = None
    peak_cap_ratio: float | None = None
    if not df.empty and origin_str in set(df["week_start"]):
        origin_row = df.loc[df["week_start"] == origin_str].iloc[0]
        th = analyze_thresholds(
            replace(load_model_parameters(), beta0=float(run.beta0))
            if run.beta0 is not None
            else load_model_parameters()
        )
        ra = evaluate_risk_level(
            current_cases=float(origin_row["cases"] or 0.0),
            predicted_cases=[f.predicted_cases for f in sorted_fc],
            current_temp_c=float(origin_row["avg_temp"]),
            t_low_c=th.t_low_c,
            t_high_c=th.t_high_c,
            rules=rules,
        )
        reasons = ra.reasons
        growth_ratio = ra.growth_ratio
        peak_cap_ratio = ra.peak_capacity_ratio
    return {
        "run_id": run.run_id,
        "forecast_origin": None if run.forecast_origin is None else str(run.forecast_origin),
        "risk_level": first_fc.risk_level,
        "reasons": reasons,
        "growth_ratio": growth_ratio,
        "peak_capacity_ratio": peak_cap_ratio,
        "capacity_per_week": rules.capacity_cases_per_week,
        "is_heuristic": True,
    }


@router.post("/methods/golden-section")
def method_golden_section(req: GoldenSectionRequest) -> dict[str, Any]:
    """Run from-scratch Golden Section Search with SciPy cross-check."""
    fn, _ = get_builtin_method_function(req.function_name)
    res = golden_section_search(fn, req.a, req.b, tol=req.tol, mode=req.mode)
    sp_x = scipy_golden_crosscheck(fn, req.a, req.b, req.mode)
    return {
        "x_opt": res.x_opt,
        "f_opt": res.f_opt,
        "iterations": res.iterations,
        "n_evals": res.n_evals,
        "scipy_x_opt": sp_x,
        "abs_diff": abs(res.x_opt - sp_x),
        "trace": [
            {"iteration": r.iteration, "a": r.a, "b": r.b, "c": r.c, "d": r.d}
            for r in res.trace
        ],
    }


@router.post("/methods/bisection")
def method_bisection(req: BisectionMethodRequest) -> dict[str, Any]:
    """Run from-scratch Bisection with SciPy cross-check."""
    fn, _ = get_builtin_method_function(req.function_name)
    res = bisection(fn, req.a, req.b, tol=req.tol)
    sp_root = scipy_root_brentq(fn, req.a, req.b)
    return {
        "root": res.root,
        "iterations": res.iterations,
        "scipy_root": sp_root,
        "abs_diff": abs(res.root - sp_root),
        "trace": [
            {"iteration": r.iteration, "a": r.a, "b": r.b, "mid": r.mid, "f_mid": r.f_mid}
            for r in res.trace
        ],
    }


@router.post("/methods/newton")
def method_newton(req: NewtonMethodRequest) -> dict[str, Any]:
    """Run from-scratch Newton-Raphson with SciPy cross-check."""
    fn, df = get_builtin_method_function(req.function_name)
    res = newton_raphson(fn, df, req.x0, tol=req.tol, max_iter=req.max_iter)
    sp_root = scipy_root_newton(fn, df, req.x0)
    return {
        "root": res.root,
        "iterations": res.iterations,
        "status": res.status,
        "scipy_root": sp_root,
        "abs_diff": abs(res.root - sp_root),
        "trace": [
            {"iteration": r.iteration, "x": r.x, "fx": r.fx, "dfx": r.dfx}
            for r in res.trace
        ],
    }


@router.post("/methods/interpolation")
def method_interpolation(req: InterpolationMethodRequest) -> dict[str, Any]:
    """Run from-scratch linear or Newton divided-difference interpolation with SciPy check."""
    if req.method == "linear":
        vals = [float(v) for v in linear_interpolate(req.x, req.y, req.xq)]
    else:
        tab = newton_divided_difference(req.x, req.y)
        vals = [float(tab.evaluate(float(q))) for q in req.xq]
    sp_vals = scipy_linear_interp(req.x, req.y, req.xq)
    diffs = [abs(a - b) for a, b in zip(vals, sp_vals, strict=True)]
    return {
        "method": req.method,
        "values": vals,
        "scipy_linear_values": sp_vals,
        "max_abs_diff_vs_linear": max(diffs) if diffs else 0.0,
    }


@router.post("/methods/integration")
def method_integration(req: IntegrationMethodRequest) -> dict[str, Any]:
    """Run from-scratch Trapezoid or composite Simpson integration with SciPy check."""
    if req.rule == "trapezoid":
        res = trapezoid(req.x, req.y)
        sp_val = scipy_integration_crosscheck(req.x, req.y, "trapezoid")
    else:
        res = simpson_composite(req.x, req.y)
        sp_val = scipy_integration_crosscheck(req.x, req.y, "simpson")
    return {
        "rule": req.rule,
        "value": res.value,
        "n_intervals": res.n_intervals,
        "scipy_value": sp_val,
        "abs_diff": abs(res.value - sp_val),
    }


@router.post("/methods/interpolation/dengue")
def method_interpolation_dengue(
    req: InterpolationDengueRequest, db: DbDep
) -> dict[str, Any]:
    """Demonstrate linear & Newton interpolation on a real flagged gap + Runge phenomenon."""
    _, df = _require_weekly_df(db)
    interp_idxs = df.index[df["cases_is_interpolated"].astype(bool)].tolist()
    if interp_idxs:
        mid_idx = int(interp_idxs[0])
    else:
        mid_idx = max(2, len(df) // 2)

    lo = max(0, mid_idx - 2)
    hi = min(len(df), lo + 6)
    win = df.iloc[lo:hi].reset_index(drop=True)

    valid = win.loc[~win["cases_is_interpolated"].astype(bool) & win["cases"].notna()]
    if len(valid) < 2:
        valid = win.loc[win["cases"].notna()]
    x_known = [float(i) for i in valid.index[:4]]
    y_known = [float(v) for v in valid["cases"].iloc[:4]]
    xq = [float(i) for i in range(len(win))]

    lin_vals = [float(v) for v in linear_interpolate(x_known, y_known, xq, out_of_range="clamp")]
    tab = newton_divided_difference(x_known, y_known)
    newt_vals = [float(tab.evaluate(q)) for q in xq]
    sp_vals = scipy_linear_interp(
        x_known, y_known, [min(max(q, x_known[0]), x_known[-1]) for q in xq]
    )

    rx = np.linspace(-1.0, 1.0, req.runge_degree + 1)
    ry = 1.0 / (1.0 + 25.0 * rx * rx)
    rtab = newton_divided_difference(rx, ry)
    rx_dense = np.linspace(-1.0, 1.0, 81)
    r_true = 1.0 / (1.0 + 25.0 * rx_dense * rx_dense)
    r_poly = np.array([rtab.evaluate(float(q)) for q in rx_dense], dtype=np.float64)

    return {
        "window_weeks": [str(w) for w in win["week_start"]],
        "stored_cases": [None if pd.isna(v) else float(v) for v in win["cases"]],
        "is_interpolated": [bool(v) for v in win["cases_is_interpolated"]],
        "linear_fill": lin_vals,
        "newton_fill": newt_vals,
        "scipy_linear_fill": sp_vals,
        "max_abs_diff_vs_scipy": max(abs(a - b) for a, b in zip(lin_vals, sp_vals, strict=True)),
        "divided_difference_table": tab.table.tolist(),
        "runge": {
            "degree": req.runge_degree,
            "x_dense": [float(v) for v in rx_dense],
            "y_true": [float(v) for v in r_true],
            "y_newton_poly": [float(v) for v in r_poly],
            "max_abs_error": float(np.max(np.abs(r_true - r_poly))),
        },
    }


@router.post("/methods/ode-compare")
def method_ode_compare(req: OdeCompareRequest, db: DbDep) -> dict[str, Any]:
    """Compare Euler vs RK4 across step sizes against SciPy DOP853 on the dengue model."""
    _, df = _require_weekly_df(db)
    origin_str, forcing, _ = _resolve_origin_and_forcing(df, req.origin, req.horizon_weeks)
    params = load_model_parameters()
    if req.beta0 is not None:
        params = replace(params, beta0=req.beta0)
    i0 = params.seed_i0
    y0 = np.array([1.0 - i0, i0, 0.0, i0, 0.0], dtype=np.float64)

    def f(t: float, st: Any) -> Any:
        return rhs(t, st, params, forcing)

    t_weekly = np.arange(0.0, float(req.horizon_weeks) + 1.0, 1.0, dtype=np.float64)
    ref_states = scipy_ode_dop853(f, (0.0, float(req.horizon_weeks)), y0, t_weekly)

    steps = [1.0 / (2**k) for k in range(4)]
    euler_series: list[dict[str, Any]] = []
    rk4_series: list[dict[str, Any]] = []
    euler_errs: list[float] = []
    rk4_errs: list[float] = []

    for h in steps:
        stride = int(round(1.0 / h))
        e_res = euler_solve(f, (0.0, float(req.horizon_weeks)), y0, h)
        r_res = rk4_solve(f, (0.0, float(req.horizon_weeks)), y0, h)
        e_w = e_res.states[::stride]
        r_w = r_res.states[::stride]
        e_err = float(np.max(np.abs(e_w - ref_states)))
        r_err = float(np.max(np.abs(r_w - ref_states)))
        euler_errs.append(max(e_err, 1e-16))
        rk4_errs.append(max(r_err, 1e-16))
        euler_series.append(
            {
                "h": h,
                "n_evals": e_res.n_evals,
                "max_abs_error": e_err,
                "weekly_infected": [float(v) for v in e_w[:, 1]],
            }
        )
        rk4_series.append(
            {
                "h": h,
                "n_evals": r_res.n_evals,
                "max_abs_error": r_err,
                "weekly_infected": [float(v) for v in r_w[:, 1]],
            }
        )

    e_ord = observed_order(steps, euler_errs)
    r_ord = observed_order(steps, rk4_errs)
    return {
        "origin": origin_str,
        "t_weeks": [float(v) for v in t_weekly],
        "scipy_dop853_infected": [float(v) for v in ref_states[:, 1]],
        "euler": euler_series,
        "rk4": rk4_series,
        "euler_observed_order": e_ord.slope,
        "rk4_observed_order": r_ord.slope,
        "rk4_finest_abs_diff_vs_scipy": rk4_errs[-1],
    }


@router.post("/methods/golden-section/dengue")
def method_golden_dengue(req: GoldenDengueRequest, db: DbDep) -> dict[str, Any]:
    """Run coarse unimodality scan + Golden Section Search on real dengue calibration SSE."""
    _, df = _require_weekly_df(db)
    params = load_model_parameters()
    win = window_calibration_kwargs(params)
    hist = df.loc[pd.to_datetime(df["week_start"]) <= pd.to_datetime(req.train_end)]
    cal = calibrate_beta0(
        hist,
        base_params=params,
        train_end=req.train_end,
        tol=req.tol,
        n_scan=17,
        step_h=0.25,
        **win,
    )
    prof = compute_identifiability_profile(
        hist,
        base_params=params,
        train_end=req.train_end,
        n_points=25,
        step_h=0.25,
        **win,
    )
    idx_min = int(np.argmin(prof.sse_values))
    sp_beta0 = float(prof.beta0_grid[idx_min])
    return {
        "train_end": req.train_end,
        "beta0_opt": cal.beta0,
        "kappa_hat": cal.kappa_hat,
        "sse_opt": cal.sse,
        "n_evals": cal.n_evals,
        "iterations": cal.iterations,
        "is_unimodal": cal.scan.is_unimodal_min,
        "n_local_minima": cal.scan.n_local_minima,
        "coarse_beta0": [float(v) for v in prof.beta0_grid],
        "coarse_sse": [float(v) for v in prof.sse_values],
        "scipy_grid_beta0": sp_beta0,
        "abs_diff_vs_grid": abs(cal.beta0 - sp_beta0),
        "trace": [
            {
                "iteration": r.iteration,
                "a": float(np.exp(r.a)),
                "b": float(np.exp(r.b)),
                "c": float(np.exp(r.c)),
                "d": float(np.exp(r.d)),
                "error_c": r.fc,
                "error_d": r.fd,
            }
            for r in cal.trace
        ],
    }


@router.post("/methods/thresholds-demo")
def method_thresholds_demo(req: ThresholdsDemoRequest, db: DbDep) -> dict[str, Any]:
    """Newton-Raphson vs Bisection on R0^2(T) - 1 = 0 with R0^2 curve and SciPy check."""
    params = load_model_parameters()
    beta0 = req.beta0 if req.beta0 is not None else _latest_calibrated_beta0(db)
    if beta0 is not None:
        params = replace(params, beta0=beta0)
    res = analyze_thresholds(params, tol=req.tol)

    temps = np.linspace(12.0, 40.0, 113)
    r0_minus_1 = [float(r0_squared(float(t), params)[0] - 1.0) for t in temps]

    def _ser(cmp_obj: Any) -> dict[str, Any] | None:
        if cmp_obj is None:
            return None
        lo = cmp_obj.bisection_result.trace[0].a
        hi = cmp_obj.bisection_result.trace[0].b
        sp_root = scipy_root_brentq(lambda t: r0_squared(t, params)[0] - 1.0, lo, hi)
        return {
            "newton_root": cmp_obj.newton_result.root,
            "bisection_root": cmp_obj.bisection_result.root,
            "scipy_brentq_root": sp_root,
            "abs_diff_vs_scipy": abs(cmp_obj.newton_result.root - sp_root),
            "newton_trace": [
                {"iteration": r.iteration, "x": r.x, "fx": r.fx, "dfx": r.dfx}
                for r in cmp_obj.newton_result.trace
            ],
            "bisection_trace": [
                {"iteration": r.iteration, "mid": r.mid, "f_mid": r.f_mid, "width": r.width}
                for r in cmp_obj.bisection_result.trace
            ],
        }

    return {
        "status": res.status,
        "beta0": params.beta0,
        "t_opt_c": res.t_opt_c,
        "max_r0_squared": res.max_r0_squared,
        "t_low_c": res.t_low_c,
        "t_high_c": res.t_high_c,
        "temps": [float(v) for v in temps],
        "r0_squared_minus_1": r0_minus_1,
        "lower": _ser(res.lower_comparison),
        "upper": _ser(res.upper_comparison),
    }


@router.post("/methods/peak-bisection")
def method_peak_bisection(req: PeakBisectionRequest, db: DbDep) -> dict[str, Any]:
    """Bisection peak detection on d(incidence)/dt = 0 with SciPy brentq cross-check."""
    _, df = _require_weekly_df(db)
    origin_str, params, forcing, ode_res, kappa, _ = _calibrated_hindcast(
        df, req.origin, req.horizon_weeks
    )
    peaks = detect_peaks(ode_res, params, forcing, kappa_hat=kappa, tol=req.tol)

    t_grid = np.linspace(0.0, float(req.horizon_weeks), req.horizon_weeks * 4 + 1)
    inc_vals: list[float] = []
    slope_vals: list[float] = []
    for t in t_grid:
        inc, dinc, _ = incidence_and_deriv(float(t), ode_res, params, forcing)
        inc_vals.append(float(kappa * inc))
        slope_vals.append(float(kappa * dinc))

    trace_rows: list[dict[str, Any]] = []
    sp_peak = peaks.primary_peak_week
    if peaks.all_incidence_peaks:
        best = max(peaks.all_incidence_peaks, key=lambda p: p.peak_reported_cases)
        if best.bisection_result is not None and best.bisection_result.trace:
            tr0 = best.bisection_result.trace[0]
            sp_peak = scipy_root_brentq(
                lambda tt: incidence_and_deriv(tt, ode_res, params, forcing)[1],
                tr0.a,
                tr0.b,
            )
            trace_rows = [
                {
                    "iteration": r.iteration,
                    "week_low": r.a,
                    "week_high": r.b,
                    "mid": r.mid,
                    "slope": r.f_mid,
                }
                for r in best.bisection_result.trace
            ]

    incidence_at_knot = bool(
        peaks.all_incidence_peaks
        and max(peaks.all_incidence_peaks, key=lambda p: p.peak_reported_cases).at_knot
    )

    # Secondary peak: dI/dt = beta_h s y - gamma i is continuous across weekly knots, so it
    # always gives a smooth sign change for Bisection even when the incidence peak sits on a knot.
    def di_dt(tt: float) -> float:
        return float(incidence_and_deriv(tt, ode_res, params, forcing)[2])

    prev_rows: list[dict[str, Any]] = []
    prev_scipy = peaks.prevalence_peak_week
    if peaks.all_prevalence_peaks:
        best_prev = max(peaks.all_prevalence_peaks, key=lambda p: p.peak_fraction_rate)
        if best_prev.bisection_result is not None and best_prev.bisection_result.trace:
            tp0 = best_prev.bisection_result.trace[0]
            prev_scipy = scipy_root_brentq(di_dt, tp0.a, tp0.b)
            prev_rows = [
                {
                    "iteration": r.iteration,
                    "week_low": r.a,
                    "week_high": r.b,
                    "mid": r.mid,
                    "slope": r.f_mid,
                }
                for r in best_prev.bisection_result.trace
            ]

    return {
        "origin": origin_str,
        "status": peaks.status,
        "peak_week": peaks.primary_peak_week,
        "peak_cases": peaks.primary_peak_cases,
        "peak_at_knot": incidence_at_knot,
        "scipy_brentq_peak_week": sp_peak,
        "abs_diff_vs_scipy": abs(peaks.primary_peak_week - sp_peak),
        "t_grid": [float(v) for v in t_grid],
        "incidence": inc_vals,
        "slope": slope_vals,
        "trace": trace_rows,
        "prevalence": {
            "status": peaks.prevalence_status,
            "peak_week": peaks.prevalence_peak_week,
            "scipy_brentq_peak_week": prev_scipy,
            "abs_diff_vs_scipy": abs(peaks.prevalence_peak_week - prev_scipy),
            "trace": prev_rows,
        },
    }


@router.post("/methods/integration/dengue")
def method_integration_dengue(req: IntegrationDengueRequest, db: DbDep) -> dict[str, Any]:
    """Compare Trapezoid, Simpson 1/3+3/8, ODE cumulative, and SciPy on dengue incidence."""
    _, df = _require_weekly_df(db)
    origin_str, params, forcing, ode_res, kappa, _ = _calibrated_hindcast(
        df, req.origin, req.horizon_weeks
    )
    burden = estimate_burden(
        ode_res, params, forcing, kappa_hat=kappa, capacity_per_week=req.capacity_per_week
    )
    t_weekly = ode_res.times[::4]
    rates = np.array(
        [kappa * incidence_and_deriv(float(tw), ode_res, params, forcing)[0] for tw in t_weekly],
        dtype=np.float64,
    )
    sp_trap = scipy_integration_crosscheck(t_weekly.tolist(), rates.tolist(), "trapezoid")
    sp_simp = scipy_integration_crosscheck(t_weekly.tolist(), rates.tolist(), "simpson")

    conv_rows: list[dict[str, Any]] = []
    for k in range(1, 5):
        n_int = req.horizon_weeks * k
        ts = np.linspace(0.0, float(req.horizon_weeks), n_int + 1)
        rs = np.array(
            [kappa * incidence_and_deriv(float(tw), ode_res, params, forcing)[0] for tw in ts],
            dtype=np.float64,
        )
        tv = trapezoid(ts, rs).value
        sv = simpson_composite(ts, rs).value
        conv_rows.append(
            {
                "n_intervals": n_int,
                "trapezoid_abs_err": abs(tv - burden.total_cases_ode_cumulative),
                "simpson_abs_err": abs(sv - burden.total_cases_ode_cumulative),
            }
        )

    return {
        "origin": origin_str,
        "t_weekly": [float(v) for v in t_weekly],
        "weekly_incidence": [float(v) for v in rates],
        "trapezoid_total": burden.total_cases_trapezoid,
        "simpson_total": burden.total_cases_simpson,
        "ode_cumulative_total": burden.total_cases_ode_cumulative,
        "scipy_trapezoid": sp_trap,
        "scipy_simpson": sp_simp,
        "abs_diff_trapezoid": abs(burden.total_cases_trapezoid - sp_trap),
        "abs_diff_simpson": abs(burden.total_cases_simpson - sp_simp),
        "convergence": conv_rows,
    }


@router.get("/methods/errors-worked")
def method_errors_worked(
    db: DbDep,
    origin: Annotated[str, Query()],
    weather_mode: Annotated[WeatherMode, Query()] = "climatology",
) -> dict[str, Any]:
    """Return worked per-week error arithmetic for a back-test origin."""
    cmp = compare_backtest_origin(db=db, origin=origin, weather_mode=weather_mode, horizon_weeks=12)
    rows: list[dict[str, Any]] = []
    for idx, tw in enumerate(cmp["target_weeks"]):
        act = cmp["actual_cases"][idx]
        pred = cmp["predicted_cases"][idx]
        abs_e = None if act is None else abs(act - pred)
        sq_e = None if act is None else (act - pred) ** 2
        rel_e = None if (act is None or act < 5.0) else abs(act - pred) / abs(act)
        rows.append(
            {
                "horizon": idx + 1,
                "target_week": tw,
                "actual": act,
                "predicted": pred,
                "abs_error": abs_e,
                "sq_error": sq_e,
                "rel_error_ge5": rel_e,
            }
        )
    return {
        "origin": origin,
        "weather_mode": weather_mode,
        "mae": cmp["mae"],
        "rmse": cmp["rmse"],
        "mean_relative_error_ge5": cmp["mean_relative_error_ge5"],
        "rows": rows,
    }


@router.get("/methods/map")
def method_map() -> list[dict[str, str]]:
    """Return the registry mapping each numerical method to code, dashboard use, and tests."""
    return [
        {
            "method": "Linear & Newton Divided-Difference Interpolation",
            "module": "dengue_ews.numerics.interpolation",
            "dashboard_use": "Causal <=2w gap filling & continuous weather forcing",
            "code_file": "src/dengue_ews/numerics/interpolation.py",
            "test_file": "tests/test_numerics_interpolation.py",
        },
        {
            "method": "Forward Euler & Classical RK4 ODE Solvers",
            "module": "dengue_ews.numerics.ode",
            "dashboard_use": "SIR/SI dengue simulation & solver convergence study",
            "code_file": "src/dengue_ews/numerics/ode.py",
            "test_file": "tests/test_numerics_ode.py",
        },
        {
            "method": "Golden Section Search & Unimodality Scan",
            "module": "dengue_ews.numerics.optimize",
            "dashboard_use": "Calibrating log(beta0) and locating T_opt of R0^2(T)",
            "code_file": "src/dengue_ews/numerics/optimize.py",
            "test_file": "tests/test_numerics_roots_opt.py",
        },
        {
            "method": "Newton-Raphson Root Finder",
            "module": "dengue_ews.numerics.roots",
            "dashboard_use": "Solving R0^2(T) - 1 = 0 for critical temperatures",
            "code_file": "src/dengue_ews/numerics/roots.py",
            "test_file": "tests/test_numerics_roots_opt.py",
        },
        {
            "method": "Bisection Root Finder",
            "module": "dengue_ews.numerics.roots",
            "dashboard_use": "Fractional peak week (d(inc)/dt = 0) & capacity crossings",
            "code_file": "src/dengue_ews/numerics/roots.py",
            "test_file": "tests/test_analysis.py",
        },
        {
            "method": "Trapezoid & Composite Simpson 1/3 + 3/8",
            "module": "dengue_ews.numerics.integration",
            "dashboard_use": "Total outbreak burden cross-checked with ODE state C",
            "code_file": "src/dengue_ews/numerics/integration.py",
            "test_file": "tests/test_numerics_integration.py",
        },
        {
            "method": "Gaussian Elimination with Partial Pivoting",
            "module": "dengue_ews.numerics.linear",
            "dashboard_use": "Fitting the provincial forecast (ridge normal equations)",
            "code_file": "src/dengue_ews/numerics/linear.py",
            "test_file": "tests/test_regional.py",
        },
        {
            "method": "Error Measures & Log-Log Order Fit",
            "module": "dengue_ews.numerics.errors",
            "dashboard_use": "Back-test MAE, RMSE, relative error (>=5), solver orders",
            "code_file": "src/dengue_ews/numerics/errors.py",
            "test_file": "tests/test_numerics_errors.py",
        },
    ]
