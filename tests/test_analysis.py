"""Tests for Threshold (Newton-Raphson), Peak (Bisection), and Burden (Integration) analyzers."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pandas as pd
import pytest
from scipy.optimize import brentq

from dengue_ews.data.manifest import REPO_ROOT
from dengue_ews.model.analysis import (
    analyze_thresholds,
    detect_peaks,
    estimate_burden,
    incidence_and_deriv,
    simulate_for_analysis,
)
from dengue_ews.model.forcing import WeatherForcing
from dengue_ews.model.traits import load_model_parameters, r0_squared
from dengue_ews.numerics.errors import observed_order
from dengue_ews.numerics.integration import simpson_composite, trapezoid


def test_threshold_newton_bisection_and_scipy_brentq() -> None:
    """Newton and Bisection threshold roots match each other and scipy.optimize.brentq."""
    params = replace(load_model_parameters(), beta0=0.93379)
    res = analyze_thresholds(params, [20.0, 28.0, 36.0], tol=1e-8)

    assert res.status == "sustained_transmission"
    assert res.t_low_c is not None and res.t_high_c is not None
    assert res.lower_comparison is not None and res.upper_comparison is not None
    assert res.weekly_above_threshold == [False, True, False]

    # Newton converges much faster than Bisection
    assert (
        res.lower_comparison.newton_result.iterations
        < res.lower_comparison.bisection_result.iterations
    )
    assert (
        res.upper_comparison.newton_result.iterations
        < res.upper_comparison.bisection_result.iterations
    )

    # Cross-check against scipy.optimize.brentq
    def g(t: float) -> float:
        return r0_squared(t, params)[0] - 1.0

    sp_low = float(brentq(g, 17.1, res.t_opt_c))
    sp_high = float(brentq(g, res.t_opt_c, 35.8))
    assert res.t_low_c == pytest.approx(sp_low, abs=1e-7)
    assert res.t_high_c == pytest.approx(sp_high, abs=1e-7)

    # Edge case: max R0^2 <= 1 -> no sustained transmission
    low_beta = replace(params, beta0=0.05)
    res_none = analyze_thresholds(low_beta, [28.0, 30.0])
    assert res_none.status == "no_sustained_transmission"
    assert res_none.t_low_c is None and res_none.t_high_c is None
    assert res_none.weekly_above_threshold == [False, False]


def test_peak_detection_matches_fine_grid_and_edge_cases() -> None:
    """Bisection peak matches fine-grid max; handles beyond-horizon, past-peak, multi-peak, knot."""
    df = pd.read_csv(REPO_ROOT / "data" / "processed" / "weekly_pakistan_national.csv")
    df_2013 = df[df["week_start"].str.startswith("2013-")].reset_index(drop=True)
    n_w = len(df_2013)
    forcing = WeatherForcing.from_arrays(
        np.arange(n_w, dtype=np.float64),
        df_2013["avg_temp"].to_numpy(dtype=np.float64),
        df_2013["rainfall"].to_numpy(dtype=np.float64),
    )
    params, ode_res = simulate_for_analysis(
        0.93379, load_model_parameters(), forcing, float(n_w - 1)
    )
    pk = detect_peaks(ode_res, params, forcing, kappa_hat=15650.0, tol=1e-6)
    assert pk.status == "peak_found"

    # Fine-grid verification around detected peak
    fine_t = np.linspace(pk.primary_peak_week - 1.0, pk.primary_peak_week + 1.0, 501)
    fine_inc = [incidence_and_deriv(float(t), ode_res, params, forcing)[0] for t in fine_t]
    t_grid_max = float(fine_t[int(np.argmax(fine_inc))])
    assert pk.primary_peak_week == pytest.approx(t_grid_max, abs=0.02)

    # Edge case 1: peak_beyond_horizon (short 6-week warm run growing monotonically)
    f_grow = WeatherForcing.from_arrays(np.arange(6.0), np.full(6, 30.0), np.zeros(6))
    p_grow, ode_grow = simulate_for_analysis(1.5, load_model_parameters(), f_grow, 5.0)
    pk_grow = detect_peaks(ode_grow, p_grow, f_grow, kappa_hat=1000.0)
    assert pk_grow.status == "peak_beyond_horizon"

    # Edge case 2: already_past_peak (cold 18 C forcing where transmission decays from t=0)
    f_cold = WeatherForcing.from_arrays(np.arange(8.0), np.full(8, 18.0), np.zeros(8))
    p_cold, ode_cold = simulate_for_analysis(0.5, load_model_parameters(), f_cold, 7.0)
    pk_cold = detect_peaks(ode_cold, p_cold, f_cold, kappa_hat=1000.0)
    assert pk_cold.status == "already_past_peak"

    # Edge case 3: multiple peaks + knot peak (sharp temperature drop at knot t=6 and t=14)
    temps_multi = np.array(
        [30.0] * 6 + [16.0] * 3 + [30.0] * 6 + [16.0] * 3
    )
    f_multi = WeatherForcing.from_arrays(np.arange(18.0), temps_multi, np.zeros(18))
    p_multi, ode_multi = simulate_for_analysis(1.5, load_model_parameters(), f_multi, 17.0)
    pk_multi = detect_peaks(ode_multi, p_multi, f_multi, kappa_hat=1000.0)
    assert pk_multi.status == "peak_found"
    assert len(pk_multi.all_incidence_peaks) >= 2


def test_burden_integration_order_and_edge_cases() -> None:
    """Trapezoid & Simpson match ODE C(t) within error order; handles odd/even, zero, high cap."""
    # Smooth constant-temperature run so quadrature achieves clean O(h^2) & O(h^4)
    f_const = WeatherForcing.from_arrays(np.arange(13.0), np.full(13, 30.0), np.zeros(13))
    params, ode_res = simulate_for_analysis(
        1.2, load_model_parameters(), f_const, 12.0, step_h=0.125
    )
    ode_cum = float(ode_res.states[-1, 4] - ode_res.states[0, 4])

    h_vals = np.array([1.0, 0.5, 0.25])
    err_trap = []
    err_simp = []
    for h in h_vals:
        stride = int(round(h / 0.125))
        tg = ode_res.times[::stride]
        rates = np.array(
            [incidence_and_deriv(float(t), ode_res, params, f_const)[0] for t in tg],
            dtype=np.float64,
        )
        err_trap.append(abs(trapezoid(tg, rates).value - ode_cum))
        err_simp.append(abs(simpson_composite(tg, rates).value - ode_cum))

    assert observed_order(h_vals, err_trap).slope > 1.7
    assert observed_order(h_vals, err_simp).slope > 3.5

    # Odd interval count (11 weeks -> 10 intervals even; 12 weeks -> 11 intervals odd)
    b_odd = estimate_burden(ode_res, params, f_const, kappa_hat=1e6, capacity_per_week=10.0)
    assert b_odd.total_cases_ode_cumulative > 0.0
    assert b_odd.discrete_weeks_above_capacity > 0
    assert b_odd.refined_weeks_above_capacity > 0.0

    # Capacity above peak -> 0 discrete & 0.0 refined
    b_high = estimate_burden(ode_res, params, f_const, kappa_hat=1e6, capacity_per_week=1e12)
    assert b_high.discrete_weeks_above_capacity == 0
    assert b_high.refined_weeks_above_capacity == 0.0

    # Zero incidence (kappa_hat=0)
    b_zero = estimate_burden(ode_res, params, f_const, kappa_hat=0.0, capacity_per_week=10.0)
    assert b_zero.total_cases_trapezoid == 0.0
    assert b_zero.total_cases_simpson == 0.0
    assert b_zero.discrete_weeks_above_capacity == 0
    assert b_zero.refined_weeks_above_capacity == 0.0
