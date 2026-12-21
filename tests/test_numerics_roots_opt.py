"""Tests for Bisection, Newton-Raphson, Golden Section Search, and unimodality scan."""

from __future__ import annotations

import math

import numpy as np
import pytest
from scipy import optimize as sp_opt

from dengue_ews.numerics.optimize import (
    INV_PHI,
    golden_section_search,
    unimodality_scan,
)
from dengue_ews.numerics.roots import (
    bisection,
    bisection_required_iterations,
    newton_raphson,
)


def test_bisection_known_roots_halving_and_scipy() -> None:
    """Bisection solves known roots, halves width each step, and matches SciPy."""
    cases = [
        (lambda x: x * x - 2.0, 1.0, 2.0, math.sqrt(2.0)),
        (lambda x: math.cos(x) - x, 0.0, 1.0, 0.7390851332151607),
        (lambda x: x**3 - x - 2.0, 1.0, 2.0, 1.5213797068045676),
        # Lab 4 Task 1a: x^3 - 9x + 1 = 0 on [2, 4]
        (
            lambda x: x**3 - 9.0 * x + 1.0,
            2.0,
            4.0,
            float(sp_opt.brentq(lambda x: x**3 - 9 * x + 1, 2, 4)),
        ),
    ]
    for fn, a, b, expected in cases:
        res = bisection(fn, a, b, tol=1e-10, max_iter=100)
        assert res.converged
        assert res.root == pytest.approx(expected, abs=1e-9)
        assert res.root == pytest.approx(float(sp_opt.bisect(fn, a, b, xtol=1e-11)), abs=1e-9)
        assert res.iterations <= res.theoretical_iterations

        # Verify width halves every iteration
        for idx in range(1, len(res.trace)):
            assert res.trace[idx].width == pytest.approx(0.5 * res.trace[idx - 1].width, rel=1e-12)

    # Endpoint and exact midpoint roots
    r_end_a = bisection(lambda x: x - 1.0, 1.0, 3.0)
    assert r_end_a.status == "converged_endpoint" and r_end_a.root == 1.0
    r_end_b = bisection(lambda x: x - 3.0, 1.0, 3.0)
    assert r_end_b.status == "converged_endpoint" and r_end_b.root == 3.0
    r_mid = bisection(lambda x: x - 2.0, 1.0, 3.0)
    assert r_mid.status == "converged_exact_mid" and r_mid.root == 2.0
    assert bisection_required_iterations(0.0, 1.0, 2.0) == 0


def test_newton_raphson_quadratic_convergence_and_lab5() -> None:
    """Newton-Raphson matches SciPy, supports df=None, and shows quadratic e_{n+1}/e_n^2."""
    # x^2 - 2 = 0
    f1 = lambda x: x * x - 2.0  # noqa: E731
    df1 = lambda x: 2.0 * x  # noqa: E731
    res = newton_raphson(f1, df1, 1.5, tol=1e-12, max_iter=20)
    assert res.converged and res.status == "converged"
    assert res.root == pytest.approx(math.sqrt(2.0), abs=1e-12)

    # Verify quadratic convergence ratio e_{n+1} / e_n^2 stays bounded
    errs = [abs(row.x - math.sqrt(2.0)) for row in res.trace] + [abs(res.root - math.sqrt(2.0))]
    for k in range(len(errs) - 2):
        if errs[k] > 1e-10 and errs[k + 1] > 1e-14:
            ratio = errs[k + 1] / (errs[k] ** 2)
            assert ratio < 1.0

    # Lab 5 Task 1a: cos(x) - x * exp(x) = 0 with x0 = 1 (using df=None finite-diff)
    f_lab5 = lambda x: math.cos(x) - x * math.exp(x)  # noqa: E731
    res_lab5 = newton_raphson(f_lab5, None, 1.0, tol=1e-10, max_iter=30)
    sp_root = float(sp_opt.newton(f_lab5, 1.0, tol=1e-11))
    assert res_lab5.converged
    assert res_lab5.root == pytest.approx(sp_root, abs=1e-9)


def test_golden_section_known_optima_reuse_and_scipy() -> None:
    """Golden Section shrinks by ~0.618, uses iter+2 evals, and matches SciPy."""
    cases = [
        (lambda x: (x - 3.0) ** 2, 0.0, 5.0, 3.0, "min"),
        (lambda x: x + 1.0 / x, 0.1, 5.0, 1.0, "min"),
        # Non-quadratic unimodal function: exp(x) - 4x -> min at ln(4)
        (lambda x: math.exp(x) - 4.0 * x, 0.0, 3.0, math.log(4.0), "min"),
        # Lab 13 Task 4a: x^2 + 2x on [-3, 5] -> min at -1
        (lambda x: x**2 + 2.0 * x, -3.0, 5.0, -1.0, "min"),
        # Lab 13 Task 4b: 0.5 - x*exp(-x^2) + 2x on [0, 2] -> max at 2.0
        (lambda x: 0.5 - x * math.exp(-(x**2)) + 2.0 * x, 0.0, 2.0, 2.0, "max"),
    ]
    for fn, a, b, expected_x, mode in cases:
        res = golden_section_search(fn, a, b, tol=1e-7, mode=mode)  # type: ignore[arg-type]
        assert res.converged
        assert res.n_evals == res.iterations + 2
        assert res.x_opt == pytest.approx(expected_x, abs=1e-5)

        if mode == "min":
            sp_res = sp_opt.minimize_scalar(
                fn, bounds=(a, b), method="bounded", options={"xatol": 1e-8}
            )
            assert res.x_opt == pytest.approx(float(sp_res.x), abs=1e-5)

        # Verify interval shrinks by INV_PHI every step
        for idx in range(1, len(res.trace)):
            w_prev = res.trace[idx - 1].b - res.trace[idx - 1].a
            w_cur = res.trace[idx].b - res.trace[idx].a
            assert w_cur == pytest.approx(INV_PHI * w_prev, rel=1e-11)


def test_unimodality_scan_and_all_failure_statuses() -> None:
    """Exercise unimodality warning and every failure status in roots and optimize."""
    # Non-unimodal function on [0, 4]
    scan_multi = unimodality_scan(lambda x: math.sin(3.0 * x), 0.0, 4.0, n=40)
    assert scan_multi.n_local_minima >= 2
    assert not scan_multi.is_unimodal_min

    scan_uni = unimodality_scan(lambda x: (x - 2.0) ** 2, 0.0, 4.0, n=25)
    assert scan_uni.is_unimodal_min and scan_uni.n_local_minima == 1

    # Bisection failures
    with pytest.raises(ValueError, match="does not bracket"):
        bisection(lambda x: x * x + 1.0, -1.0, 1.0)
    r_max_bis = bisection(lambda x: x * x - 2.0, 1.0, 2.0, tol=1e-12, max_iter=3)
    assert not r_max_bis.converged and r_max_bis.status == "max_iter_exceeded"

    # Newton-Raphson failure statuses
    r_zero_df = newton_raphson(lambda x: x * x + 1.0, lambda x: 2.0 * x, 0.0)
    assert not r_zero_df.converged and r_zero_df.status == "zero_derivative"

    r_div = newton_raphson(
        lambda x: math.atan(x) - 1.0,
        lambda x: 1.0 / (1.0 + x * x),
        5.0,
        max_step=5.0,
    )
    assert not r_div.converged and r_div.status == "diverged"

    r_nan = newton_raphson(
        lambda x: float(np.sqrt(x)) + 1.0 if x >= 0.0 else float("nan"),
        lambda x: 0.5 / float(np.sqrt(x)) if x > 0.0 else float("nan"),
        0.25,
    )
    assert not r_nan.converged and r_nan.status == "nan_encountered"

    # Oscillating f(x) = x^3 - 2x + 2 starting at x0=0 cycles 0 -> 1 -> 0 -> 1
    r_max_nr = newton_raphson(
        lambda x: x**3 - 2.0 * x + 2.0, lambda x: 3.0 * x**2 - 2.0, 0.0, max_iter=5
    )
    assert not r_max_nr.converged and r_max_nr.status == "max_iter_exceeded"

    # Invalid argument guards
    with pytest.raises(ValueError):
        bisection_required_iterations(2.0, 1.0, 1e-3)
    with pytest.raises(ValueError):
        bisection_required_iterations(0.0, 1.0, -1e-3)
    with pytest.raises(ValueError):
        bisection_required_iterations(np.nan, 1.0, 1e-3)
    with pytest.raises(ValueError):
        bisection(lambda x: x, 0.0, 1.0, max_iter=0)
    with pytest.raises(ValueError):
        newton_raphson(lambda x: x, None, np.nan)
    with pytest.raises(ValueError):
        newton_raphson(lambda x: x, None, 1.0, max_iter=0)
    with pytest.raises(ValueError):
        golden_section_search(lambda x: x, 0.0, 1.0, mode="invalid")  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        golden_section_search(lambda x: x, 2.0, 1.0)
    with pytest.raises(ValueError):
        golden_section_search(lambda x: x, 0.0, 1.0, tol=0.0)
    with pytest.raises(ValueError):
        golden_section_search(lambda x: x, 0.0, 1.0, max_iter=0)
    with pytest.raises(ValueError):
        golden_section_search(lambda x: np.nan, 0.0, 1.0)
    with pytest.raises(ValueError):
        unimodality_scan(lambda x: x, 0.0, 1.0, n=2)
