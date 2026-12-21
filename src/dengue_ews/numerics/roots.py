"""From-scratch root-finding algorithms with full iteration traces (Labs 4 & 5)."""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

import numpy as np

ScalarFunc = Callable[[float], float]

BisectionStatus = Literal[
    "converged_tol",
    "converged_exact_mid",
    "converged_endpoint",
    "max_iter_exceeded",
]

NewtonStatus = Literal[
    "converged",
    "zero_derivative",
    "diverged",
    "nan_encountered",
    "max_iter_exceeded",
]


@dataclass(frozen=True)
class BisectionTraceRow:
    """Single Bisection iteration record."""

    iteration: int
    a: float
    b: float
    mid: float
    f_mid: float
    width: float


@dataclass(frozen=True)
class BisectionResult:
    """Result of Bisection root-finding."""

    root: float
    f_root: float
    iterations: int
    converged: bool
    status: BisectionStatus
    n_evals: int
    theoretical_iterations: int
    trace: list[BisectionTraceRow]


@dataclass(frozen=True)
class NewtonTraceRow:
    """Single Newton-Raphson iteration record."""

    iteration: int
    x: float
    fx: float
    dfx: float
    step: float
    residual: float


@dataclass(frozen=True)
class NewtonResult:
    """Result of Newton-Raphson root-finding."""

    root: float
    f_root: float
    iterations: int
    converged: bool
    status: NewtonStatus
    n_evals: int
    trace: list[NewtonTraceRow]


def bisection_required_iterations(a: float, b: float, tol: float) -> int:
    """Theoretical Bisection step count ceil(log2((b - a) / tol))."""
    if not (np.isfinite(a) and np.isfinite(b) and np.isfinite(tol)):
        raise ValueError("a, b, and tol must be finite")
    if a >= b:
        raise ValueError(f"Interval must satisfy a < b, got [{a}, {b}]")
    if tol <= 0.0:
        raise ValueError(f"Tolerance tol must be positive, got {tol}")
    width = b - a
    if width <= tol:
        return 0
    return int(math.ceil(math.log2(width / tol)))


def bisection(
    f: ScalarFunc,
    a: float,
    b: float,
    tol: float = 1e-8,
    max_iter: int = 100,
) -> BisectionResult:
    """Find a root of f on [a, b] via Bisection, verifying the IVT bracket (Lab 4)."""
    if max_iter < 1:
        raise ValueError(f"max_iter must be >= 1, got {max_iter}")
    theo_n = bisection_required_iterations(a, b, tol)

    fa = float(f(a))
    fb = float(f(b))
    n_evals = 2
    if not (np.isfinite(fa) and np.isfinite(fb)):
        raise ValueError("f(a) and f(b) must be finite")

    trace: list[BisectionTraceRow] = []
    if fa == 0.0:
        return BisectionResult(
            root=float(a),
            f_root=fa,
            iterations=0,
            converged=True,
            status="converged_endpoint",
            n_evals=n_evals,
            theoretical_iterations=theo_n,
            trace=trace,
        )
    if fb == 0.0:
        return BisectionResult(
            root=float(b),
            f_root=fb,
            iterations=0,
            converged=True,
            status="converged_endpoint",
            n_evals=n_evals,
            theoretical_iterations=theo_n,
            trace=trace,
        )
    if fa * fb > 0.0:
        raise ValueError(
            f"Interval [{a}, {b}] does not bracket a root: f(a)={fa}, f(b)={fb} have same sign"
        )

    left = float(a)
    right = float(b)
    for it in range(1, max_iter + 1):
        mid = 0.5 * (left + right)
        width = right - left
        f_mid = float(f(mid))
        n_evals += 1
        if not np.isfinite(f_mid):
            raise ValueError(f"Non-finite f(mid)={f_mid} at mid={mid}")

        trace.append(
            BisectionTraceRow(
                iteration=it,
                a=left,
                b=right,
                mid=mid,
                f_mid=f_mid,
                width=width,
            )
        )
        if f_mid == 0.0:
            return BisectionResult(
                root=mid,
                f_root=f_mid,
                iterations=it,
                converged=True,
                status="converged_exact_mid",
                n_evals=n_evals,
                theoretical_iterations=theo_n,
                trace=trace,
            )
        if fa * f_mid < 0.0:
            right = mid
            fb = f_mid
        else:
            left = mid
            fa = f_mid

        if (right - left) <= tol:
            return BisectionResult(
                root=0.5 * (left + right),
                f_root=f_mid,
                iterations=it,
                converged=True,
                status="converged_tol",
                n_evals=n_evals,
                theoretical_iterations=theo_n,
                trace=trace,
            )

    mid = 0.5 * (left + right)
    return BisectionResult(
        root=mid,
        f_root=float(f(mid)),
        iterations=max_iter,
        converged=False,
        status="max_iter_exceeded",
        n_evals=n_evals + 1,
        theoretical_iterations=theo_n,
        trace=trace,
    )


def newton_raphson(
    f: ScalarFunc,
    df: ScalarFunc | None,
    x0: float,
    tol: float = 1e-8,
    max_iter: int = 50,
    *,
    deriv_eps: float = 1e-6,
    min_deriv: float = 1e-14,
    max_step: float = 1e6,
) -> NewtonResult:
    """Find a root of f starting at x0 via Newton-Raphson with explicit guards (Lab 5)."""
    if not np.isfinite(x0) or not np.isfinite(tol) or tol <= 0.0:
        raise ValueError("x0 must be finite and tol must be finite and positive")
    if max_iter < 1:
        raise ValueError(f"max_iter must be >= 1, got {max_iter}")

    x = float(x0)
    n_evals = 0
    trace: list[NewtonTraceRow] = []

    for it in range(1, max_iter + 1):
        fx = float(f(x))
        n_evals += 1
        if df is not None:
            dfx = float(df(x))
            n_evals += 1
        else:
            h = deriv_eps * max(1.0, abs(x))
            dfx = (float(f(x + h)) - float(f(x - h))) / (2.0 * h)
            n_evals += 2

        if not (np.isfinite(fx) and np.isfinite(dfx)):
            return NewtonResult(
                root=x,
                f_root=fx,
                iterations=it - 1,
                converged=False,
                status="nan_encountered",
                n_evals=n_evals,
                trace=trace,
            )

        if abs(dfx) <= min_deriv:
            if abs(fx) <= tol:
                return NewtonResult(
                    root=x,
                    f_root=fx,
                    iterations=it - 1,
                    converged=True,
                    status="converged",
                    n_evals=n_evals,
                    trace=trace,
                )
            return NewtonResult(
                root=x,
                f_root=fx,
                iterations=it - 1,
                converged=False,
                status="zero_derivative",
                n_evals=n_evals,
                trace=trace,
            )

        step = -fx / dfx
        x_next = x + step
        trace.append(
            NewtonTraceRow(
                iteration=it,
                x=x,
                fx=fx,
                dfx=dfx,
                step=step,
                residual=abs(fx),
            )
        )

        if not np.isfinite(x_next) or abs(step) > max_step or abs(x_next) > 1e12:
            return NewtonResult(
                root=x,
                f_root=fx,
                iterations=it,
                converged=False,
                status="diverged",
                n_evals=n_evals,
                trace=trace,
            )

        fx_next = float(f(x_next))
        n_evals += 1
        if not np.isfinite(fx_next):
            return NewtonResult(
                root=x_next,
                f_root=fx_next,
                iterations=it,
                converged=False,
                status="nan_encountered",
                n_evals=n_evals,
                trace=trace,
            )

        if abs(step) <= tol and abs(fx_next) <= tol:
            return NewtonResult(
                root=x_next,
                f_root=fx_next,
                iterations=it,
                converged=True,
                status="converged",
                n_evals=n_evals,
                trace=trace,
            )

        x = x_next

    return NewtonResult(
        root=x,
        f_root=float(f(x)),
        iterations=max_iter,
        converged=False,
        status="max_iter_exceeded",
        n_evals=n_evals + 1,
        trace=trace,
    )
