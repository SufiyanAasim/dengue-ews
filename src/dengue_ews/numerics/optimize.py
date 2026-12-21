"""From-scratch Golden Section Search and unimodality scan (Lab 13, D3)."""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

import numpy as np
from numpy.typing import NDArray

ScalarFunc = Callable[[float], float]
OptMode = Literal["min", "max"]

INV_PHI: float = (math.sqrt(5.0) - 1.0) / 2.0  # ~0.6180339887498949


@dataclass(frozen=True)
class GoldenSectionTraceRow:
    """Single Golden Section Search iteration matching calibration_trace columns."""

    iteration: int
    a: float
    b: float
    c: float
    d: float
    fc: float
    fd: float


@dataclass(frozen=True)
class GoldenSectionResult:
    """Result of Golden Section Search optimization."""

    x_opt: float
    f_opt: float
    iterations: int
    converged: bool
    n_evals: int
    mode: OptMode
    trace: list[GoldenSectionTraceRow]


@dataclass(frozen=True)
class UnimodalityScanResult:
    """Result of coarse grid scan checking unimodality before Golden Section."""

    n_points: int
    n_local_minima: int
    n_local_maxima: int
    is_unimodal_min: bool
    is_unimodal_max: bool
    min_x: float
    min_f: float
    max_x: float
    max_f: float
    grid_x: NDArray[np.float64]
    grid_f: NDArray[np.float64]


def golden_section_search(
    f: ScalarFunc,
    a: float,
    b: float,
    tol: float = 1e-6,
    mode: OptMode = "min",
    max_iter: int = 200,
) -> GoldenSectionResult:
    """Optimize unimodal f on [a, b] using Golden Section Search with 1 eval per step."""
    if mode not in ("min", "max"):
        raise ValueError(f"mode must be 'min' or 'max', got {mode!r}")
    if not (np.isfinite(a) and np.isfinite(b) and np.isfinite(tol)):
        raise ValueError("a, b, and tol must be finite")
    if a >= b:
        raise ValueError(f"Interval must satisfy a < b, got [{a}, {b}]")
    if tol <= 0.0:
        raise ValueError(f"Tolerance tol must be positive, got {tol}")
    if max_iter < 1:
        raise ValueError(f"max_iter must be >= 1, got {max_iter}")

    left = float(a)
    right = float(b)
    c = right - INV_PHI * (right - left)
    d = left + INV_PHI * (right - left)
    fc = float(f(c))
    fd = float(f(d))
    n_evals = 2
    if not (np.isfinite(fc) and np.isfinite(fd)):
        raise ValueError("Objective returned non-finite value during initialization")

    trace: list[GoldenSectionTraceRow] = []
    iterations = 0
    converged = False

    while (right - left) > tol and iterations < max_iter:
        iterations += 1
        trace.append(
            GoldenSectionTraceRow(
                iteration=iterations,
                a=left,
                b=right,
                c=c,
                d=d,
                fc=fc,
                fd=fd,
            )
        )
        choose_left = (fc < fd) if mode == "min" else (fc > fd)
        if choose_left:
            right = d
            d = c
            fd = fc
            c = right - INV_PHI * (right - left)
            fc = float(f(c))
        else:
            left = c
            c = d
            fc = fd
            d = left + INV_PHI * (right - left)
            fd = float(f(d))
        n_evals += 1
        if not (np.isfinite(fc) and np.isfinite(fd)):
            raise ValueError(f"Objective returned non-finite value at iteration {iterations}")

    if (right - left) <= tol:
        converged = True

    choose_c = (fc <= fd) if mode == "min" else (fc >= fd)
    x_opt = c if choose_c else d
    f_opt = fc if choose_c else fd

    return GoldenSectionResult(
        x_opt=float(x_opt),
        f_opt=float(f_opt),
        iterations=iterations,
        converged=converged,
        n_evals=n_evals,
        mode=mode,
        trace=trace,
    )


def unimodality_scan(
    f: ScalarFunc,
    a: float,
    b: float,
    n: int = 25,
) -> UnimodalityScanResult:
    """Coarse grid scan counting local minima and maxima on [a, b] (M4 prerequisite)."""
    if not (np.isfinite(a) and np.isfinite(b)) or a >= b:
        raise ValueError(f"Interval must satisfy finite a < b, got [{a}, {b}]")
    if n < 3:
        raise ValueError(f"Grid size n must be >= 3, got {n}")

    grid_x = np.linspace(float(a), float(b), int(n), dtype=np.float64)
    grid_f = np.array([float(f(float(x))) for x in grid_x], dtype=np.float64)
    if not np.all(np.isfinite(grid_f)):
        raise ValueError("Objective returned non-finite value during unimodality scan")

    local_mins = 0
    local_maxs = 0
    for i in range(1, int(n) - 1):
        if grid_f[i] < grid_f[i - 1] and grid_f[i] <= grid_f[i + 1]:
            local_mins += 1
        elif grid_f[i] > grid_f[i - 1] and grid_f[i] >= grid_f[i + 1]:
            local_maxs += 1

    idx_min = int(np.argmin(grid_f))
    idx_max = int(np.argmax(grid_f))
    return UnimodalityScanResult(
        n_points=int(n),
        n_local_minima=local_mins,
        n_local_maxima=local_maxs,
        is_unimodal_min=local_mins <= 1,
        is_unimodal_max=local_maxs <= 1,
        min_x=float(grid_x[idx_min]),
        min_f=float(grid_f[idx_min]),
        max_x=float(grid_x[idx_max]),
        max_f=float(grid_f[idx_max]),
        grid_x=grid_x,
        grid_f=grid_f,
    )
