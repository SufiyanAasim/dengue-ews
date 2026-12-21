"""From-scratch interpolation algorithms (Lab 7 & Decision D8)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, overload

import numpy as np
from numpy.typing import ArrayLike, NDArray

OutOfRangePolicy = Literal["raise", "clamp"]


def _validate_nodes(
    x: ArrayLike,
    y: ArrayLike,
    *,
    min_len: int = 2,
    allow_nan_y: bool = False,
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    x_arr = np.asarray(x, dtype=np.float64)
    y_arr = np.asarray(y, dtype=np.float64)
    if x_arr.ndim != 1 or y_arr.ndim != 1:
        raise ValueError("x and y must be 1D arrays")
    if x_arr.size != y_arr.size:
        raise ValueError(f"x and y must have equal length ({x_arr.size} != {y_arr.size})")
    if x_arr.size < min_len:
        raise ValueError(f"At least {min_len} nodes are required, got {x_arr.size}")
    if not np.all(np.isfinite(x_arr)):
        raise ValueError("x nodes must be finite (no NaN or Inf)")
    if not allow_nan_y and not np.all(np.isfinite(y_arr)):
        raise ValueError("y nodes must be finite (no NaN or Inf)")
    if allow_nan_y and np.any(np.isinf(y_arr)):
        raise ValueError("y nodes must not contain Inf")
    if not np.all(np.diff(x_arr) > 0.0):
        raise ValueError("x nodes must be strictly increasing")
    return x_arr, y_arr


def _find_bracket_index(x_arr: NDArray[np.float64], xq_val: float) -> int:
    """Binary search returning index i such that x_arr[i] <= xq_val <= x_arr[i+1]."""
    lo = 0
    hi = int(x_arr.size) - 2
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if x_arr[mid] <= xq_val:
            lo = mid
        else:
            hi = mid - 1
    return lo


@overload
def linear_interpolate(
    x: ArrayLike,
    y: ArrayLike,
    xq: float,
    *,
    out_of_range: OutOfRangePolicy = "raise",
) -> float: ...


@overload
def linear_interpolate(
    x: ArrayLike,
    y: ArrayLike,
    xq: NDArray[np.float64] | list[float],
    *,
    out_of_range: OutOfRangePolicy = "raise",
) -> NDArray[np.float64]: ...


def linear_interpolate(
    x: ArrayLike,
    y: ArrayLike,
    xq: float | ArrayLike,
    *,
    out_of_range: OutOfRangePolicy = "raise",
) -> float | NDArray[np.float64]:
    """Piecewise-linear interpolation with explicit out-of-range policy ('raise' or 'clamp')."""
    if out_of_range not in ("raise", "clamp"):
        raise ValueError(f"Invalid out_of_range policy: {out_of_range!r}")

    x_arr, y_arr = _validate_nodes(x, y, min_len=2)
    xq_arr = np.asarray(xq, dtype=np.float64)
    is_scalar = xq_arr.ndim == 0
    xq_1d = np.atleast_1d(xq_arr)
    if xq_1d.ndim != 1:
        raise ValueError("xq must be a scalar or 1D array")
    if not np.all(np.isfinite(xq_1d)):
        raise ValueError("xq must be finite (no NaN or Inf)")

    x_min = float(x_arr[0])
    x_max = float(x_arr[-1])
    out = np.empty(xq_1d.size, dtype=np.float64)

    for k in range(xq_1d.size):
        val = float(xq_1d[k])
        if val < x_min or val > x_max:
            if out_of_range == "raise":
                raise ValueError(
                    f"Query point {val} is outside interpolation domain [{x_min}, {x_max}]"
                )
            out[k] = float(y_arr[0]) if val < x_min else float(y_arr[-1])
            continue

        if val == x_max:
            out[k] = float(y_arr[-1])
            continue

        idx = _find_bracket_index(x_arr, val)
        x0 = float(x_arr[idx])
        x1 = float(x_arr[idx + 1])
        y0 = float(y_arr[idx])
        y1 = float(y_arr[idx + 1])
        t = (val - x0) / (x1 - x0)
        out[k] = y0 + t * (y1 - y0)

    if is_scalar:
        return float(out[0])
    return out


@dataclass(frozen=True)
class NewtonDividedDifferenceResult:
    """Result of Newton divided-difference table construction."""

    nodes_x: NDArray[np.float64]
    table: NDArray[np.float64]
    coefficients: NDArray[np.float64]

    def evaluate(self, xq: float | ArrayLike) -> float | NDArray[np.float64]:
        """Evaluate the interpolating polynomial at xq using nested (Horner) form."""
        return newton_evaluate(self.nodes_x, self.coefficients, xq)


def newton_divided_difference(
    xs: ArrayLike,
    ys: ArrayLike,
) -> NewtonDividedDifferenceResult:
    """Build full Newton divided-difference table and return coefficients (Lab 7)."""
    x_arr, y_arr = _validate_nodes(xs, ys, min_len=1)
    n = int(x_arr.size)
    table = np.zeros((n, n), dtype=np.float64)
    table[:, 0] = y_arr

    for order in range(1, n):
        for j in range(n - order):
            denom = float(x_arr[j + order] - x_arr[j])
            table[j, order] = (table[j + 1, order - 1] - table[j, order - 1]) / denom

    coeffs = table[0, :].copy()
    return NewtonDividedDifferenceResult(
        nodes_x=x_arr.copy(),
        table=table,
        coefficients=coeffs,
    )


def newton_evaluate(
    nodes_x: ArrayLike,
    coefficients: ArrayLike,
    xq: float | ArrayLike,
) -> float | NDArray[np.float64]:
    """Evaluate Newton polynomial in nested form given nodes and divided-difference coeffs."""
    x_arr = np.asarray(nodes_x, dtype=np.float64)
    c_arr = np.asarray(coefficients, dtype=np.float64)
    if x_arr.ndim != 1 or c_arr.ndim != 1 or x_arr.size != c_arr.size or x_arr.size == 0:
        raise ValueError("nodes_x and coefficients must be non-empty 1D arrays of equal length")

    xq_arr = np.asarray(xq, dtype=np.float64)
    is_scalar = xq_arr.ndim == 0
    xq_1d = np.atleast_1d(xq_arr)
    if xq_1d.ndim != 1:
        raise ValueError("xq must be a scalar or 1D array")
    if not np.all(np.isfinite(xq_1d)):
        raise ValueError("xq must be finite (no NaN or Inf)")

    n = int(c_arr.size)
    acc = np.full(xq_1d.size, float(c_arr[n - 1]), dtype=np.float64)
    for k in range(n - 2, -1, -1):
        acc = acc * (xq_1d - float(x_arr[k])) + float(c_arr[k])

    if is_scalar:
        return float(acc[0])
    return acc


def fill_gaps_windowed(
    x: ArrayLike,
    y: ArrayLike,
    *,
    max_gap: int = 2,
    max_degree: int = 3,
    causal: bool = False,
) -> tuple[NDArray[np.float64], NDArray[np.bool_]]:
    """Fill NaN gaps of length <= max_gap using local Newton divided-difference (D8).

    Longer gaps (> max_gap) remain NaN. Leading/trailing NaNs are not filled (no silent
    extrapolation). When causal=True, only nodes strictly prior to the query index are used.
    """
    if max_gap < 0:
        raise ValueError("max_gap must be non-negative")
    if max_degree < 1 or max_degree > 3:
        raise ValueError("max_degree must be between 1 and 3 (D8)")

    x_arr, y_arr = _validate_nodes(x, y, min_len=2, allow_nan_y=True)
    n = int(x_arr.size)
    filled = y_arr.copy()
    is_interp = np.zeros(n, dtype=np.bool_)

    valid_indices = np.where(~np.isnan(y_arr))[0]
    if valid_indices.size < 2 or max_gap == 0:
        return filled, is_interp

    max_nodes = max_degree + 1
    i = 0
    while i < n:
        if not np.isnan(y_arr[i]):
            i += 1
            continue
        j = i
        while j < n and np.isnan(y_arr[j]):
            j += 1
        gap_len = j - i
        has_left = i > 0 and np.any(valid_indices < i)
        has_right = j < n and np.any(valid_indices >= j)

        # Only fill interior gaps of length <= max_gap
        if gap_len <= max_gap and has_left and (causal or has_right):
            if causal:
                prior = valid_indices[valid_indices < i]
                if prior.size >= 2:
                    win_idx = prior[-max_nodes:]
                    ndd = newton_divided_difference(x_arr[win_idx], y_arr[win_idx])
                    for idx in range(i, j):
                        filled[idx] = float(ndd.evaluate(float(x_arr[idx])))
                        is_interp[idx] = True
            else:
                left = valid_indices[valid_indices < i]
                right = valid_indices[valid_indices >= j]
                half = max_nodes // 2
                take_left = min(int(left.size), half)
                take_right = min(int(right.size), max_nodes - take_left)
                if take_left + take_right < max_nodes:
                    take_left = min(int(left.size), max_nodes - take_right)
                win_idx = np.concatenate([left[-take_left:], right[:take_right]])
                ndd = newton_divided_difference(x_arr[win_idx], y_arr[win_idx])
                for idx in range(i, j):
                    filled[idx] = float(ndd.evaluate(float(x_arr[idx])))
                    is_interp[idx] = True
        i = j

    return filled, is_interp
