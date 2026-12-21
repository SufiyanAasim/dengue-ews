"""Mathematical audit: run every SciPy cross-check and write the verification report."""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import integrate, interpolate, optimize

from dengue_ews.model.analysis import (
    analyze_thresholds,
    detect_peaks,
    estimate_burden,
    incidence_and_deriv,
    simulate_for_analysis,
)
from dengue_ews.model.calibration import (
    calibrate_beta0,
    closed_form_kappa_and_sse,
    prepare_training_window,
    simulate_weekly_fractions,
)
from dengue_ews.model.forcing import WeatherForcing
from dengue_ews.model.rhs import rhs
from dengue_ews.model.traits import load_model_parameters, r0_squared
from dengue_ews.numerics.integration import simpson_composite, trapezoid
from dengue_ews.numerics.interpolation import linear_interpolate
from dengue_ews.numerics.ode import rk4_solve
from dengue_ews.numerics.optimize import golden_section_search


def main() -> None:
    rows: list[tuple[str, str, float, float, float, float]] = []

    # 1. Linear Interpolation
    x = [0.0, 1.0, 2.0, 3.0]
    y = [1.0, 3.0, 2.0, 5.0]
    xq = [0.5, 1.5, 2.5]
    our_lin = linear_interpolate(x, y, xq)
    sp_lin = interpolate.interp1d(x, y, kind="linear")(xq)
    rows.append((
        "Linear Interpolation",
        "4-knot linear interp at 3 midpoints",
        float(our_lin[1]),
        float(sp_lin[1]),
        float(np.max(np.abs(our_lin - sp_lin))),
        1e-12,
    ))

    # 2. Composite Simpson Integration (exact for cubic; even 8 intervals for SciPy parity)
    xi = np.linspace(0.0, 3.0, 9)
    yi = xi**3 + 2.0 * xi
    our_simp = simpson_composite(xi, yi).value
    sp_simp = float(integrate.simpson(yi, x=xi))
    rows.append((
        "Composite Simpson 1/3+3/8",
        "Integral of x^3 + 2x on [0,3] (8 intervals, exact=29.25)",
        our_simp,
        sp_simp,
        abs(our_simp - sp_simp),
        1e-10,
    ))

    # 3. Trapezoid Integration
    our_trap = trapezoid(xi, yi).value
    sp_trap = float(integrate.trapezoid(yi, x=xi))
    rows.append((
        "Trapezoidal Rule",
        "Integral of x^3 + 2x on [0,3] (9 intervals)",
        our_trap,
        sp_trap,
        abs(our_trap - sp_trap),
        1e-12,
    ))

    # 4. RK4 ODE Solver vs DOP853 on Dengue Model
    df = pd.read_csv("data/processed/weekly_pakistan_national.csv").iloc[:15]
    forcing = WeatherForcing.from_arrays(
        np.arange(len(df), dtype=np.float64),
        df["avg_temp"].to_numpy(dtype=np.float64),
        df["rainfall"].to_numpy(dtype=np.float64),
    )
    params = load_model_parameters()
    y0 = np.array(
        [1.0 - params.seed_i0, params.seed_i0, 0.0, params.seed_i0, 0.0],
        dtype=np.float64,
    )
    def f(t: float, st: np.ndarray) -> np.ndarray:
        return rhs(t, st, params, forcing)

    rk4_res = rk4_solve(f, (0.0, 12.0), y0, 1.0 / 32.0)
    sp_ode = integrate.solve_ivp(f, (0.0, 12.0), y0, method="DOP853", rtol=1e-10, atol=1e-12)
    our_final_c = float(rk4_res.states[-1, 4])
    sp_final_c = float(sp_ode.y[4, -1])
    rows.append((
        "RK4 ODE Solver (h=1/32)",
        "12-week Dengue SIR/SI cumulative C",
        our_final_c,
        sp_final_c,
        abs(our_final_c - sp_final_c),
        1e-7,
    ))

    # 5. Bisection & Newton-Raphson on R0^2(T) - 1 = 0
    th = analyze_thresholds(params, tol=1e-8)
    assert th.lower_comparison is not None
    lo_b = th.lower_comparison.bisection_result.trace[0].a
    hi_b = th.lower_comparison.bisection_result.trace[0].b
    sp_root = float(optimize.brentq(lambda t: r0_squared(t, params)[0] - 1.0, lo_b, hi_b))
    rows.append((
        "Newton-Raphson Root",
        "Lower critical temp R0^2(T) - 1 = 0",
        th.lower_comparison.newton_result.root,
        sp_root,
        abs(th.lower_comparison.newton_result.root - sp_root),
        1e-6,
    ))
    rows.append((
        "Bisection Root",
        "Lower critical temp R0^2(T) - 1 = 0",
        th.lower_comparison.bisection_result.root,
        sp_root,
        abs(th.lower_comparison.bisection_result.root - sp_root),
        1e-6,
    ))

    # 6. Golden Section Search on scalar function
    gs = golden_section_search(lambda z: (z - 3.0) ** 2 + 1.0, 0.0, 6.0, tol=1e-6, mode="min")
    sp_gs = float(
        optimize.minimize_scalar(
            lambda z: (z - 3.0) ** 2 + 1.0, bounds=(0.0, 6.0), method="bounded"
        ).x
    )
    rows.append((
        "Golden Section Search",
        "Minimize (x-3)^2 + 1 on [0, 6]",
        gs.x_opt,
        sp_gs,
        abs(gs.x_opt - sp_gs),
        1e-5,
    ))

    # 7. Calibration vs SciPy minimize_scalar
    full_df = pd.read_csv("data/processed/weekly_pakistan_national.csv")
    cal = calibrate_beta0(full_df, base_params=params, train_end="2013-12-23", tol=1e-4)
    c_forc, c_obs, c_mask, c_nw = prepare_training_window(full_df, train_end="2013-12-23")
    def cal_obj(lb: float) -> float:
        qw, _ = simulate_weekly_fractions(
            beta0=math.exp(lb), base_params=params, forcing=c_forc, n_weeks=c_nw
        )
        return closed_form_kappa_and_sse(qw, c_obs, c_mask)[1]
    sp_cal = math.exp(
        float(
            optimize.minimize_scalar(
                cal_obj, bounds=cal.bracket_log_beta0, method="bounded"
            ).x
        )
    )
    rows.append((
        "Model Calibration (beta0)",
        "2013 Dengue SSE minimization",
        cal.beta0,
        sp_cal,
        abs(cal.beta0 - sp_cal),
        5e-3,
    ))

    # 8. Peak Detection & Burden
    _, ode_an = simulate_for_analysis(params.beta0, params, forcing, 12.0, step_h=0.25)
    kappa = params.population_nh * 1e-4
    pk = detect_peaks(ode_an, params, forcing, kappa_hat=kappa, tol=1e-6)
    if pk.all_incidence_peaks and pk.all_incidence_peaks[0].bisection_result is not None:
        tr0 = pk.all_incidence_peaks[0].bisection_result.trace[0]
        sp_pk = float(
            optimize.brentq(
                lambda tt: incidence_and_deriv(tt, ode_an, params, forcing)[1], tr0.a, tr0.b
            )
        )
        rows.append((
            "Peak Detection (Bisection)",
            "d(incidence)/dt = 0 over 12w",
            pk.primary_peak_week,
            sp_pk,
            abs(pk.primary_peak_week - sp_pk),
            1e-4,
        ))
    bd = estimate_burden(ode_an, params, forcing, kappa_hat=kappa, capacity_per_week=500.0)
    t_w = ode_an.times[::4]
    r_w = np.array(
        [kappa * incidence_and_deriv(float(tw), ode_an, params, forcing)[0] for tw in t_w]
    )
    sp_bd = float(integrate.simpson(r_w, x=t_w))
    rows.append((
        "Burden (Simpson)",
        "12w Dengue cumulative reported cases",
        bd.total_cases_simpson,
        sp_bd,
        abs(bd.total_cases_simpson - sp_bd),
        1e-6,
    ))

    lines = [
        "# Mathematical Verification Report (From-Scratch vs SciPy)",
        "",
        "| Method | Test Problem | Our Result | Reference (SciPy) "
        "| Abs Diff | Tolerance | Status |",
        "| :--- | :--- | ---: | ---: | ---: | ---: | :---: |",
    ]
    all_ok = True
    for name, prob, ours, ref, diff, tol in rows:
        ok = diff <= tol
        all_ok = all_ok and ok
        lines.append(
            f"| {name} | {prob} | {ours:.8g} | {ref:.8g} "
            f"| {diff:.3e} | {tol:.1e} | {'PASS' if ok else 'FAIL'} |"
        )
    Path("docs/development/verification-report.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8", newline="\n"
    )
    print(f"Wrote docs/development/verification-report.md ({len(rows)} checks, all_ok={all_ok}).")
    assert all_ok, "One or more mathematical cross-checks exceeded tolerance!"


if __name__ == "__main__":
    main()
