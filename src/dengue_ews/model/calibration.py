"""Model calibration via Golden Section Search on log(beta0) and closed-form kappa (D3)."""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import Any

import numpy as np
import pandas as pd
from numpy.typing import NDArray

from dengue_ews.model.forcing import WeatherForcing
from dengue_ews.model.rhs import rhs, transmission_rates
from dengue_ews.model.traits import ModelParameters, r0_squared
from dengue_ews.numerics.ode import rk4_solve
from dengue_ews.numerics.optimize import (
    GoldenSectionTraceRow,
    UnimodalityScanResult,
    golden_section_search,
    unimodality_scan,
)


@dataclass(frozen=True)
class CalibrationResult:
    """Complete output of a single calibration run."""

    beta0: float
    log_beta0: float
    kappa_hat: float
    rho: float | None
    physically_inconsistent: bool
    sse: float
    rmse_train: float
    n_train_obs: int
    n_evals: int
    iterations: int
    converged: bool
    bracket_log_beta0: tuple[float, float]
    bracket_reason: str
    scan: UnimodalityScanResult
    trace: list[GoldenSectionTraceRow]
    final_state: NDArray[np.float64]
    simulated_cases: NDArray[np.float64]
    observed_cases: NDArray[np.float64]
    valid_mask: NDArray[np.bool_]
    mode: str = "full"


@dataclass(frozen=True)
class IdentifiabilityProfile:
    """Profile of SSE E(beta0) and 5%-above-minimum interval width."""

    beta0_grid: NDArray[np.float64]
    sse_values: NDArray[np.float64]
    min_sse: float
    within_5pct_bounds: tuple[float, float]
    within_5pct_width: float
    within_5pct_log_ratio: float


def simulate_weekly_fractions(
    *,
    beta0: float,
    base_params: ModelParameters,
    forcing: WeatherForcing,
    n_weeks: int,
    step_h: float = 0.25,
    y0: NDArray[np.float64] | None = None,
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """Simulate [s, i, r, y, C] over n_weeks and return (Q_w, final_state)."""
    cand = replace(base_params, beta0=float(beta0))
    if y0 is None:
        i0 = cand.seed_i0
        init_state = np.array([1.0 - i0, i0, 0.0, i0, 0.0], dtype=np.float64)
    else:
        init_state = np.asarray(y0, dtype=np.float64)

    t_end = float(n_weeks - 1)
    if t_end <= 0.0:
        raise ValueError("Need at least 2 weeks to compute weekly incidence Q_w = C(w+1) - C(w)")

    def f(t: float, st: NDArray[np.float64]) -> NDArray[np.float64]:
        return rhs(t, st, cand, forcing)

    res = rk4_solve(f, (0.0, t_end), init_state, step_h)
    stride = int(round(1.0 / step_h))
    weekly_states = res.states[::stride]
    q_w = np.diff(weekly_states[:, 4])
    return q_w, res.states[-1].copy()


def closed_form_kappa_and_sse(
    q_w: NDArray[np.float64],
    obs_w: NDArray[np.float64],
    valid_mask: NDArray[np.bool_],
    weights: NDArray[np.float64] | None = None,
) -> tuple[float, float]:
    """Closed-form (weighted) least-squares scale and SSE on valid weeks.

    kappa_hat = sum(w*Q*obs) / sum(w*Q^2), clipped at 0, and SSE = sum(w*(kappa*Q - obs)^2).
    With weights=None every valid week has weight 1 (ordinary least squares).
    """
    q_v = q_w[valid_mask]
    o_v = obs_w[valid_mask]
    if q_v.size == 0:
        raise ValueError("No valid non-interpolated training observations available")
    w_v = np.ones_like(q_v) if weights is None else np.asarray(weights)[valid_mask]

    # Rescale Q before squaring: incidence fractions can be ~1e-12, whose squares underflow.
    q_scale = float(np.max(np.abs(q_v)))
    if q_scale <= 1e-300:
        return 0.0, float(np.sum(w_v * o_v * o_v))
    q_n = q_v / q_scale
    denom = float(np.sum(w_v * q_n * q_n))
    kappa_n = max(0.0, float(np.sum(w_v * q_n * o_v)) / denom)
    resid = kappa_n * q_n - o_v
    sse = float(np.sum(w_v * resid * resid))
    return kappa_n / q_scale, sse


# Seed fraction for recent-window calibration. It is small enough that s stays ~1 over the
# window plus a 12-week horizon, i.e. the model runs in its linear (no-depletion) regime,
# matching the negligible-susceptible-depletion assumption for a 241M population.
WINDOW_SEED_FRACTION = 1e-12


def quasi_stationary_seed(
    temp_c: float,
    params: ModelParameters,
    i0: float,
    *,
    rain_mm_week: float = 0.0,
) -> NDArray[np.float64]:
    """Initial state [s, i, r, y, C] on the dominant eigenvector of the linearised system.

    Near the disease-free state the infected subsystem is d(i, y)/dt = J (i, y) with
    J = [[-gamma, beta_h], [beta_v, -mu]]. Its dominant eigenvalue is
    lambda = (-(gamma + mu) + sqrt((gamma - mu)^2 + 4 beta_h beta_v)) / 2 and the matching
    eigenvector has y / i = beta_v / (lambda + mu). Starting there removes the artificial
    transient of an arbitrary (i0, y0 = i0) seed, so a short training window is usable.
    """
    forcing = WeatherForcing.from_arrays(
        t_knots=[0.0, 1.0], temp_knots=[temp_c, temp_c], rain_knots=[rain_mm_week, rain_mm_week]
    )
    beta_h, beta_v, mu = transmission_rates(0.0, params, forcing)
    gamma = params.gamma_per_week
    disc = (gamma - mu) ** 2 + 4.0 * beta_h * beta_v
    lam = 0.5 * (-(gamma + mu) + float(np.sqrt(disc)))
    ratio = beta_v / (lam + mu) if (lam + mu) > 0.0 else 0.0
    y0 = max(ratio * i0, 1e-3 * i0)
    return np.array([1.0 - i0, i0, 0.0, y0, 0.0], dtype=np.float64)


def beta0_for_r0_squared(target_r0_sq: float, temp_c: float, params: ModelParameters) -> float:
    """Return beta0 giving R0^2(temp_c) = target (R0^2 is proportional to beta0)."""
    unit, _ = r0_squared(temp_c, replace(params, beta0=1.0))
    if unit <= 0.0:
        raise ValueError(f"R0^2 is zero at {temp_c} C; cannot define a reference beta0")
    return float(target_r0_sq / unit)


def prepare_training_window(
    table: pd.DataFrame,
    *,
    train_end: str | pd.Timestamp,
    train_start: str | pd.Timestamp | None = None,
    window_weeks: int | None = None,
) -> tuple[WeatherForcing, NDArray[np.float64], NDArray[np.bool_], int]:
    """Slice canonical table strictly to [train_start, train_end] (no look-ahead).

    With window_weeks=W only the last W + 1 weekly knots (W incidence observations) are kept.
    """
    ws = pd.to_datetime(table["week_start"])
    end_ts = pd.to_datetime(train_end)
    mask = ws <= end_ts
    if train_start is not None:
        mask = mask & (ws >= pd.to_datetime(train_start))

    sub = table.loc[mask].sort_values("week_start").reset_index(drop=True)
    if window_weeks is not None:
        if window_weeks < 2:
            raise ValueError(f"window_weeks must be >= 2, got {window_weeks}")
        sub = sub.iloc[max(0, len(sub) - window_weeks - 1) :].reset_index(drop=True)
    if len(sub) < 3:
        raise ValueError(f"Training window has fewer than 3 weeks ({len(sub)})")

    n_weeks = len(sub)
    t_knots = np.arange(n_weeks, dtype=np.float64)
    hum_knots = (
        sub["humidity"].to_numpy(dtype=np.float64)
        if "humidity" in sub.columns and sub["humidity"].notna().all()
        else None
    )
    forcing = WeatherForcing.from_arrays(
        t_knots=t_knots,
        temp_knots=sub["avg_temp"].to_numpy(dtype=np.float64),
        rain_knots=sub["rainfall"].to_numpy(dtype=np.float64),
        rain_lag_weeks=0,
        humidity_knots=hum_knots,
    )
    # Q_w = C(w+1) - C(w) aligns with weeks 1 .. n_weeks - 1
    obs_w = pd.to_numeric(sub["cases"], errors="coerce").to_numpy(dtype=np.float64)[1:]
    is_interp = sub["cases_is_interpolated"].to_numpy(dtype=bool)[1:]
    valid_mask = np.isfinite(obs_w) & (~is_interp)
    if not np.any(valid_mask):
        raise ValueError("No non-interpolated finite case observations in training window")
    return forcing, obs_w, valid_mask, n_weeks


@dataclass(frozen=True)
class CalibrationProblem:
    """Training data and objective E(log beta0) shared by calibration and profiling."""

    forcing: WeatherForcing
    observed: NDArray[np.float64]
    observed_clean: NDArray[np.float64]
    valid_mask: NDArray[np.bool_]
    weights: NDArray[np.float64]
    n_weeks: int
    y0: NDArray[np.float64] | None
    normaliser: float
    prior_log_beta0: float | None
    prior_weight: float
    base_params: ModelParameters
    step_h: float

    @property
    def mode(self) -> str:
        return "full" if self.y0 is None else "window"

    def simulate(self, beta0: float) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
        return simulate_weekly_fractions(
            beta0=beta0,
            base_params=self.base_params,
            forcing=self.forcing,
            n_weeks=self.n_weeks,
            step_h=self.step_h,
            y0=self.y0,
        )

    def objective(self, log_b: float) -> float:
        q_w, _ = self.simulate(math.exp(log_b))
        _, sse = closed_form_kappa_and_sse(q_w, self.observed_clean, self.valid_mask, self.weights)
        penalty = 0.0
        if self.prior_weight > 0.0 and self.prior_log_beta0 is not None:
            penalty = self.prior_weight * (log_b - self.prior_log_beta0) ** 2
        return sse / self.normaliser + penalty


def build_calibration_problem(
    table: pd.DataFrame,
    *,
    base_params: ModelParameters,
    train_end: str | pd.Timestamp,
    train_start: str | pd.Timestamp | None = None,
    step_h: float = 0.25,
    window_weeks: int | None = None,
    decay: float = 1.0,
    prior_log_beta0: float | None = None,
    prior_weight: float = 0.0,
) -> CalibrationProblem:
    """Assemble the calibration objective (see calibrate_beta0 for the two modes)."""
    if not 0.0 < decay <= 1.0:
        raise ValueError(f"decay must be in (0, 1], got {decay}")
    if prior_weight < 0.0 or (prior_weight > 0.0 and prior_log_beta0 is None):
        raise ValueError("prior_weight > 0 requires prior_log_beta0")

    forcing, obs_w, valid_mask, n_weeks = prepare_training_window(
        table, train_end=train_end, train_start=train_start, window_weeks=window_weeks
    )
    forcing = replace(forcing, rain_lag_weeks=base_params.lag_weeks)

    y0: NDArray[np.float64] | None = None
    if window_weeks is not None:
        y0 = quasi_stationary_seed(
            forcing.temperature(0.0),
            base_params,
            WINDOW_SEED_FRACTION,
            rain_mm_week=forcing.lagged_rainfall(0.0),
        )
    ages = np.arange(obs_w.size - 1, -1, -1, dtype=np.float64)
    weights = decay**ages
    obs_clean = np.where(valid_mask, obs_w, 0.0)
    normaliser = 1.0
    if prior_weight > 0.0:
        normaliser = max(float(np.sum(weights[valid_mask] * obs_clean[valid_mask] ** 2)), 1e-9)
    return CalibrationProblem(
        forcing=forcing,
        observed=obs_w,
        observed_clean=obs_clean,
        valid_mask=valid_mask,
        weights=weights,
        n_weeks=n_weeks,
        y0=y0,
        normaliser=normaliser,
        prior_log_beta0=prior_log_beta0,
        prior_weight=prior_weight,
        base_params=base_params,
        step_h=step_h,
    )


def calibrate_beta0(
    table: pd.DataFrame,
    *,
    base_params: ModelParameters,
    train_end: str | pd.Timestamp,
    train_start: str | pd.Timestamp | None = None,
    beta0_bounds: tuple[float, float] = (0.05, 3.0),
    n_scan: int = 25,
    tol: float = 1e-4,
    step_h: float = 0.25,
    window_weeks: int | None = None,
    decay: float = 1.0,
    prior_log_beta0: float | None = None,
    prior_weight: float = 0.0,
) -> CalibrationResult:
    """Calibrate log(beta0) via coarse unimodality scan + Golden Section Search (D3).

    Default (window_weeks=None): the whole history is simulated from the small seed i0 and the
    plain SSE E(beta0) is minimised. Forecasting uses the recent-window mode instead:
      * only the last window_weeks weeks are fitted, starting on the quasi-stationary
        eigenvector (see quasi_stationary_seed),
      * week w (age a weeks before train_end) gets weight decay**a,
      * the objective is the weighted SSE divided by sum(w*obs^2) plus a ridge penalty
        prior_weight * (log beta0 - prior_log_beta0)^2 that keeps beta0 identifiable when
        the window holds few or no cases.
    In window mode the model runs in its linear regime, so only kappa * seed is identified and
    the reporting fraction rho = kappa / N_h is reported as None.
    """
    if beta0_bounds[0] <= 0.0 or beta0_bounds[0] >= beta0_bounds[1]:
        raise ValueError(f"Invalid beta0_bounds: {beta0_bounds}")
    prob = build_calibration_problem(
        table,
        base_params=base_params,
        train_end=train_end,
        train_start=train_start,
        step_h=step_h,
        window_weeks=window_weeks,
        decay=decay,
        prior_log_beta0=prior_log_beta0,
        prior_weight=prior_weight,
    )
    eval_sse = prob.objective
    valid_mask = prob.valid_mask
    obs_clean = prob.observed_clean

    log_lo = math.log(beta0_bounds[0])
    log_hi = math.log(beta0_bounds[1])
    scan = unimodality_scan(eval_sse, log_lo, log_hi, n=n_scan)

    if scan.is_unimodal_min:
        b_lo, b_hi = log_lo, log_hi
        reason = "Unimodal coarse scan; full log(beta0) bracket retained"
    else:
        idx_min = int(np.argmin(scan.grid_f))
        i_lo = max(0, idx_min - 2)
        i_hi = min(scan.n_points - 1, idx_min + 2)
        if i_lo == i_hi:
            i_lo = max(0, i_hi - 1)
        b_lo = float(scan.grid_x[i_lo])
        b_hi = float(scan.grid_x[i_hi])
        reason = (
            f"Coarse scan detected {scan.n_local_minima} local minima; "
            f"bracketed global minimum basin around beta0={math.exp(scan.min_x):.4f}"
        )

    gs = golden_section_search(eval_sse, b_lo, b_hi, tol=tol, mode="min")
    beta0_opt = math.exp(gs.x_opt)
    q_opt, final_state = prob.simulate(beta0_opt)
    kappa_hat, _ = closed_form_kappa_and_sse(q_opt, obs_clean, valid_mask, prob.weights)
    resid_opt = kappa_hat * q_opt[valid_mask] - obs_clean[valid_mask]
    sse_opt = float(np.sum(resid_opt * resid_opt))
    rho: float | None = kappa_hat / base_params.population_nh if prob.mode == "full" else None
    n_obs = int(np.sum(valid_mask))
    rmse_train = math.sqrt(sse_opt / n_obs)

    return CalibrationResult(
        beta0=beta0_opt,
        log_beta0=gs.x_opt,
        kappa_hat=kappa_hat,
        rho=rho,
        physically_inconsistent=bool(rho is not None and rho > 1.0),
        sse=sse_opt,
        rmse_train=rmse_train,
        n_train_obs=n_obs,
        n_evals=scan.n_points + gs.n_evals,
        iterations=gs.iterations,
        converged=gs.converged,
        bracket_log_beta0=(b_lo, b_hi),
        bracket_reason=reason,
        scan=scan,
        trace=gs.trace,
        final_state=final_state,
        simulated_cases=kappa_hat * q_opt,
        observed_cases=prob.observed,
        valid_mask=valid_mask,
        mode=prob.mode,
    )


def compute_identifiability_profile(
    table: pd.DataFrame,
    *,
    base_params: ModelParameters,
    train_end: str | pd.Timestamp,
    train_start: str | pd.Timestamp | None = None,
    beta0_bounds: tuple[float, float] = (0.05, 3.0),
    n_points: int = 41,
    step_h: float = 0.25,
    window_weeks: int | None = None,
    decay: float = 1.0,
    prior_log_beta0: float | None = None,
    prior_weight: float = 0.0,
) -> IdentifiabilityProfile:
    """Evaluate the objective E(beta0) on a log grid and the <= 5%-above-minimum region."""
    prob = build_calibration_problem(
        table,
        base_params=base_params,
        train_end=train_end,
        train_start=train_start,
        step_h=step_h,
        window_weeks=window_weeks,
        decay=decay,
        prior_log_beta0=prior_log_beta0,
        prior_weight=prior_weight,
    )
    beta_grid = np.exp(np.linspace(math.log(beta0_bounds[0]), math.log(beta0_bounds[1]), n_points))
    sse_vals = np.array([prob.objective(math.log(float(b0))) for b0 in beta_grid])

    min_sse = float(np.min(sse_vals))
    within = beta_grid[sse_vals <= 1.05 * min_sse]
    lo_b = float(within[0])
    hi_b = float(within[-1])
    return IdentifiabilityProfile(
        beta0_grid=beta_grid,
        sse_values=sse_vals,
        min_sse=min_sse,
        within_5pct_bounds=(lo_b, hi_b),
        within_5pct_width=hi_b - lo_b,
        within_5pct_log_ratio=math.log(hi_b / lo_b) if lo_b > 0 else 0.0,
    )


def run_sensitivity_analysis(
    table: pd.DataFrame,
    *,
    base_params: ModelParameters,
    train_end: str | pd.Timestamp,
    train_start: str | pd.Timestamp | None = None,
) -> list[dict[str, Any]]:
    """Re-calibrate under perturbations of seed, N_h, rainfall kappa_r/lag, and step_h."""
    scenarios: list[tuple[str, ModelParameters, float]] = [
        ("baseline", base_params, 0.25),
        ("seed_0.1x", replace(base_params, seed_i0=base_params.seed_i0 * 0.1), 0.25),
        ("seed_10x", replace(base_params, seed_i0=base_params.seed_i0 * 10.0), 0.25),
        ("Nh_0.5x", replace(base_params, population_nh=base_params.population_nh * 0.5), 0.25),
        ("Nh_2x", replace(base_params, population_nh=base_params.population_nh * 2.0), 0.25),
        ("rain_kappa_0.5_lag1", replace(base_params, kappa_r=0.5, lag_weeks=1), 0.25),
        ("rain_kappa_0.5_lag2", replace(base_params, kappa_r=0.5, lag_weeks=2), 0.25),
        ("step_h_0.5", base_params, 0.5),
        ("step_h_0.125", base_params, 0.125),
    ]
    rows: list[dict[str, Any]] = []
    for label, p, h in scenarios:
        res = calibrate_beta0(
            table,
            base_params=p,
            train_end=train_end,
            train_start=train_start,
            step_h=h,
        )
        rows.append(
            {
                "scenario": label,
                "beta0": res.beta0,
                "kappa_hat": res.kappa_hat,
                "rho": res.rho,
                "sse": res.sse,
                "rmse_train": res.rmse_train,
            }
        )
    return rows
