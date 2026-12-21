"""Leakage-proof compartmental dengue forecaster (D4, D6, D11)."""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any, Literal

import numpy as np
import pandas as pd
from numpy.typing import NDArray

from dengue_ews.model.analysis import (
    BurdenAnalysisResult,
    PeakAnalysisResult,
    ThresholdAnalysisResult,
    analyze_thresholds,
    detect_peaks,
    estimate_burden,
)
from dengue_ews.model.calibration import (
    CalibrationResult,
    beta0_for_r0_squared,
    calibrate_beta0,
)
from dengue_ews.model.forcing import WeatherForcing
from dengue_ews.model.rhs import rhs
from dengue_ews.model.traits import ModelParameters, load_model_parameters
from dengue_ews.numerics.ode import OdeResult, rk4_solve

WeatherMode = Literal["observed", "climatology", "persistence"]
CalibrationMode = Literal["window", "full"]


@dataclass(frozen=True)
class WindowCalibrationConfig:
    """Settings of the recent-window calibration used by forecasts (see DECISIONS D16).

    beta0 is fitted on the last `window_weeks` weeks before the origin, week weights decay
    geometrically with age, and a ridge prior pulls log(beta0) towards the value that gives
    R0^2(reference_temp_c) = prior_r0_squared. The search interval is the prior value
    times exp(+-half_range_log).
    """

    window_weeks: int = 8
    decay: float = 0.4
    prior_r0_squared: float = 0.4
    reference_temp_c: float = 28.0
    prior_weight: float = 0.03
    half_range_log: float = 1.2
    climatology_years: int = 10


DEFAULT_WINDOW_CONFIG = WindowCalibrationConfig()


def window_calibration_kwargs(
    params: ModelParameters, cfg: WindowCalibrationConfig = DEFAULT_WINDOW_CONFIG
) -> dict[str, Any]:
    """Keyword arguments for calibrate_beta0 / compute_identifiability_profile (window mode)."""
    beta_ref = cfg.prior_r0_squared * beta0_for_r0_squared(1.0, cfg.reference_temp_c, params)
    log_ref = float(np.log(beta_ref))
    return {
        "beta0_bounds": (
            float(np.exp(log_ref - cfg.half_range_log)),
            float(np.exp(log_ref + cfg.half_range_log)),
        ),
        "window_weeks": cfg.window_weeks,
        "decay": cfg.decay,
        "prior_log_beta0": log_ref,
        "prior_weight": cfg.prior_weight,
    }


@dataclass(frozen=True)
class ForecastResult:
    """Output of a single forecast origin run."""

    origin: pd.Timestamp
    horizon_weeks: int
    weather_mode: WeatherMode
    weather_mode_label: str
    is_hindcast: bool
    climatology_fallback: bool
    train_end: pd.Timestamp
    target_weeks: list[pd.Timestamp]
    predicted_cases: NDArray[np.float64]
    future_temp_c: NDArray[np.float64]
    future_rain_mm: NDArray[np.float64]
    future_humidity_pct: NDArray[np.float64] | None
    origin_state: NDArray[np.float64]
    calibration: CalibrationResult
    ode_result: OdeResult
    peaks: PeakAnalysisResult
    burden: BurdenAnalysisResult
    thresholds: ThresholdAnalysisResult


def _build_future_weather(
    table: pd.DataFrame,
    hist_raw: pd.DataFrame,
    origin_ts: pd.Timestamp,
    horizon_weeks: int,
    weather_mode: WeatherMode,
    weather_history: pd.DataFrame | None = None,
    climatology_years: int = 10,
) -> tuple[
    list[pd.Timestamp],
    NDArray[np.float64],
    NDArray[np.float64],
    NDArray[np.float64] | None,
    bool,
]:
    """Construct future weather arrays for target weeks origin+1 .. origin+horizon_weeks."""
    target_weeks = [origin_ts + pd.Timedelta(weeks=k) for k in range(1, horizon_weeks + 1)]
    has_hum = "humidity" in hist_raw.columns and hist_raw["humidity"].notna().all()

    if weather_mode == "observed":
        ws_all = pd.to_datetime(table["week_start"])
        lookup = table.assign(_ws=ws_all).set_index("_ws")
        temps = np.empty(horizon_weeks, dtype=np.float64)
        rains = np.empty(horizon_weeks, dtype=np.float64)
        hums = np.empty(horizon_weeks, dtype=np.float64) if has_hum else None
        for idx, tw in enumerate(target_weeks):
            if tw not in lookup.index:
                raise ValueError(
                    f"Observed weather mode requires row for target week {tw.date()}"
                )
            row = lookup.loc[tw]
            if isinstance(row, pd.DataFrame):
                row = row.iloc[0]
            temps[idx] = float(row["avg_temp"])
            rains[idx] = float(row["rainfall"])
            if hums is not None:
                hums[idx] = float(row["humidity"])
        return target_weeks, temps, rains, hums, False

    if weather_mode == "persistence":
        last_row = hist_raw.iloc[-1]
        temps = np.full(horizon_weeks, float(last_row["avg_temp"]), dtype=np.float64)
        rains = np.full(horizon_weeks, float(last_row["rainfall"]), dtype=np.float64)
        hums = (
            np.full(horizon_weeks, float(last_row["humidity"]), dtype=np.float64)
            if has_hum
            else None
        )
        return target_weeks, temps, rains, hums, False

    if weather_mode == "climatology":
        origin_iso_year = int(origin_ts.isocalendar().year)
        # Long-run record when available (last `climatology_years` full years before the
        # origin year); otherwise the study table. Strictly earlier years only: the origin
        # year's own weather never enters climatology.
        source = hist_raw if weather_history is None else weather_history
        src_iso_year = pd.to_datetime(source["week_start"]).dt.isocalendar().year.astype(int)
        keep = src_iso_year < origin_iso_year
        if weather_history is not None:
            keep = keep & (src_iso_year >= origin_iso_year - climatology_years)
        prior = source.loc[keep].copy()
        has_hum = has_hum and "humidity" in prior.columns
        if prior.empty:
            last_row = hist_raw.iloc[-1]
            temps = np.full(horizon_weeks, float(last_row["avg_temp"]), dtype=np.float64)
            rains = np.full(horizon_weeks, float(last_row["rainfall"]), dtype=np.float64)
            hums = (
                np.full(horizon_weeks, float(last_row["humidity"]), dtype=np.float64)
                if has_hum
                else None
            )
            return target_weeks, temps, rains, hums, True

        prior_iso = pd.to_datetime(prior["week_start"]).dt.isocalendar()
        prior["_iso_week"] = prior_iso.week.astype(int)

        temps = np.empty(horizon_weeks, dtype=np.float64)
        rains = np.empty(horizon_weeks, dtype=np.float64)
        hums = np.empty(horizon_weeks, dtype=np.float64) if has_hum else None

        for idx, tw in enumerate(target_weeks):
            tw_week = int(tw.isocalendar().week)
            sub = prior.loc[prior["_iso_week"] == tw_week]
            if sub.empty and tw_week == 53:
                sub = prior.loc[prior["_iso_week"] == 52]
            if sub.empty:
                sub = prior
            temps[idx] = float(sub["avg_temp"].mean())
            rains[idx] = float(sub["rainfall"].mean())
            if hums is not None:
                hums[idx] = float(sub["humidity"].mean())
        return target_weeks, temps, rains, hums, False

    raise ValueError(f"Unsupported weather_mode: {weather_mode!r}")


def forecast(
    table: pd.DataFrame,
    *,
    origin: str | pd.Timestamp,
    horizon_weeks: int = 12,
    weather_mode: WeatherMode = "climatology",
    base_params: ModelParameters | None = None,
    train_start: str | pd.Timestamp | None = None,
    beta0_bounds: tuple[float, float] = (0.05, 3.0),
    n_scan: int = 25,
    tol: float = 1e-4,
    step_h: float = 0.25,
    capacity: float = 500.0,
    precomputed_calibration: CalibrationResult | None = None,
    calibration_mode: CalibrationMode = "window",
    window_config: WindowCalibrationConfig = DEFAULT_WINDOW_CONFIG,
    weather_history: pd.DataFrame | None = None,
) -> ForecastResult:
    """Generate a strictly causal dengue forecast from origin over 1..horizon_weeks.

    calibration_mode="window" (default) fits beta0 and kappa on the recent window described
    by window_config; "full" is the original whole-history fit from a small seed, kept for
    comparison. weather_history (week_start, avg_temp, rainfall, humidity), when given,
    supplies the long-run record for climatology.
    """
    if horizon_weeks < 1:
        raise ValueError("horizon_weeks must be >= 1")
    if weather_mode not in ("observed", "climatology", "persistence"):
        raise ValueError(f"Invalid weather_mode: {weather_mode!r}")

    params = load_model_parameters() if base_params is None else base_params
    origin_ts = pd.to_datetime(origin)
    ws_all = pd.to_datetime(table["week_start"])

    # Strict causality: calibration and climatology see ONLY rows with week_start <= origin
    hist_raw = (
        table.loc[ws_all <= origin_ts]
        .sort_values("week_start")
        .reset_index(drop=True)
    )
    if len(hist_raw) < 3:
        raise ValueError(
            f"Insufficient history <= origin {origin_ts.date()} ({len(hist_raw)} rows)"
        )

    if precomputed_calibration is not None:
        cal = precomputed_calibration
    elif calibration_mode == "window":
        cal = calibrate_beta0(
            hist_raw,
            base_params=params,
            train_end=origin_ts,
            n_scan=n_scan,
            tol=tol,
            step_h=step_h,
            **window_calibration_kwargs(params, window_config),
        )
    elif calibration_mode == "full":
        cal = calibrate_beta0(
            hist_raw,
            base_params=params,
            train_end=origin_ts,
            train_start=train_start,
            beta0_bounds=beta0_bounds,
            n_scan=n_scan,
            tol=tol,
            step_h=step_h,
        )
    else:
        raise ValueError(f"Invalid calibration_mode: {calibration_mode!r}")
    fitted_params = replace(params, beta0=cal.beta0)

    target_weeks, f_temp, f_rain, f_hum, clim_fallback = _build_future_weather(
        table,
        hist_raw,
        origin_ts,
        horizon_weeks,
        weather_mode,
        weather_history=weather_history,
        climatology_years=window_config.climatology_years,
    )

    # Prepend up to lag_weeks of known historical weather so early horizon weeks
    # use real lagged rainfall
    k_hist = min(params.lag_weeks, len(hist_raw) - 1)
    hist_tail = hist_raw.iloc[len(hist_raw) - 1 - k_hist :]
    t_knots = np.arange(-k_hist, horizon_weeks + 1, dtype=np.float64)
    temp_knots = np.concatenate([hist_tail["avg_temp"].to_numpy(dtype=np.float64), f_temp])
    rain_knots = np.concatenate([hist_tail["rainfall"].to_numpy(dtype=np.float64), f_rain])

    hum_knots: NDArray[np.float64] | None = None
    if (
        f_hum is not None
        and "humidity" in hist_tail.columns
        and hist_tail["humidity"].notna().all()
    ):
        hum_knots = np.concatenate([hist_tail["humidity"].to_numpy(dtype=np.float64), f_hum])

    horizon_forcing = WeatherForcing.from_arrays(
        t_knots=t_knots,
        temp_knots=temp_knots,
        rain_knots=rain_knots,
        rain_lag_weeks=params.lag_weeks,
        humidity_knots=hum_knots,
    )

    # Reset cumulative incidence state C=0 at origin so C(w) tracks horizon incidence
    y0_horizon = cal.final_state.copy()
    y0_horizon[4] = 0.0

    def f(t: float, st: NDArray[np.float64]) -> NDArray[np.float64]:
        return rhs(t, st, fitted_params, horizon_forcing)

    ode_res = rk4_solve(f, (0.0, float(horizon_weeks)), y0_horizon, step_h)
    stride = int(round(1.0 / step_h))
    weekly_states = ode_res.states[::stride]
    q_horizon = np.diff(weekly_states[:, 4])
    predicted_cases = cal.kappa_hat * q_horizon

    peaks = detect_peaks(ode_res, fitted_params, horizon_forcing, kappa_hat=cal.kappa_hat)
    burden = estimate_burden(
        ode_res,
        fitted_params,
        horizon_forcing,
        kappa_hat=cal.kappa_hat,
        capacity_per_week=capacity,
    )
    thresholds = analyze_thresholds(fitted_params, weekly_temps_c=f_temp)

    is_hindcast = weather_mode == "observed"
    mode_label = "hindcast" if is_hindcast else weather_mode

    return ForecastResult(
        origin=origin_ts,
        horizon_weeks=horizon_weeks,
        weather_mode=weather_mode,
        weather_mode_label=mode_label,
        is_hindcast=is_hindcast,
        climatology_fallback=clim_fallback,
        train_end=origin_ts,
        target_weeks=target_weeks,
        predicted_cases=predicted_cases,
        future_temp_c=f_temp,
        future_rain_mm=f_rain,
        future_humidity_pct=f_hum,
        origin_state=cal.final_state.copy(),
        calibration=cal,
        ode_result=ode_res,
        peaks=peaks,
        burden=burden,
        thresholds=thresholds,
    )
