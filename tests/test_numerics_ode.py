"""Tests for from-scratch Euler and RK4 ODE solvers (Labs 11 & 12)."""

from __future__ import annotations

import numpy as np
import pytest

from dengue_ews.numerics.errors import observed_order
from dengue_ews.numerics.ode import euler_solve, rk4_solve, rk4_step_trace


def test_exact_exponential_decay_orders() -> None:
    """y' = -y, y(0) = 1 -> Euler order ~1, RK4 order ~4."""
    def f(_t: float, y: np.ndarray) -> np.ndarray:
        return -y

    y0 = np.array([1.0])
    t_span = (0.0, 2.0)
    exact = np.exp(-2.0)
    h_vals = np.array([0.2, 0.1, 0.05, 0.025])

    err_euler = [
        abs(float(euler_solve(f, t_span, y0, float(h)).states[-1, 0]) - exact)
        for h in h_vals
    ]
    err_rk4 = [
        abs(float(rk4_solve(f, t_span, y0, float(h)).states[-1, 0]) - exact)
        for h in h_vals
    ]

    ord_e = observed_order(h_vals, err_euler)
    ord_r = observed_order(h_vals, err_rk4)
    assert abs(ord_e.slope - 1.0) < 0.3
    assert abs(ord_r.slope - 4.0) < 0.3


def test_exact_linear_2x2_harmonic_oscillator_orders() -> None:
    """Linear 2x2 system y0'=y1, y1'=-y0 -> exact [cos(t), -sin(t)]."""
    def f(_t: float, y: np.ndarray) -> np.ndarray:
        return np.array([y[1], -y[0]], dtype=np.float64)

    y0 = np.array([1.0, 0.0])
    t_span = (0.0, 1.5)
    exact = np.array([np.cos(1.5), -np.sin(1.5)])
    h_vals = np.array([0.1, 0.05, 0.025, 0.0125])

    err_e = [
        float(np.max(np.abs(euler_solve(f, t_span, y0, float(h)).states[-1] - exact)))
        for h in h_vals
    ]
    err_r = [
        float(np.max(np.abs(rk4_solve(f, t_span, y0, float(h)).states[-1] - exact)))
        for h in h_vals
    ]

    assert abs(observed_order(h_vals, err_e).slope - 1.0) < 0.3
    assert abs(observed_order(h_vals, err_r).slope - 4.0) < 0.3


def test_exact_logistic_growth_orders() -> None:
    """Logistic growth y' = r*y*(1 - y/K) -> Euler order ~1, RK4 order ~4."""
    r, k_cap = 1.5, 10.0
    y0_val = 0.5

    def f(_t: float, y: np.ndarray) -> np.ndarray:
        return r * y * (1.0 - y / k_cap)

    def exact_sol(t: float) -> float:
        return k_cap / (1.0 + ((k_cap - y0_val) / y0_val) * np.exp(-r * t))

    t_span = (0.0, 2.0)
    exact = exact_sol(2.0)
    h_vals = np.array([0.2, 0.1, 0.05, 0.025])

    err_e = [
        abs(float(euler_solve(f, t_span, [y0_val], float(h)).states[-1, 0]) - exact)
        for h in h_vals
    ]
    err_r = [
        abs(float(rk4_solve(f, t_span, [y0_val], float(h)).states[-1, 0]) - exact)
        for h in h_vals
    ]

    assert abs(observed_order(h_vals, err_e).slope - 1.0) < 0.3
    assert abs(observed_order(h_vals, err_r).slope - 4.0) < 0.3


def test_rk4_step_trace_and_invalid_inputs() -> None:
    """rk4_step_trace matches rk4_solve; non-divisible h and bad inputs raise ValueError."""
    def f(_t: float, y: np.ndarray) -> np.ndarray:
        return -0.5 * y

    trace = rk4_step_trace(f, 0.0, [2.0], 0.25)
    res = rk4_solve(f, (0.0, 0.25), [2.0], 0.25)
    assert res.n_evals == 4
    assert trace.y_next[0] == pytest.approx(res.states[1, 0], abs=1e-15)
    assert trace.delta_y[0] == pytest.approx(
        (trace.k1[0] + 2.0 * trace.k2[0] + 2.0 * trace.k3[0] + trace.k4[0]) / 6.0,
        abs=1e-15,
    )

    with pytest.raises(ValueError, match="not an integer multiple"):
        rk4_solve(f, (0.0, 1.0), [1.0], 0.3)
    with pytest.raises(ValueError, match="positive"):
        euler_solve(f, (0.0, 1.0), [1.0], -0.1)
    with pytest.raises(ValueError, match="strictly greater"):
        rk4_solve(f, (1.0, 1.0), [1.0], 0.1)
    with pytest.raises(ValueError, match="finite"):
        euler_solve(f, (0.0, 1.0), [np.nan], 0.1)
