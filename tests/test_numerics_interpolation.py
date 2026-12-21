"""Tests for from-scratch interpolation algorithms (Lab 7 & Decision D8)."""

from __future__ import annotations

import numpy as np
import pytest
from scipy.interpolate import interp1d

from dengue_ews.numerics.interpolation import (
    fill_gaps_windowed,
    linear_interpolate,
    newton_divided_difference,
    newton_evaluate,
)


def _lagrange_eval(xs: np.ndarray, ys: np.ndarray, xq: float) -> float:
    """Reference Lagrange polynomial implemented in test only."""
    total = 0.0
    n = len(xs)
    for i in range(n):
        term = float(ys[i])
        for j in range(n):
            if i != j:
                term *= (xq - float(xs[j])) / (float(xs[i]) - float(xs[j]))
        total += term
    return total


def test_linear_interpolate_matches_numpy_and_scipy() -> None:
    """Linear interpolation matches numpy.interp and scipy.interpolate.interp1d."""
    x = np.array([0.0, 1.5, 4.0, 7.0])
    y = np.array([2.0, -1.0, 5.0, 3.0])
    xq = np.linspace(0.0, 7.0, 29)

    got = linear_interpolate(x, y, xq)
    expected_np = np.interp(xq, x, y)
    expected_sp = interp1d(x, y, kind="linear")(xq)

    assert np.allclose(got, expected_np, atol=1e-12)
    assert np.allclose(got, expected_sp, atol=1e-12)
    assert isinstance(linear_interpolate(x, y, 2.75), float)


def test_linear_interpolate_out_of_range_policies() -> None:
    """Out-of-range raises by default and clamps when configured."""
    x = [1.0, 2.0, 3.0]
    y = [10.0, 20.0, 30.0]

    with pytest.raises(ValueError, match="outside interpolation domain"):
        linear_interpolate(x, y, 0.5)
    with pytest.raises(ValueError, match="outside interpolation domain"):
        linear_interpolate(x, y, [1.5, 3.5])

    assert linear_interpolate(x, y, 0.5, out_of_range="clamp") == 10.0
    assert linear_interpolate(x, y, 3.5, out_of_range="clamp") == 30.0
    with pytest.raises(ValueError, match="Invalid out_of_range"):
        linear_interpolate(x, y, 1.5, out_of_range="extrapolate")  # type: ignore[arg-type]


def test_newton_reproduces_polynomials_and_matches_lagrange() -> None:
    """Newton divided difference reproduces degree <= n-1 polynomials and equals Lagrange."""
    xs = np.array([0.0, 0.7, 1.9, 3.1, 4.5])
    # Exact degree-4 polynomial: 2x^4 - 3x^3 + x^2 - 5x + 7
    def poly(t: np.ndarray) -> np.ndarray:
        return 2.0 * t**4 - 3.0 * t**3 + t**2 - 5.0 * t + 7.0
    ys = poly(xs)

    res = newton_divided_difference(xs, ys)
    assert res.table.shape == (5, 5)
    # 4th divided difference of 2x^4 is constant 2.0
    assert res.coefficients[4] == pytest.approx(2.0, rel=1e-10)

    xq = np.linspace(0.0, 4.5, 19)
    got = res.evaluate(xq)
    assert np.allclose(got, poly(xq), atol=1e-10)

    for q in [0.3, 1.2, 2.5, 4.0]:
        assert res.evaluate(q) == pytest.approx(_lagrange_eval(xs, ys, q), rel=1e-11)


def test_runge_phenomenon_motivates_degree_cap() -> None:
    """Demonstrate Runge oscillation for degree-14 equal-node fit vs degree-3 cap (D8)."""
    def runge(x: np.ndarray) -> np.ndarray:
        return 1.0 / (1.0 + 25.0 * x**2)
    xs_high = np.linspace(-1.0, 1.0, 15)
    ndd_high = newton_divided_difference(xs_high, runge(xs_high))

    eval_pts = np.linspace(-0.98, 0.98, 200)
    err_high = np.max(np.abs(ndd_high.evaluate(eval_pts) - runge(eval_pts)))
    # High-degree global equal-node polynomial suffers severe Runge oscillation (> 1.0)
    assert err_high > 1.0

    # Local degree-3 windowed gap fill on the same grid avoids blow-up
    y_with_gap = runge(xs_high)
    y_with_gap[1] = np.nan  # near boundary where Runge is worst
    filled, mask = fill_gaps_windowed(xs_high, y_with_gap, max_gap=2, max_degree=3)
    assert mask[1]
    assert abs(filled[1] - runge(xs_high[1])) < 0.15


def test_fill_gaps_windowed_rules_and_causality() -> None:
    """Verify <=2 week gap fill, >2 gap preservation, and causal mode (D8)."""
    x = np.arange(10, dtype=np.float64)
    y = np.array([1.0, 4.0, np.nan, 16.0, 25.0, np.nan, np.nan, np.nan, 81.0, 100.0])

    filled, mask = fill_gaps_windowed(x, y, max_gap=2, max_degree=3, causal=False)
    # Gap at index 2 (len 1) is filled; y = (x+1)^2 -> 9.0
    assert mask[2]
    assert filled[2] == pytest.approx(9.0, abs=1e-10)
    # Gap at indices 5,6,7 (len 3 > max_gap=2) stays NaN
    assert not np.any(mask[5:8])
    assert np.all(np.isnan(filled[5:8]))

    # Causal mode uses only points strictly before index 2 (indices 0, 1) -> linear extrapolation
    filled_c, mask_c = fill_gaps_windowed(x, y, max_gap=2, max_degree=3, causal=True)
    assert mask_c[2]
    assert filled_c[2] == pytest.approx(7.0, abs=1e-10)


def test_interpolation_invalid_inputs() -> None:
    """Every interpolation function rejects invalid shapes, NaNs, and non-monotonic x."""
    with pytest.raises(ValueError):
        linear_interpolate([1.0], [1.0], 1.0)
    with pytest.raises(ValueError):
        linear_interpolate([1.0, 1.0], [1.0, 2.0], 1.0)
    with pytest.raises(ValueError):
        linear_interpolate([1.0, 2.0], [1.0], 1.5)
    with pytest.raises(ValueError):
        linear_interpolate([1.0, 2.0], [1.0, np.nan], 1.5)
    with pytest.raises(ValueError):
        linear_interpolate([1.0, 2.0], [1.0, 2.0], np.nan)
    with pytest.raises(ValueError):
        newton_divided_difference([2.0, 1.0], [1.0, 2.0])
    with pytest.raises(ValueError):
        newton_evaluate([1.0, 2.0], [1.0], 1.5)
    with pytest.raises(ValueError):
        fill_gaps_windowed([1.0, 2.0, 3.0], [1.0, np.nan, 3.0], max_degree=4)
    with pytest.raises(ValueError):
        fill_gaps_windowed([1.0, 2.0, 3.0], [1.0, np.nan, 3.0], max_gap=-1)
