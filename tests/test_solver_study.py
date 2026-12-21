"""Tests for dengue ODE solver study, conservation, positivity, and SciPy cross-check."""

from __future__ import annotations

import json
from dataclasses import replace

import numpy as np
import pandas as pd
import pytest
from scipy.integrate import solve_ivp

from dengue_ews.data.manifest import REPO_ROOT
from dengue_ews.forecast.convergence import evaluate_solver_regime
from dengue_ews.model.forcing import WeatherForcing
from dengue_ews.model.rhs import rhs
from dengue_ews.model.traits import load_model_parameters
from dengue_ews.numerics.ode import rk4_solve


def _load_2013_forcing() -> tuple[WeatherForcing, float]:
    df = pd.read_csv(REPO_ROOT / "data" / "processed" / "weekly_pakistan_national.csv")
    df_2013 = df[df["week_start"].str.startswith("2013-")].reset_index(drop=True)
    n_weeks = len(df_2013)
    forcing = WeatherForcing.from_arrays(
        t_knots=np.arange(n_weeks, dtype=np.float64),
        temp_knots=df_2013["avg_temp"].to_numpy(dtype=np.float64),
        rain_knots=df_2013["rainfall"].to_numpy(dtype=np.float64),
        rain_lag_weeks=0,
    )
    return forcing, float(n_weeks - 1)


def test_rk4_reference_matches_scipy_solve_ivp_on_dengue_model() -> None:
    """RK4 at h=1/256 agrees closely with SciPy DOP853 (rtol=1e-10) on 2013 forcing."""
    forcing, t_end = _load_2013_forcing()
    params = replace(load_model_parameters(), beta0=0.40)
    i0 = params.seed_i0
    y0 = np.array([1.0 - i0, i0, 0.0, i0, 0.0], dtype=np.float64)

    def f(t: float, state: np.ndarray) -> np.ndarray:
        return rhs(t, state, params, forcing)

    rk_ref = rk4_solve(f, (0.0, t_end), y0, 1.0 / 256.0)
    sp_res = solve_ivp(
        f,
        (0.0, t_end),
        y0,
        method="DOP853",
        t_eval=np.arange(int(t_end) + 1, dtype=np.float64),
        rtol=1e-10,
        atol=1e-12,
    )
    assert sp_res.success
    rk_weekly = rk_ref.states[::256]
    max_diff = float(np.max(np.abs(rk_weekly - sp_res.y.T)))
    assert max_diff < 1e-8


def test_dengue_conservation_positivity_and_saved_study() -> None:
    """Verify s+i+r == 1 to ~1e-12, Euler h=1 negativity, and solver_study.json."""
    forcing, t_end = _load_2013_forcing()
    params = replace(load_model_parameters(), beta0=0.40)
    i0 = params.seed_i0
    y0 = np.array([1.0 - i0, i0, 0.0, i0, 0.0], dtype=np.float64)

    reg = evaluate_solver_regime(
        regime_name="super_threshold_R0sq_gt_1",
        params=params,
        forcing=forcing,
        y0=y0,
        t_end=t_end,
    )
    for rec in reg.euler_records + reg.rk4_records:
        assert rec.max_conservation_drift < 1e-12

    # Euler at h=1 goes negative due to gamma=1.4/wk; RK4 stays non-negative
    euler_h1 = next(r for r in reg.euler_records if r.h == 1.0)
    rk4_h1 = next(r for r in reg.rk4_records if r.h == 1.0)
    assert euler_h1.went_negative
    assert not rk4_h1.went_negative

    study_path = REPO_ROOT / "data" / "processed" / "solver_study.json"
    assert study_path.exists()
    saved = json.loads(study_path.read_text(encoding="utf-8"))
    assert len(saved["regimes"]) == 2
    assert saved["regimes"][1]["rk4_records"][0]["max_abs_error"] == pytest.approx(
        rk4_h1.max_abs_error, rel=1e-12
    )
