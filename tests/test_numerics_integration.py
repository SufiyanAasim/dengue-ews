"""Tests for from-scratch numerical integration (Labs 9, 10 & Decision D10)."""

from __future__ import annotations

import numpy as np
import pytest
from scipy import integrate as sp_integrate

from dengue_ews.numerics.errors import observed_order
from dengue_ews.numerics.integration import (
    simpson_composite,
    simpson_one_third,
    simpson_three_eight,
    trapezoid,
)


def test_trapezoid_exact_for_linear_and_matches_scipy() -> None:
    """Trapezoid is exact for degree-1 polynomials on uniform and unequal grids."""
    # Non-uniform grid
    x = np.array([0.0, 0.15, 0.4, 1.1, 2.0])
    y = 3.5 * x - 1.2
    # Analytic: [1.75 x^2 - 1.2 x]_0^2 = 7.0 - 2.4 = 4.6
    res = trapezoid(x, y)
    assert res.value == pytest.approx(4.6, abs=1e-12)
    assert res.n_intervals == 4
    assert len(res.contributions) == 4
    assert np.sum(res.contributions) == pytest.approx(res.value, abs=1e-12)
    assert res.value == pytest.approx(float(sp_integrate.trapezoid(y, x)), abs=1e-12)


def test_simpson_rules_exact_for_cubic() -> None:
    """Simpson 1/3, 3/8, and composite are exact for degree <= 3 polynomials."""
    # p(x) = 4x^3 - 3x^2 + 2x - 1 on [0, 2]; exact integral = [x^4 - x^3 + x^2 - x]_0^2 = 10
    def p(x: np.ndarray) -> np.ndarray:
        return 4.0 * x**3 - 3.0 * x**2 + 2.0 * x - 1.0

    x_even = np.linspace(0.0, 2.0, 7)  # 6 intervals
    r13 = simpson_one_third(x_even, p(x_even))
    assert r13.value == pytest.approx(10.0, abs=1e-11)
    assert np.sum(r13.contributions) == pytest.approx(r13.value, abs=1e-12)

    x_div3 = np.linspace(0.0, 2.0, 7)  # 6 intervals (divisible by 3)
    r38 = simpson_three_eight(x_div3, p(x_div3))
    assert r38.value == pytest.approx(10.0, abs=1e-11)

    x_odd = np.linspace(0.0, 2.0, 8)  # 7 intervals (odd: 4 via 1/3 + 3 via 3/8)
    rc = simpson_composite(x_odd, p(x_odd))
    assert rc.value == pytest.approx(10.0, abs=1e-11)
    assert rc.n_intervals == 7
    assert np.sum(rc.contributions) == pytest.approx(rc.value, abs=1e-12)


def test_lab_manual_worked_examples() -> None:
    """Reproduce Lab 9 and Lab 10 worked examples against exact analytic values."""
    # 1. Lab 9 (p. 67): int_0^1 1/(1+x^2) dx, n=6 trapezoid; analytic = pi/4
    x1 = np.linspace(0.0, 1.0, 7)
    y1 = 1.0 / (1.0 + x1**2)
    r1 = trapezoid(x1, y1)
    assert r1.value == pytest.approx(np.pi / 4.0, abs=3e-3)
    assert r1.value == pytest.approx(float(sp_integrate.trapezoid(y1, x1)), abs=1e-12)

    # 2. Lab 9 (p. 69): int_4^5.2 ln(x) dx, n=6 Simpson 1/3; analytic = [x ln x - x]_4^5.2
    x2 = np.linspace(4.0, 5.2, 7)
    y2 = np.log(x2)
    exact2 = (5.2 * np.log(5.2) - 5.2) - (4.0 * np.log(4.0) - 4.0)
    r2 = simpson_one_third(x2, y2)
    assert r2.value == pytest.approx(exact2, abs=1e-6)
    assert r2.value == pytest.approx(float(sp_integrate.simpson(y2, x=x2)), abs=1e-12)

    # 3. Lab 10 (p. 74): int_1^10 1/(1+x^2) dx, n=9 Simpson 3/8; analytic = arctan(10)-arctan(1)
    x3 = np.linspace(1.0, 10.0, 10)
    y3 = 1.0 / (1.0 + x3**2)
    exact3 = np.arctan(10.0) - np.arctan(1.0)
    r3 = simpson_three_eight(x3, y3)
    assert abs(r3.value - exact3) < 0.15

    # 4. Lab 10 Task 1 (p. 77): int_0^0.8 (0.5+25x-200x^2+675x^3-900x^4+400x^5) dx, n=3
    # Analytic antiderivative: 0.5x + 12.5x^2 - (200/3)x^3 + 168.75x^4 - 180x^5 + (200/3)x^6
    def f4(x: np.ndarray) -> np.ndarray:
        return 0.5 + 25.0 * x - 200.0 * x**2 + 675.0 * x**3 - 900.0 * x**4 + 400.0 * x**5
    exact4 = (
        0.5 * 0.8
        + 12.5 * 0.8**2
        - (200.0 / 3.0) * 0.8**3
        + 168.75 * 0.8**4
        - 180.0 * 0.8**5
        + (200.0 / 3.0) * 0.8**6
    )
    x4 = np.linspace(0.0, 0.8, 4)
    r4 = simpson_three_eight(x4, f4(x4))
    assert r4.value == pytest.approx(exact4, abs=0.15)


def test_integration_convergence_orders() -> None:
    """Measured convergence orders are near 2.0 (trapezoid) and 4.0 (Simpson)."""
    # Smooth non-polynomial integrand: int_0^pi sin(x) dx = 2.0
    exact = 2.0
    n_even = np.array([8, 16, 32, 64, 128])
    h_vals = np.pi / n_even

    err_trap = []
    err_simp = []
    for n in n_even:
        x = np.linspace(0.0, np.pi, int(n) + 1)
        y = np.sin(x)
        err_trap.append(abs(trapezoid(x, y).value - exact))
        err_simp.append(abs(simpson_one_third(x, y).value - exact))

    order_trap = observed_order(h_vals, err_trap)
    order_simp = observed_order(h_vals, err_simp)
    assert abs(order_trap.slope - 2.0) < 0.3
    assert abs(order_simp.slope - 4.0) < 0.3

    # Also verify odd-interval simpson_composite achieves order ~4
    n_odd = np.array([9, 19, 39, 79, 159])
    h_odd = np.pi / n_odd
    err_comp = []
    for n in n_odd:
        x_g = np.linspace(0.0, np.pi, int(n) + 1)
        err_comp.append(abs(simpson_composite(x_g, np.sin(x_g)).value - exact))
    order_comp = observed_order(h_odd, err_comp)
    assert abs(order_comp.slope - 4.0) < 0.3


def test_integration_invalid_inputs() -> None:
    """Reject invalid shapes, NaNs, non-monotonic x, non-uniform grids, and bad interval counts."""
    with pytest.raises(ValueError):
        trapezoid([0.0], [1.0])
    with pytest.raises(ValueError):
        trapezoid([0.0, 2.0, 1.0], [1.0, 2.0, 3.0])
    with pytest.raises(ValueError):
        trapezoid([0.0, 1.0], [1.0, np.nan])
    with pytest.raises(ValueError):
        simpson_one_third([0.0, 1.0, 2.0, 3.0], [1.0, 2.0, 3.0, 4.0])  # odd intervals (3)
    with pytest.raises(ValueError):
        simpson_three_eight([0.0, 1.0, 2.0], [1.0, 2.0, 3.0])  # not divisible by 3
    with pytest.raises(ValueError):
        simpson_one_third([0.0, 0.3, 1.0], [1.0, 2.0, 3.0])  # non-uniform
    with pytest.raises(ValueError):
        simpson_composite([0.0, 1.0], [1.0, 2.0])  # only 1 interval
