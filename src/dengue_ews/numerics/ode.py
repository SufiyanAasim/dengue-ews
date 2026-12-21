"""From-scratch fixed-step Euler and classical RK4 ODE solvers (Labs 11 & 12)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
from numpy.typing import ArrayLike, NDArray

OdeRhs = Callable[[float, NDArray[np.float64]], ArrayLike]


@dataclass(frozen=True)
class OdeResult:
    """Result of a fixed-step ODE integration."""

    times: NDArray[np.float64]
    states: NDArray[np.float64]
    n_evals: int
    method: str
    step_size: float


@dataclass(frozen=True)
class RK4StepTrace:
    """Single classical RK4 step breakdown for diagnostics and visualization."""

    t: float
    t_next: float
    h: float
    k1: NDArray[np.float64]
    k2: NDArray[np.float64]
    k3: NDArray[np.float64]
    k4: NDArray[np.float64]
    delta_y: NDArray[np.float64]
    y_next: NDArray[np.float64]


def _validate_ode_inputs(
    t_span: tuple[float, float],
    y0: ArrayLike,
    h: float,
) -> tuple[float, float, NDArray[np.float64], int, float]:
    t0 = float(t_span[0])
    t1 = float(t_span[1])
    h_val = float(h)
    if not (np.isfinite(t0) and np.isfinite(t1) and np.isfinite(h_val)):
        raise ValueError("t_span endpoints and step size h must be finite")
    if t1 <= t0:
        raise ValueError(f"t1 must be strictly greater than t0 ({t1} <= {t0})")
    if h_val <= 0.0:
        raise ValueError(f"Step size h must be positive, got {h_val}")

    y0_arr = np.asarray(y0, dtype=np.float64)
    if y0_arr.ndim != 1 or y0_arr.size == 0:
        raise ValueError("Initial state y0 must be a non-empty 1D array")
    if not np.all(np.isfinite(y0_arr)):
        raise ValueError("Initial state y0 must be finite")

    span = t1 - t0
    n_steps = int(round(span / h_val))
    if n_steps < 1 or abs(n_steps * h_val - span) > 1e-9 * max(1.0, span):
        raise ValueError(
            f"Interval (t1 - t0)={span} is not an integer multiple of step size h={h_val}"
        )
    return t0, t1, y0_arr.copy(), n_steps, h_val


def _build_time_grid(t0: float, t1: float, n_steps: int, h: float) -> NDArray[np.float64]:
    times = t0 + np.arange(n_steps + 1, dtype=np.float64) * h
    times[0] = t0
    times[-1] = t1
    return times


def rk4_step_trace(
    f: OdeRhs,
    t: float,
    y: ArrayLike,
    h: float,
    *,
    t_max: float | None = None,
) -> RK4StepTrace:
    """Perform a single classical RK4 step and return k1..k4, delta_y, and y_next."""
    y_arr = np.asarray(y, dtype=np.float64)
    if y_arr.ndim != 1 or y_arr.size == 0:
        raise ValueError("State y must be a non-empty 1D array")
    if h <= 0.0 or not np.isfinite(h):
        raise ValueError(f"Step size h must be positive and finite, got {h}")

    t_mid = t + 0.5 * h
    t_end = t + h
    if t_max is not None and t_end > t_max:
        t_end = t_max
        t_mid = min(t_mid, t_max)

    k1 = h * np.asarray(f(t, y_arr), dtype=np.float64)
    k2 = h * np.asarray(f(t_mid, y_arr + 0.5 * k1), dtype=np.float64)
    k3 = h * np.asarray(f(t_mid, y_arr + 0.5 * k2), dtype=np.float64)
    k4 = h * np.asarray(f(t_end, y_arr + k3), dtype=np.float64)
    delta_y = (k1 + 2.0 * k2 + 2.0 * k3 + k4) / 6.0
    y_next = y_arr + delta_y
    return RK4StepTrace(
        t=t,
        t_next=t_end,
        h=h,
        k1=k1,
        k2=k2,
        k3=k3,
        k4=k4,
        delta_y=delta_y,
        y_next=y_next,
    )


def euler_solve(
    f: OdeRhs,
    t_span: tuple[float, float],
    y0: ArrayLike,
    h: float,
) -> OdeResult:
    """Solve y' = f(t, y) on [t0, t1] with fixed-step forward Euler (Lab 11)."""
    t0, t1, y_init, n_steps, h_val = _validate_ode_inputs(t_span, y0, h)
    times = _build_time_grid(t0, t1, n_steps, h_val)
    states = np.empty((n_steps + 1, y_init.size), dtype=np.float64)
    states[0] = y_init

    for idx in range(n_steps):
        t_cur = float(times[idx])
        slope = np.asarray(f(t_cur, states[idx]), dtype=np.float64)
        states[idx + 1] = states[idx] + h_val * slope

    return OdeResult(
        times=times,
        states=states,
        n_evals=n_steps,
        method="euler",
        step_size=h_val,
    )


def rk4_solve(
    f: OdeRhs,
    t_span: tuple[float, float],
    y0: ArrayLike,
    h: float,
) -> OdeResult:
    """Solve y' = f(t, y) on [t0, t1] with classical 4th-order Runge-Kutta (Lab 12)."""
    t0, t1, y_init, n_steps, h_val = _validate_ode_inputs(t_span, y0, h)
    times = _build_time_grid(t0, t1, n_steps, h_val)
    states = np.empty((n_steps + 1, y_init.size), dtype=np.float64)
    states[0] = y_init

    for idx in range(n_steps):
        t_cur = float(times[idx])
        trace = rk4_step_trace(f, t_cur, states[idx], h_val, t_max=t1)
        states[idx + 1] = trace.y_next

    return OdeResult(
        times=times,
        states=states,
        n_evals=4 * n_steps,
        method="rk4",
        step_size=h_val,
    )
