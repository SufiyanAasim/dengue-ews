"""Threshold (Newton-Raphson), Peak (Bisection), and Burden (Integration) analyzers."""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Literal

import numpy as np
from numpy.typing import NDArray

from dengue_ews.model.forcing import WeatherForcing
from dengue_ews.model.rhs import rhs
from dengue_ews.model.traits import (
    ModelParameters,
    biting_rate_a,
    humidity_multiplier,
    r0_squared,
    rainfall_multiplier,
    transmission_prob_b,
)
from dengue_ews.numerics.integration import simpson_composite, trapezoid
from dengue_ews.numerics.ode import OdeResult, rk4_solve, rk4_step_trace
from dengue_ews.numerics.optimize import golden_section_search
from dengue_ews.numerics.roots import (
    BisectionResult,
    NewtonResult,
    bisection,
    newton_raphson,
)

ThresholdStatus = Literal["sustained_transmission", "no_sustained_transmission"]
PeakStatus = Literal["peak_found", "peak_beyond_horizon", "already_past_peak"]


@dataclass(frozen=True)
class ThresholdRootComparison:
    """Newton-Raphson vs Bisection comparison for one R0^2(T) - 1 = 0 root."""

    root_type: Literal["lower", "upper"]
    newton_result: NewtonResult
    bisection_result: BisectionResult
    newton_errors_per_iter: list[float]
    bisection_errors_per_iter: list[float]


@dataclass(frozen=True)
class ThresholdAnalysisResult:
    """Complete critical-temperature threshold analysis (M5, D7)."""

    status: ThresholdStatus
    calibrated_beta0: float
    t_opt_c: float
    max_r0_squared: float
    t_low_c: float | None
    t_high_c: float | None
    lower_comparison: ThresholdRootComparison | None
    upper_comparison: ThresholdRootComparison | None
    weekly_above_threshold: list[bool]
    note: str


@dataclass(frozen=True)
class PeakCandidate:
    """Single detected local peak along the simulation horizon."""

    peak_week: float
    peak_fraction_rate: float
    peak_reported_cases: float
    at_knot: bool
    bisection_result: BisectionResult | None


@dataclass(frozen=True)
class PeakAnalysisResult:
    """Primary (incidence) and secondary (prevalence) peak detection results (M6, D2)."""

    status: PeakStatus
    primary_peak_week: float
    primary_peak_cases: float
    all_incidence_peaks: list[PeakCandidate]
    prevalence_status: PeakStatus
    prevalence_peak_week: float
    prevalence_peak_fraction: float
    all_prevalence_peaks: list[PeakCandidate]


@dataclass(frozen=True)
class BurdenAnalysisResult:
    """Burden integration and hospital-capacity duration results (M7, D10)."""

    total_cases_trapezoid: float
    total_cases_simpson: float
    total_cases_ode_cumulative: float
    trapezoid_minus_ode: float
    simpson_minus_ode: float
    capacity_per_week: float
    discrete_weeks_above_capacity: int
    refined_weeks_above_capacity: float
    crossing_weeks: list[float]


def analyze_thresholds(
    params: ModelParameters,
    weekly_temps_c: list[float] | NDArray[np.float64] | None = None,
    *,
    tol: float = 1e-6,
    rain_mm_week: float = 0.0,
) -> ThresholdAnalysisResult:
    """Solve R0^2(T) - 1 = 0 by Newton-Raphson & Bisection on each side of T_opt (D7)."""
    # Joint positive thermal domain across a, b, c, PDR, lf
    t_min = max(
        params.a_params.T0,
        params.b_params.T0,
        params.c_params.T0,
        params.pdr_params.T0,
        params.lf_params.T0,
    ) + 1e-3
    t_max = min(
        params.a_params.Tm,
        params.b_params.Tm,
        params.c_params.Tm,
        params.pdr_params.Tm,
        params.lf_params.Tm,
    ) - 1e-3

    opt = golden_section_search(
        lambda t: r0_squared(t, params, rain_mm_week=rain_mm_week)[0],
        t_min,
        t_max,
        tol=1e-6,
        mode="max",
    )
    t_opt = opt.x_opt
    max_r0_sq = opt.f_opt

    temps_arr = (
        np.asarray(weekly_temps_c, dtype=np.float64)
        if weekly_temps_c is not None
        else np.array([], dtype=np.float64)
    )
    note = (
        "Critical temperatures depend directly on the calibrated transmission scale "
        f"beta0={params.beta0:.5f}."
    )

    if max_r0_sq <= 1.0:
        return ThresholdAnalysisResult(
            status="no_sustained_transmission",
            calibrated_beta0=params.beta0,
            t_opt_c=t_opt,
            max_r0_squared=max_r0_sq,
            t_low_c=None,
            t_high_c=None,
            lower_comparison=None,
            upper_comparison=None,
            weekly_above_threshold=[False] * int(temps_arr.size),
            note=note,
        )

    def g(t: float) -> float:
        return r0_squared(t, params, rain_mm_week=rain_mm_week)[0] - 1.0

    def dg(t: float) -> float:
        return r0_squared(t, params, rain_mm_week=rain_mm_week)[1]

    def _solve_side(
        side: Literal["lower", "upper"],
        a_b: float,
        b_b: float,
        guess: float,
    ) -> ThresholdRootComparison:
        bis_res = bisection(g, a_b, b_b, tol=tol, max_iter=100)
        nr_res = newton_raphson(g, dg, guess, tol=tol, max_iter=50)
        ref = bis_res.root
        nr_errs = [abs(r.x - ref) for r in nr_res.trace]
        bis_errs = [abs(r.mid - ref) for r in bis_res.trace]
        return ThresholdRootComparison(
            root_type=side,
            newton_result=nr_res,
            bisection_result=bis_res,
            newton_errors_per_iter=nr_errs,
            bisection_errors_per_iter=bis_errs,
        )

    low_guess = 0.5 * (t_min + t_opt)
    high_guess = 0.5 * (t_opt + t_max)
    low_cmp = _solve_side("lower", t_min, t_opt, low_guess)
    high_cmp = _solve_side("upper", t_opt, t_max, high_guess)

    t_low = (
        low_cmp.newton_result.root
        if low_cmp.newton_result.converged
        else low_cmp.bisection_result.root
    )
    t_high = (
        high_cmp.newton_result.root
        if high_cmp.newton_result.converged
        else high_cmp.bisection_result.root
    )

    flags = [
        bool(np.isfinite(t) and t_low <= float(t) <= t_high)
        for t in temps_arr
    ]
    return ThresholdAnalysisResult(
        status="sustained_transmission",
        calibrated_beta0=params.beta0,
        t_opt_c=t_opt,
        max_r0_squared=max_r0_sq,
        t_low_c=float(t_low),
        t_high_c=float(t_high),
        lower_comparison=low_cmp,
        upper_comparison=high_cmp,
        weekly_above_threshold=flags,
        note=note,
    )


def state_at_time(
    t: float,
    ode_res: OdeResult,
    params: ModelParameters,
    forcing: WeatherForcing,
) -> NDArray[np.float64]:
    """Evaluate state at arbitrary t via one extra RK4 step from nearest earlier grid point."""
    t0 = float(ode_res.times[0])
    t_end = float(ode_res.times[-1])
    t_val = float(t)
    if t_val < t0 - 1e-12 or t_val > t_end + 1e-12:
        raise ValueError(f"Query time t={t_val} outside ODE solution span [{t0}, {t_end}]")
    t_val = min(max(t_val, t0), t_end)

    idx = int(np.floor((t_val - t0) / ode_res.step_size))
    idx = min(max(idx, 0), len(ode_res.times) - 1)
    t_grid = float(ode_res.times[idx])
    dt = t_val - t_grid
    if dt <= 1e-13:
        return np.asarray(ode_res.states[idx], dtype=np.float64).copy()

    def f(tt: float, st: NDArray[np.float64]) -> NDArray[np.float64]:
        return rhs(tt, st, params, forcing)

    trace = rk4_step_trace(f, t_grid, ode_res.states[idx], dt, t_max=t_val)
    return trace.y_next


def incidence_and_deriv(
    t: float,
    ode_res: OdeResult,
    params: ModelParameters,
    forcing: WeatherForcing,
    *,
    knot_side: Literal["left", "right"] = "right",
) -> tuple[float, float, float]:
    """Return (incidence, d(incidence)/dt, dI/dt) at time t using piecewise knot slopes."""
    st = state_at_time(t, ode_res, params, forcing)
    s = float(st[0])
    y = float(st[3])

    t_val = min(max(float(t), forcing.t_min), forcing.t_max)
    knots = forcing.t_knots
    # Determine piecewise-linear knot interval for dT/dt and dR_lag/dt
    if knot_side == "left" and t_val > forcing.t_min:
        k_idx = int(np.searchsorted(knots, t_val, side="left")) - 1
    else:
        k_idx = int(np.searchsorted(knots, t_val, side="right")) - 1
    k_idx = min(max(k_idx, 0), len(knots) - 2)

    dt_knot = float(knots[k_idx + 1] - knots[k_idx])
    dtemp_dt = float(forcing.temp_knots[k_idx + 1] - forcing.temp_knots[k_idx]) / dt_knot

    temp_c = forcing.temperature(t_val)
    rain_lag = forcing.lagged_rainfall(t_val)
    a, da_dT = biting_rate_a(temp_c, params)
    b, db_dT = transmission_prob_b(temp_c, params)
    m_rain = rainfall_multiplier(rain_lag, params.kappa_r, params.r_half_mm_week)

    dm_dt = 0.0
    if params.kappa_r != 0.0 and rain_lag > 0.0:
        t_lag = t_val - float(forcing.rain_lag_weeks)
        if t_lag > forcing.t_min and t_lag < forcing.t_max:
            rk = int(np.searchsorted(knots, t_lag, side="right")) - 1
            rk = min(max(rk, 0), len(knots) - 2)
            dr_dt = (
                float(forcing.rain_knots[rk + 1] - forcing.rain_knots[rk])
                * forcing.rain_scale
                / float(knots[rk + 1] - knots[rk])
            )
            dm_dr = (
                params.kappa_r
                * params.r_half_mm_week
                / ((rain_lag + params.r_half_mm_week) ** 2)
            )
            dm_dt = dm_dr * dr_dt

    # Humidity multiplier (same factor as rhs.transmission_rates) and its time derivative.
    m_hum = 1.0
    dmh_dt = 0.0
    if params.humidity_kappa != 0.0 and forcing.humidity_knots is not None:
        hum = forcing.humidity(t_val)
        m_hum = humidity_multiplier(hum, params.humidity_kappa, params.humidity_half)
        dhum_dt = float(forcing.humidity_knots[k_idx + 1] - forcing.humidity_knots[k_idx]) / dt_knot
        dmh_dt = (
            params.humidity_kappa
            * params.humidity_half
            / ((hum + params.humidity_half) ** 2)
            * dhum_dt
        )

    beta_h = params.beta0 * a * b * m_rain * m_hum
    dbeta_h_dt = params.beta0 * (
        (da_dT * b + a * db_dT) * dtemp_dt * m_rain * m_hum
        + a * b * dm_dt * m_hum
        + a * b * m_rain * dmh_dt
    )

    deriv = rhs(t_val, st, params, forcing)
    ds_dt = float(deriv[0])
    di_dt = float(deriv[1])
    dy_dt = float(deriv[3])

    inc = beta_h * s * y
    dinc_dt = dbeta_h_dt * s * y + beta_h * ds_dt * y + beta_h * s * dy_dt
    return float(inc), float(dinc_dt), float(di_dt)


def _scan_and_bisect_peaks(
    val_and_deriv: object,  # Callable[[float, Literal["left", "right"]], tuple[float, float]]
    t_start: float,
    t_end: float,
    knots: NDArray[np.float64],
    *,
    kappa_scale: float,
    scan_step: float = 0.25,
    tol: float = 1e-6,
) -> tuple[PeakStatus, list[PeakCandidate]]:
    """Scan piecewise-smooth subintervals and knots for + to - derivative sign changes."""
    from collections.abc import Callable

    fn: Callable[[float, Literal["left", "right"]], tuple[float, float]] = val_and_deriv  # type: ignore[assignment]
    peaks: list[PeakCandidate] = []

    # Check each smooth knot interval [k_a, k_b]
    interior_knots = [float(k) for k in knots if t_start < float(k) < t_end]
    boundaries = [t_start] + interior_knots + [t_end]
    eps = 1e-7

    for b_idx in range(len(boundaries) - 1):
        seg_a = boundaries[b_idx]
        seg_b = boundaries[b_idx + 1]
        n_sub = max(1, int(round((seg_b - seg_a) / scan_step)))
        pts = np.linspace(seg_a + eps, seg_b - eps, n_sub + 1)
        for p_idx in range(len(pts) - 1):
            p_l = float(pts[p_idx])
            p_r = float(pts[p_idx + 1])
            _, d_l = fn(p_l, "right")
            _, d_r = fn(p_r, "right")
            if d_l > 0.0 and d_r < 0.0:
                bis = bisection(lambda tt: fn(tt, "right")[1], p_l, p_r, tol=tol, max_iter=80)
                v_pk, _ = fn(bis.root, "right")
                peaks.append(
                    PeakCandidate(
                        peak_week=bis.root,
                        peak_fraction_rate=v_pk,
                        peak_reported_cases=kappa_scale * v_pk,
                        at_knot=False,
                        bisection_result=bis,
                    )
                )

        # Check kink right at interior knot seg_b if not last segment
        if b_idx < len(boundaries) - 2:
            _, d_left = fn(seg_b - eps, "left")
            _, d_right = fn(seg_b + eps, "right")
            if d_left > 0.0 and d_right < 0.0:
                v_k, _ = fn(seg_b, "right")
                peaks.append(
                    PeakCandidate(
                        peak_week=seg_b,
                        peak_fraction_rate=v_k,
                        peak_reported_cases=kappa_scale * v_k,
                        at_knot=True,
                        bisection_result=None,
                    )
                )

    if peaks:
        return "peak_found", peaks

    # No interior maximum: the largest value over the horizon is at one of its ends.
    _, d_end = fn(t_end - eps, "left")
    v_end, _ = fn(t_end, "left")
    v_start, _ = fn(t_start, "right")
    if d_end > 0.0 and v_end >= v_start:
        return "peak_beyond_horizon", [
            PeakCandidate(t_end, v_end, kappa_scale * v_end, False, None)
        ]
    return "already_past_peak", [
        PeakCandidate(t_start, v_start, kappa_scale * v_start, False, None)
    ]


def detect_peaks(
    ode_res: OdeResult,
    params: ModelParameters,
    forcing: WeatherForcing,
    *,
    kappa_hat: float,
    tol: float = 1e-6,
) -> PeakAnalysisResult:
    """Locate primary incidence peak (d(inc)/dt = 0) and secondary prevalence peak (dI/dt = 0)."""
    t_start = float(ode_res.times[0])
    t_end = float(ode_res.times[-1])

    def inc_fn(t: float, side: Literal["left", "right"]) -> tuple[float, float]:
        inc, dinc, _ = incidence_and_deriv(t, ode_res, params, forcing, knot_side=side)
        return inc, dinc

    def prev_fn(t: float, side: Literal["left", "right"]) -> tuple[float, float]:
        st = state_at_time(t, ode_res, params, forcing)
        _, _, di_dt = incidence_and_deriv(t, ode_res, params, forcing, knot_side=side)
        return float(st[1]), di_dt

    inc_status, inc_peaks = _scan_and_bisect_peaks(
        inc_fn, t_start, t_end, forcing.t_knots, kappa_scale=kappa_hat, tol=tol
    )
    prev_status, prev_peaks = _scan_and_bisect_peaks(
        prev_fn, t_start, t_end, forcing.t_knots, kappa_scale=1.0, tol=tol
    )

    best_inc = max(inc_peaks, key=lambda p: p.peak_reported_cases)
    best_prev = max(prev_peaks, key=lambda p: p.peak_fraction_rate)

    return PeakAnalysisResult(
        status=inc_status,
        primary_peak_week=best_inc.peak_week,
        primary_peak_cases=best_inc.peak_reported_cases,
        all_incidence_peaks=inc_peaks,
        prevalence_status=prev_status,
        prevalence_peak_week=best_prev.peak_week,
        prevalence_peak_fraction=best_prev.peak_fraction_rate,
        all_prevalence_peaks=prev_peaks,
    )


def estimate_burden(
    ode_res: OdeResult,
    params: ModelParameters,
    forcing: WeatherForcing,
    *,
    kappa_hat: float,
    capacity_per_week: float,
    tol: float = 1e-5,
) -> BurdenAnalysisResult:
    """Integrate reported incidence (Trapezoid & Simpson) and compute duration above capacity."""
    if capacity_per_week < 0.0:
        raise ValueError(f"capacity_per_week must be non-negative, got {capacity_per_week}")

    # Sample at weekly knots (or ode_res.times if sub-weekly; weekly knots match reported scale)
    stride = int(round(1.0 / ode_res.step_size))
    t_weekly = ode_res.times[::stride]
    s_weekly = ode_res.states[::stride]

    rates_weekly = np.array(
        [
            kappa_hat
            * incidence_and_deriv(float(tw), ode_res, params, forcing)[0]
            for tw in t_weekly
        ],
        dtype=np.float64,
    )
    trap_res = trapezoid(t_weekly, rates_weekly)
    simp_res = simpson_composite(t_weekly, rates_weekly)
    ode_cum = float(kappa_hat * (s_weekly[-1, 4] - s_weekly[0, 4]))

    discrete_above = int(np.sum(rates_weekly > capacity_per_week))

    # Refined fractional duration above capacity via Bisection on fine grid
    t_fine = ode_res.times
    inc_fine = np.array(
        [
            kappa_hat * incidence_and_deriv(float(tf), ode_res, params, forcing)[0]
            - capacity_per_week
            for tf in t_fine
        ],
        dtype=np.float64,
    )

    def _excess(tt: float) -> float:
        return (
            kappa_hat * incidence_and_deriv(tt, ode_res, params, forcing)[0]
            - capacity_per_week
        )

    crossings: list[float] = []
    for k in range(len(t_fine) - 1):
        v0 = float(inc_fine[k])
        v1 = float(inc_fine[k + 1])
        if v0 == 0.0:
            crossings.append(float(t_fine[k]))
        elif v0 * v1 < 0.0:
            bis = bisection(_excess, float(t_fine[k]), float(t_fine[k + 1]), tol=tol, max_iter=60)
            crossings.append(bis.root)
    if float(inc_fine[-1]) == 0.0:
        crossings.append(float(t_fine[-1]))

    # Compute total duration above capacity by integrating indicator over
    # intervals split at crossings
    pts = sorted(set([float(t_fine[0])] + crossings + [float(t_fine[-1])]))
    refined_dur = 0.0
    for k in range(len(pts) - 1):
        mid = 0.5 * (pts[k] + pts[k + 1])
        if _excess(mid) > 0.0:
            refined_dur += pts[k + 1] - pts[k]

    return BurdenAnalysisResult(
        total_cases_trapezoid=trap_res.value,
        total_cases_simpson=simp_res.value,
        total_cases_ode_cumulative=ode_cum,
        trapezoid_minus_ode=trap_res.value - ode_cum,
        simpson_minus_ode=simp_res.value - ode_cum,
        capacity_per_week=capacity_per_week,
        discrete_weeks_above_capacity=discrete_above,
        refined_weeks_above_capacity=refined_dur,
        crossing_weeks=crossings,
    )


def simulate_for_analysis(
    beta0: float,
    base_params: ModelParameters,
    forcing: WeatherForcing,
    t_end: float,
    *,
    step_h: float = 0.25,
    y0: NDArray[np.float64] | None = None,
) -> tuple[ModelParameters, OdeResult]:
    """Run RK4 over [0, t_end] from y0 (default: small seed) for peak/burden analysis."""
    cand = replace(base_params, beta0=float(beta0))
    if y0 is None:
        i0 = cand.seed_i0
        init = np.array([1.0 - i0, i0, 0.0, i0, 0.0], dtype=np.float64)
    else:
        init = np.asarray(y0, dtype=np.float64).copy()

    def f(tt: float, st: NDArray[np.float64]) -> NDArray[np.float64]:
        return rhs(tt, st, cand, forcing)

    return cand, rk4_solve(f, (0.0, t_end), init, step_h)
