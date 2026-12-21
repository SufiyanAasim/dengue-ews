"""Independent SciPy verification helpers (Rule b: SciPy isolated here and in tests/)."""

from __future__ import annotations

import math
from collections.abc import Callable
from typing import Literal

import numpy as np
from numpy.typing import NDArray
from scipy import integrate, interpolate, optimize  # type: ignore[import-untyped]


def get_builtin_method_function(
    name: Literal["quadratic", "cubic_root", "cos_minus_x", "r0_like"],
) -> tuple[Callable[[float], float], Callable[[float], float]]:
    """Return a clean test function and its derivative for /methods/* endpoints."""
    if name == "quadratic":
        return (lambda x: (x - 3.0) ** 2 + 1.0), (lambda x: 2.0 * (x - 3.0))
    if name == "cubic_root":
        return (lambda x: x**3 - x - 2.0), (lambda x: 3.0 * x**2 - 1.0)
    if name == "cos_minus_x":
        return (lambda x: math.cos(x) - x), (lambda x: -math.sin(x) - 1.0)
    if name == "r0_like":
        return (lambda x: x + 1.0 / max(x, 1e-6)), (lambda x: 1.0 - 1.0 / (max(x, 1e-6) ** 2))
    raise ValueError(f"Unsupported function_name: {name!r}")


def scipy_golden_crosscheck(
    fn: Callable[[float], float],
    a: float,
    b: float,
    mode: Literal["min", "max"],
) -> float:
    """Reference SciPy bounded scalar optimization."""
    obj = fn if mode == "min" else (lambda x: -fn(x))
    res = optimize.minimize_scalar(obj, bounds=(a, b), method="bounded")
    return float(res.x)


def scipy_root_brentq(fn: Callable[[float], float], a: float, b: float) -> float:
    """Reference SciPy bracketed root."""
    return float(optimize.brentq(fn, a, b))


def scipy_root_newton(
    fn: Callable[[float], float],
    df: Callable[[float], float],
    x0: float,
) -> float:
    """Reference SciPy Newton-Raphson root."""
    return float(optimize.newton(fn, x0, fprime=df))


def scipy_linear_interp(
    x: list[float], y: list[float], xq: list[float]
) -> list[float]:
    """Reference SciPy 1D linear interpolation."""
    fn = interpolate.interp1d(np.asarray(x), np.asarray(y), kind="linear")
    return [float(v) for v in fn(np.asarray(xq))]


def scipy_integration_crosscheck(
    x: list[float], y: list[float], rule: Literal["trapezoid", "simpson"]
) -> float:
    """Reference SciPy numerical integration."""
    xa = np.asarray(x, dtype=np.float64)
    ya = np.asarray(y, dtype=np.float64)
    if rule == "trapezoid":
        return float(integrate.trapezoid(ya, x=xa))
    return float(integrate.simpson(ya, x=xa))


def scipy_ode_dop853(
    rhs_fn: Callable[[float, NDArray[np.float64]], NDArray[np.float64]],
    t_span: tuple[float, float],
    y0: NDArray[np.float64],
    t_eval: NDArray[np.float64],
) -> NDArray[np.float64]:
    """Reference SciPy DOP853 ODE integration."""
    sol = integrate.solve_ivp(
        rhs_fn,
        t_span,
        y0,
        method="DOP853",
        t_eval=t_eval,
        rtol=1e-10,
        atol=1e-12,
    )
    return np.asarray(sol.y.T, dtype=np.float64)
