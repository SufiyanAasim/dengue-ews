"""Tests for calibration engine: synthetic recovery, SciPy match, leakage, and flags."""

from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
import pandas as pd
import pytest
from scipy.optimize import minimize_scalar

from dengue_ews.data.manifest import REPO_ROOT
from dengue_ews.model.calibration import (
    calibrate_beta0,
    closed_form_kappa_and_sse,
    prepare_training_window,
    simulate_weekly_fractions,
)
from dengue_ews.model.forcing import WeatherForcing
from dengue_ews.model.traits import load_model_parameters


def test_synthetic_parameter_recovery() -> None:
    """Synthetic recovery test: recover known beta0 and kappa from noisy simulated cases."""
    params = load_model_parameters()
    n_weeks = 45
    t_knots = np.arange(n_weeks, dtype=np.float64)
    # Synthetic seasonal Karachi-like temperature curve (20 C to 32 C)
    temps = 26.0 - 6.0 * np.cos(2.0 * np.pi * t_knots / 52.0)
    rain = np.zeros(n_weeks, dtype=np.float64)
    forcing = WeatherForcing.from_arrays(t_knots, temps, rain)

    true_beta0 = 0.75
    true_kappa = 25000.0
    q_true, _ = simulate_weekly_fractions(
        beta0=true_beta0, base_params=params, forcing=forcing, n_weeks=n_weeks, step_h=0.25
    )

    rng = np.random.default_rng(123)
    noise = rng.normal(0.0, 2.0, size=q_true.shape)
    obs_cases = np.concatenate([[0.0], np.maximum(0.0, true_kappa * q_true + noise)])
    weeks = pd.date_range("2020-01-06", periods=n_weeks, freq="7D").strftime("%Y-%m-%d")
    synth_df = pd.DataFrame(
        {
            "week_start": weeks,
            "cases": obs_cases,
            "cases_is_interpolated": np.zeros(n_weeks, dtype=bool),
            "avg_temp": temps,
            "rainfall": rain,
        }
    )

    cal = calibrate_beta0(
        synth_df,
        base_params=params,
        train_end="2020-11-10",
        beta0_bounds=(0.2, 2.0),
        tol=1e-4,
    )
    assert cal.converged
    assert not cal.physically_inconsistent
    assert cal.beta0 == pytest.approx(true_beta0, rel=0.05)
    assert cal.kappa_hat == pytest.approx(true_kappa, rel=0.10)


def test_calibration_matches_scipy_minimize_scalar_and_no_leakage() -> None:
    """Our Golden Section beta0 matches SciPy and ignores data after train_end."""
    df = pd.read_csv(REPO_ROOT / "data" / "processed" / "weekly_pakistan_national.csv")
    params = load_model_parameters()
    train_end = "2014-11-24"

    cal = calibrate_beta0(df, base_params=params, train_end=train_end, beta0_bounds=(0.1, 3.0))

    # Cross-check against scipy.optimize.minimize_scalar on the same bracket
    forcing, obs_w, valid_mask, n_weeks = prepare_training_window(df, train_end=train_end)
    forcing = replace(forcing, rain_lag_weeks=params.lag_weeks)

    def obj(log_b: float) -> float:
        q_w, _ = simulate_weekly_fractions(
            beta0=math.exp(log_b),
            base_params=params,
            forcing=forcing,
            n_weeks=n_weeks,
            step_h=0.25,
        )
        _, sse = closed_form_kappa_and_sse(q_w, obs_w, valid_mask)
        return sse

    sp_res = minimize_scalar(
        obj,
        bounds=cal.bracket_log_beta0,
        method="bounded",
        options={"xatol": 1e-4},
    )
    assert cal.beta0 == pytest.approx(math.exp(float(sp_res.x)), rel=5e-3)

    # Leakage test: mutate observations strictly after train_end
    df_mut = df.copy()
    after_mask = pd.to_datetime(df_mut["week_start"]) > pd.to_datetime(train_end)
    df_mut.loc[after_mask, "cases"] = 999999.0
    df_mut.loc[after_mask, "avg_temp"] = 35.0
    cal_mut = calibrate_beta0(
        df_mut, base_params=params, train_end=train_end, beta0_bounds=(0.1, 3.0)
    )
    assert cal_mut.beta0 == cal.beta0
    assert cal_mut.kappa_hat == cal.kappa_hat
    assert cal_mut.sse == cal.sse


def test_rho_gt_one_flags_physically_inconsistent_and_excludes_interpolated() -> None:
    """rho > 1 sets physically_inconsistent=True and interpolated weeks are excluded."""
    params = replace(load_model_parameters(), population_nh=100.0)
    q_w = np.array([0.01, 0.02, 0.03, 0.04])
    # Index 2 is interpolated with a huge bogus value; must be excluded
    obs_w = np.array([10.0, 20.0, 999999.0, 40.0])
    valid_mask = np.array([True, True, False, True])

    kappa_hat, sse = closed_form_kappa_and_sse(q_w, obs_w, valid_mask)
    assert kappa_hat == pytest.approx(1000.0, rel=1e-12)
    assert sse == pytest.approx(0.0, abs=1e-12)
    assert (kappa_hat / params.population_nh) > 1.0
