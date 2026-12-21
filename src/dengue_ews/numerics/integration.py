"""From-scratch numerical integration rules (Labs 9, 10 & Decision D10)."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import ArrayLike, NDArray


@dataclass(frozen=True)
class IntegrationResult:
    """Result of a composite numerical quadrature rule.

    contributions holds the per-interval (Trapezoid) or per-panel (Simpson 1/3, 3/8,
    composite) sub-integrals, whose sum equals value.
    """

    value: float
    n_intervals: int
    contributions: NDArray[np.float64]
    method: str


def _validate_xy(x: ArrayLike, y: ArrayLike) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    x_arr = np.asarray(x, dtype=np.float64)
    y_arr = np.asarray(y, dtype=np.float64)
    if x_arr.ndim != 1 or y_arr.ndim != 1:
        raise ValueError("x and y must be 1D arrays")
    if x_arr.size != y_arr.size:
        raise ValueError(f"x and y must have equal length ({x_arr.size} != {y_arr.size})")
    if x_arr.size < 2:
        raise ValueError("At least 2 points (1 interval) are required for integration")
    if not np.all(np.isfinite(x_arr)) or not np.all(np.isfinite(y_arr)):
        raise ValueError("x and y must be finite (no NaN or Inf)")
    if not np.all(np.diff(x_arr) > 0.0):
        raise ValueError("x must be strictly increasing")
    return x_arr, y_arr


def _validate_uniform_spacing(x_arr: NDArray[np.float64], rtol: float = 1e-7) -> float:
    diffs = np.diff(x_arr)
    h = float(np.mean(diffs))
    if not np.all(np.abs(diffs - h) <= rtol * max(1.0, h)):
        raise ValueError("x grid must be uniformly spaced for Simpson quadrature")
    return h


def trapezoid(x: ArrayLike, y: ArrayLike) -> IntegrationResult:
    """Composite trapezoidal rule supporting uniform and unequal spacing (Lab 9 & 10)."""
    x_arr, y_arr = _validate_xy(x, y)
    h = np.diff(x_arr)
    contributions = 0.5 * h * (y_arr[:-1] + y_arr[1:])
    return IntegrationResult(
        value=float(np.sum(contributions)),
        n_intervals=int(h.size),
        contributions=contributions,
        method="trapezoid",
    )


def simpson_one_third(x: ArrayLike, y: ArrayLike) -> IntegrationResult:
    """Composite Simpson's 1/3 rule on uniformly spaced grid with even interval count (Lab 9)."""
    x_arr, y_arr = _validate_xy(x, y)
    n = int(x_arr.size) - 1
    if n < 2 or n % 2 != 0:
        raise ValueError(f"Simpson's 1/3 rule requires an even number of intervals >= 2, got {n}")
    h = _validate_uniform_spacing(x_arr)

    n_panels = n // 2
    contributions = np.empty(n_panels, dtype=np.float64)
    for k in range(n_panels):
        i = 2 * k
        contributions[k] = (h / 3.0) * (
            float(y_arr[i]) + 4.0 * float(y_arr[i + 1]) + float(y_arr[i + 2])
        )
    return IntegrationResult(
        value=float(np.sum(contributions)),
        n_intervals=n,
        contributions=contributions,
        method="simpson_1_3",
    )


def simpson_three_eight(x: ArrayLike, y: ArrayLike) -> IntegrationResult:
    """Composite Simpson's 3/8 rule on uniform grid with interval count divisible by 3 (Lab 10)."""
    x_arr, y_arr = _validate_xy(x, y)
    n = int(x_arr.size) - 1
    if n < 3 or n % 3 != 0:
        raise ValueError(
            f"Simpson's 3/8 rule requires a number of intervals divisible by 3 (>= 3), got {n}"
        )
    h = _validate_uniform_spacing(x_arr)

    n_panels = n // 3
    contributions = np.empty(n_panels, dtype=np.float64)
    for k in range(n_panels):
        i = 3 * k
        contributions[k] = (3.0 * h / 8.0) * (
            float(y_arr[i])
            + 3.0 * float(y_arr[i + 1])
            + 3.0 * float(y_arr[i + 2])
            + float(y_arr[i + 3])
        )
    return IntegrationResult(
        value=float(np.sum(contributions)),
        n_intervals=n,
        contributions=contributions,
        method="simpson_3_8",
    )


def simpson_composite(x: ArrayLike, y: ArrayLike) -> IntegrationResult:
    """Simpson 1/3 on the even part, plus Simpson 3/8 on the last 3 intervals if odd (D10)."""
    x_arr, y_arr = _validate_xy(x, y)
    n = int(x_arr.size) - 1
    if n < 2:
        raise ValueError(f"Composite Simpson rule requires at least 2 intervals, got {n}")
    h = _validate_uniform_spacing(x_arr)

    if n % 2 == 0:
        return simpson_one_third(x_arr, y_arr)

    if n == 3:
        return simpson_three_eight(x_arr, y_arr)

    # Odd n >= 5: 1/3 on first n - 3 (even) intervals, 3/8 on last 3 intervals
    n_even = n - 3
    n_13_panels = n_even // 2
    contributions = np.empty(n_13_panels + 1, dtype=np.float64)
    for k in range(n_13_panels):
        i = 2 * k
        contributions[k] = (h / 3.0) * (
            float(y_arr[i]) + 4.0 * float(y_arr[i + 1]) + float(y_arr[i + 2])
        )
    contributions[-1] = (3.0 * h / 8.0) * (
        float(y_arr[n - 3])
        + 3.0 * float(y_arr[n - 2])
        + 3.0 * float(y_arr[n - 1])
        + float(y_arr[n])
    )
    return IntegrationResult(
        value=float(np.sum(contributions)),
        n_intervals=n,
        contributions=contributions,
        method="simpson_composite",
    )
