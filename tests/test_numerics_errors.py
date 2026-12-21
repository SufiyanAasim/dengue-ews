"""Tests for from-scratch error measures and convergence-order estimation."""

from __future__ import annotations

import numpy as np
import pytest

from dengue_ews.numerics.errors import (
    absolute_error,
    mae,
    observed_order,
    percent_error,
    relative_error,
    rmse,
)


def test_basic_error_metrics_hand_computed() -> None:
    """Verify absolute, relative, percent, MAE, and RMSE on hand-computed values."""
    assert absolute_error(25.0, 24.5) == pytest.approx(0.5)
    assert relative_error(500.0, 495.0) == pytest.approx(0.01)
    assert percent_error(500.0, 495.0) == pytest.approx(1.0)

    y_true = np.array([10.0, 20.0, 30.0])
    y_pred = np.array([12.0, 17.0, 33.0])
    # abs errors: 2, 3, 3 -> mean = 8/3
    assert mae(y_true, y_pred) == pytest.approx(8.0 / 3.0)
    # sq errors: 4, 9, 9 -> mean = 22/3 -> sqrt(22/3)
    assert rmse(y_true, y_pred) == pytest.approx(np.sqrt(22.0 / 3.0))


def test_relative_error_zero_and_min_abs_policy() -> None:
    """Verify explicit zero-denominator and min_abs policies (D11)."""
    rel = relative_error([0.0, 4.0, 10.0], [1.0, 5.0, 12.0], zero_policy="nan", min_abs=4.5)
    assert isinstance(rel, np.ndarray)
    assert np.isnan(rel[0])
    assert np.isnan(rel[1])
    assert rel[2] == pytest.approx(0.2)

    with pytest.raises(ZeroDivisionError):
        relative_error(0.0, 1.0, zero_policy="raise")
    with pytest.raises(ValueError, match="Invalid zero_policy"):
        relative_error(1.0, 1.0, zero_policy="ignore")  # type: ignore[arg-type]


def test_observed_order_recovers_synthetic_slope() -> None:
    """Synthetic test: observed_order recovers exact known slope from power-law error."""
    h = np.array([1.0, 0.5, 0.25, 0.125, 0.0625])
    # Synthetic error = 2.5 * h^4
    errors = 2.5 * (h**4)
    res = observed_order(h, errors)
    assert res.slope == pytest.approx(4.0, abs=1e-12)
    assert res.intercept == pytest.approx(np.log(2.5), abs=1e-12)
    assert res.r_squared == pytest.approx(1.0, abs=1e-12)


def test_errors_invalid_inputs() -> None:
    """Reject mismatched lengths, NaNs, non-positive values, and degenerate h."""
    with pytest.raises(ValueError):
        mae([1.0, 2.0], [1.0])
    with pytest.raises(ValueError):
        rmse([1.0, np.nan], [1.0, 2.0])
    with pytest.raises(ValueError):
        observed_order([1.0], [0.1])
    with pytest.raises(ValueError):
        observed_order([1.0, -0.5], [0.1, 0.05])
    with pytest.raises(ValueError):
        observed_order([1.0, 0.5], [0.1, 0.0])
    with pytest.raises(ValueError):
        observed_order([0.5, 0.5], [0.1, 0.05])
