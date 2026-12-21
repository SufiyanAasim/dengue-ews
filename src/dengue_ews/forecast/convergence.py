"""ODE solver accuracy, stability, and convergence study on the dengue model (M3, D9)."""

from __future__ import annotations

from dataclasses import asdict, dataclass, replace
from typing import Any

import numpy as np
from numpy.typing import NDArray

from dengue_ews.model.forcing import WeatherForcing
from dengue_ews.model.rhs import rhs, transmission_rates
from dengue_ews.model.traits import ModelParameters, r0_squared
from dengue_ews.numerics.errors import observed_order
from dengue_ews.numerics.ode import OdeResult, euler_solve, rk4_solve

STUDY_STEP_SIZES: tuple[float, ...] = (1.0, 0.5, 0.25, 0.125, 0.0625, 0.03125)
REFERENCE_STEP_SIZE: float = 1.0 / 256.0


@dataclass(frozen=True)
class StepAccuracyRecord:
    """Accuracy, conservation, positivity, and cost metrics for one (method, h)."""

    method: str
    h: float
    n_evals: int
    max_abs_error: float
    final_time_error: float
    weekly_incidence_rel_error: float
    max_conservation_drift: float
    min_state_value: float
    went_negative: bool


@dataclass(frozen=True)
class RegimeConvergenceSummary:
    """Convergence study results for one parameter regime (R0^2 < 1 or > 1)."""

    regime_name: str
    beta0: float
    r0_sq_range: tuple[float, float]
    max_euler_step_product: float
    euler_h1_linearly_stable: bool
    euler_records: list[StepAccuracyRecord]
    rk4_records: list[StepAccuracyRecord]
    euler_order_slope: float
    euler_order_r2: float
    rk4_order_slope: float
    rk4_order_r2: float


def _sample_at_integer_weeks(res: OdeResult) -> NDArray[np.float64]:
    """Extract states at integer week knots 0, 1, ..., T from a fixed-step OdeResult."""
    stride = int(round(1.0 / res.step_size))
    return res.states[::stride]


def _weekly_incidence(weekly_states: NDArray[np.float64]) -> NDArray[np.float64]:
    """Compute weekly incidence C(w+1) - C(w) from state index 4."""
    return np.diff(weekly_states[:, 4])


def evaluate_solver_regime(
    *,
    regime_name: str,
    params: ModelParameters,
    forcing: WeatherForcing,
    y0: NDArray[np.float64],
    t_end: float,
    step_sizes: tuple[float, ...] = STUDY_STEP_SIZES,
    ref_h: float = REFERENCE_STEP_SIZE,
) -> RegimeConvergenceSummary:
    """Run Euler & RK4 across step sizes against RK4(ref_h) with fixed forcing."""
    def f(t: float, state: NDArray[np.float64]) -> NDArray[np.float64]:
        return rhs(t, state, params, forcing)

    ref_res = rk4_solve(f, (0.0, t_end), y0, ref_h)
    ref_weekly = _sample_at_integer_weeks(ref_res)
    ref_inc = _weekly_incidence(ref_weekly)

    # Track R0^2 range & Euler linear stability metric |h * lambda_max| at h=1
    r0_vals: list[float] = []
    max_rate_sum = 0.0
    for w in range(int(round(t_end)) + 1):
        t_c = forcing.temperature(float(w))
        rain_w = forcing.lagged_rainfall(float(w))
        r0_sq, _ = r0_squared(t_c, params, rain_mm_week=rain_w)
        r0_vals.append(r0_sq)
        bh, bv, mu = transmission_rates(float(w), params, forcing)
        # Gershgorin / trace bound for infected & vector subsystem Jacobian
        max_rate_sum = max(max_rate_sum, params.gamma_per_week + bh, mu + bv)

    euler_records: list[StepAccuracyRecord] = []
    rk4_records: list[StepAccuracyRecord] = []

    for method_name, solver, bucket in (
        ("euler", euler_solve, euler_records),
        ("rk4", rk4_solve, rk4_records),
    ):
        for h in step_sizes:
            res = solver(f, (0.0, t_end), y0, h)
            wk = _sample_at_integer_weeks(res)
            diff = np.abs(wk - ref_weekly)
            max_abs = float(np.max(diff))
            final_err = float(np.max(np.abs(res.states[-1] - ref_res.states[-1])))

            inc = _weekly_incidence(wk)
            valid_inc = ref_inc > 1e-12
            if np.any(valid_inc):
                rel_diff = np.abs(inc[valid_inc] - ref_inc[valid_inc]) / ref_inc[valid_inc]
                inc_rel = float(np.max(rel_diff))
            else:
                inc_rel = 0.0

            sir_sum = res.states[:, 0] + res.states[:, 1] + res.states[:, 2]
            drift = float(np.max(np.abs(sir_sum - 1.0)))
            min_val = float(np.min(res.states))

            bucket.append(
                StepAccuracyRecord(
                    method=method_name,
                    h=h,
                    n_evals=res.n_evals,
                    max_abs_error=max_abs,
                    final_time_error=final_err,
                    weekly_incidence_rel_error=inc_rel,
                    max_conservation_drift=drift,
                    min_state_value=min_val,
                    went_negative=bool(min_val < -1e-15),
                )
            )

    h_arr = np.array([r.h for r in euler_records], dtype=np.float64)
    e_err = np.array([max(r.max_abs_error, 1e-16) for r in euler_records], dtype=np.float64)
    r_err = np.array([max(r.max_abs_error, 1e-16) for r in rk4_records], dtype=np.float64)

    e_ord = observed_order(h_arr, e_err)
    r_ord = observed_order(h_arr, r_err)

    return RegimeConvergenceSummary(
        regime_name=regime_name,
        beta0=params.beta0,
        r0_sq_range=(float(min(r0_vals)), float(max(r0_vals))),
        max_euler_step_product=float(max_rate_sum),
        euler_h1_linearly_stable=bool(max_rate_sum <= 2.0),
        euler_records=euler_records,
        rk4_records=rk4_records,
        euler_order_slope=e_ord.slope,
        euler_order_r2=e_ord.r_squared,
        rk4_order_slope=r_ord.slope,
        rk4_order_r2=r_ord.r_squared,
    )


def run_dengue_solver_study(
    base_params: ModelParameters,
    forcing: WeatherForcing,
    t_end: float,
) -> dict[str, Any]:
    """Run full solver study for R0^2 < 1 and R0^2 > 1 regimes."""
    i0 = base_params.seed_i0
    y0 = np.array([1.0 - i0, i0, 0.0, i0, 0.0], dtype=np.float64)

    sub_params = replace(base_params, beta0=0.05)
    sup_params = replace(base_params, beta0=0.40)

    sub = evaluate_solver_regime(
        regime_name="sub_threshold_R0sq_lt_1",
        params=sub_params,
        forcing=forcing,
        y0=y0,
        t_end=t_end,
    )
    sup = evaluate_solver_regime(
        regime_name="super_threshold_R0sq_gt_1",
        params=sup_params,
        forcing=forcing,
        y0=y0,
        t_end=t_end,
    )
    return {
        "reference_step_h": REFERENCE_STEP_SIZE,
        "t_end_weeks": t_end,
        "regimes": [asdict(sub), asdict(sup)],
    }
