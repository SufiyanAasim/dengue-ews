"""From-scratch numerical error measures and convergence-order estimation (Lab 2, D9, D11)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import numpy as np
from numpy.typing import ArrayLike, NDArray

ZeroPolicy = Literal["nan", "raise"]


def _to_matching_arrays(
    y_true: ArrayLike,
    y_pred: ArrayLike,
) -> tuple[NDArray[np.float64], NDArray[np.float64], bool]:
    a = np.asarray(y_true, dtype=np.float64)
    b = np.asarray(y_pred, dtype=np.float64)
    is_scalar = a.ndim == 0 and b.ndim == 0
    a_1d = np.atleast_1d(a)
    b_1d = np.atleast_1d(b)
    if a_1d.ndim != 1 or b_1d.ndim != 1:
        raise ValueError("Inputs must be scalars or 1D arrays")
    if a_1d.size != b_1d.size or a_1d.size == 0:
        raise ValueError("Inputs must be non-empty and of equal length")
    if not np.all(np.isfinite(a_1d)) or not np.all(np.isfinite(b_1d)):
        raise ValueError("Inputs must be finite (no NaN or Inf)")
    return a_1d, b_1d, is_scalar


def absolute_error(
    true_val: float | ArrayLike, approx_val: float | ArrayLike
) -> float | NDArray[np.float64]:
    """Compute |true_val - approx_val|."""
    a, b, is_scalar = _to_matching_arrays(true_val, approx_val)
    res = np.abs(a - b)
    return float(res[0]) if is_scalar else res


def relative_error(
    true_val: float | ArrayLike,
    approx_val: float | ArrayLike,
    *,
    zero_policy: ZeroPolicy = "nan",
    min_abs: float = 0.0,
) -> float | NDArray[np.float64]:
    """Compute |true - approx| / |true| with explicit zero/small-denominator policy (D11)."""
    if zero_policy not in ("nan", "raise"):
        raise ValueError(f"Invalid zero_policy: {zero_policy!r}")
    if min_abs < 0.0:
        raise ValueError("min_abs must be non-negative")

    a, b, is_scalar = _to_matching_arrays(true_val, approx_val)
    denom = np.abs(a)
    invalid = denom <= min_abs
    if np.any(invalid) and zero_policy == "raise":
        raise ZeroDivisionError(
            f"Denominator |true_val| <= {min_abs} encountered in relative_error"
        )

    out = np.full(a.size, np.nan, dtype=np.float64)
    valid = ~invalid
    out[valid] = np.abs(a[valid] - b[valid]) / denom[valid]
    return float(out[0]) if is_scalar else out


def percent_error(
    true_val: float | ArrayLike,
    approx_val: float | ArrayLike,
    *,
    zero_policy: ZeroPolicy = "nan",
    min_abs: float = 0.0,
) -> float | NDArray[np.float64]:
    """Compute 100 * |true - approx| / |true|."""
    rel = relative_error(true_val, approx_val, zero_policy=zero_policy, min_abs=min_abs)
    if isinstance(rel, float):
        return float(100.0 * rel)
    return 100.0 * rel


def mae(y_true: ArrayLike, y_pred: ArrayLike) -> float:
    """Mean Absolute Error."""
    a, b, _ = _to_matching_arrays(y_true, y_pred)
    return float(np.mean(np.abs(a - b)))


def rmse(y_true: ArrayLike, y_pred: ArrayLike) -> float:
    """Root Mean Squared Error."""
    a, b, _ = _to_matching_arrays(y_true, y_pred)
    return float(np.sqrt(np.mean((a - b) ** 2)))


@dataclass(frozen=True)
class ObservedOrderResult:
    """Result of log-log linear regression for observed convergence order."""

    slope: float
    intercept: float
    r_squared: float


def observed_order(h_values: ArrayLike, errors: ArrayLike) -> ObservedOrderResult:
    """Fit log(error) = slope * log(h) + intercept via from-scratch least squares."""
    h_arr = np.asarray(h_values, dtype=np.float64)
    e_arr = np.asarray(errors, dtype=np.float64)
    if h_arr.ndim != 1 or e_arr.ndim != 1 or h_arr.size != e_arr.size:
        raise ValueError("h_values and errors must be 1D arrays of equal length")
    if h_arr.size < 2:
        raise ValueError("At least 2 points are required to estimate convergence order")
    if not np.all(np.isfinite(h_arr)) or not np.all(np.isfinite(e_arr)):
        raise ValueError("h_values and errors must be finite")
    if np.any(h_arr <= 0.0) or np.any(e_arr <= 0.0):
        raise ValueError("h_values and errors must be strictly positive for log-log fit")

    lx = np.log(h_arr)
    ly = np.log(e_arr)
    mx = float(np.mean(lx))
    my = float(np.mean(ly))
    dx = lx - mx
    dy = ly - my
    sxx = float(np.sum(dx * dx))
    if sxx == 0.0:
        raise ValueError("h_values must contain at least two distinct values")

    slope = float(np.sum(dx * dy)) / sxx
    intercept = my - slope * mx

    ss_tot = float(np.sum(dy * dy))
    if ss_tot == 0.0:
        r_squared = 1.0
    else:
        residuals = ly - (slope * lx + intercept)
        ss_res = float(np.sum(residuals * residuals))
        r_squared = 1.0 - ss_res / ss_tot

    return ObservedOrderResult(slope=slope, intercept=intercept, r_squared=r_squared)
