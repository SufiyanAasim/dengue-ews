"""Tests for leakage-proof forecasting, baselines, error bands, risk rules, and verdict."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

from dengue_ews.forecast import (
    BacktestConfig,
    RiskRules,
    compute_backtest_error_bands,
    evaluate_risk_level,
    forecast,
    generate_verdict,
    persistence_forecast,
    run_backtest,
    seasonal_naive_forecast,
)
from dengue_ews.model.traits import load_model_parameters


def _make_synthetic_weekly_table(n_years: int = 3, start: str = "2013-01-07") -> pd.DataFrame:
    """Create a labelled synthetic weekly table for fast deterministic unit tests."""
    n_weeks = n_years * 52
    dates = pd.date_range(start=start, periods=n_weeks, freq="W-MON")
    w = np.arange(n_weeks, dtype=np.float64)
    temp = 27.0 + 5.0 * np.sin(2.0 * np.pi * (w - 12.0) / 52.0)
    rain = 10.0 + 15.0 * np.maximum(0.0, np.sin(2.0 * np.pi * (w - 22.0) / 52.0))
    hum = 60.0 + 15.0 * np.sin(2.0 * np.pi * (w - 20.0) / 52.0)
    cases = np.round(20.0 + 250.0 * np.maximum(0.0, np.sin(2.0 * np.pi * (w - 28.0) / 52.0)) ** 2)

    return pd.DataFrame(
        {
            "week_start": [str(d.date()) for d in dates],
            "cases": cases,
            "cases_is_interpolated": [False] * n_weeks,
            "case_definition": ["Confirmed"] * n_weeks,
            "case_source_id": ["synthetic_test"] * n_weeks,
            "avg_temp": temp,
            "rainfall": rain,
            "humidity": hum,
            "weather_is_interpolated": [False] * n_weeks,
            "weather_source_id": ["synthetic_test"] * n_weeks,
        }
    )


def test_leakage_future_modification_leaves_forecast_identical() -> None:
    """Changing any observation strictly after origin must not alter forecast or baselines."""
    df = _make_synthetic_weekly_table(n_years=3)
    origin = df["week_start"].iloc[115]

    df_corrupt = df.copy()
    after_mask = pd.to_datetime(df_corrupt["week_start"]) > pd.to_datetime(origin)
    df_corrupt.loc[after_mask, "cases"] = 999999.0
    df_corrupt.loc[after_mask, "avg_temp"] = 45.0
    df_corrupt.loc[after_mask, "rainfall"] = 500.0
    df_corrupt.loc[after_mask, "humidity"] = 99.0

    for mode in ("climatology", "persistence"):
        fc1 = forecast(df, origin=origin, horizon_weeks=8, weather_mode=mode, n_scan=10, tol=1e-3)
        fc2 = forecast(
            df_corrupt, origin=origin, horizon_weeks=8, weather_mode=mode, n_scan=10, tol=1e-3
        )
        assert np.array_equal(fc1.predicted_cases, fc2.predicted_cases)
        assert fc1.calibration.beta0 == fc2.calibration.beta0
        assert fc1.calibration.kappa_hat == fc2.calibration.kappa_hat
        assert np.array_equal(fc1.origin_state, fc2.origin_state)
        assert fc1.train_end <= fc1.origin

    p1 = persistence_forecast(df, origin=origin, horizon_weeks=8)
    p2 = persistence_forecast(df_corrupt, origin=origin, horizon_weeks=8)
    assert np.array_equal(p1, p2)

    sn1 = seasonal_naive_forecast(df, origin=origin, horizon_weeks=8)
    sn2 = seasonal_naive_forecast(df_corrupt, origin=origin, horizon_weeks=8)
    assert np.array_equal(sn1, sn2)


def test_leakage_climatology_excludes_origin_year() -> None:
    """In climatology mode, the origin year's own weather must never enter the climatology."""
    df = _make_synthetic_weekly_table(n_years=3)
    origin = df["week_start"].iloc[120]  # Year 2015
    origin_year = int(pd.to_datetime(origin).isocalendar().year)

    df_mod = df.copy()
    ws = pd.to_datetime(df_mod["week_start"])
    same_year_earlier = (ws.dt.isocalendar().year.astype(int) == origin_year) & (
        ws < pd.to_datetime(origin)
    )
    df_mod.loc[same_year_earlier, "avg_temp"] = 12.345
    df_mod.loc[same_year_earlier, "rainfall"] = 123.45

    fc1 = forecast(
        df, origin=origin, horizon_weeks=6, weather_mode="climatology", n_scan=8, tol=1e-3
    )
    fc2 = forecast(
        df_mod, origin=origin, horizon_weeks=6, weather_mode="climatology", n_scan=8, tol=1e-3
    )
    assert np.allclose(fc1.future_temp_c, fc2.future_temp_c)
    assert np.allclose(fc1.future_rain_mm, fc2.future_rain_mm)


def test_leakage_error_band_excludes_future_origins_and_unrealized_targets() -> None:
    """Error band at origin t must ignore residuals with r_origin >= t or r_target_week > t."""
    records = [
        {
            "origin": "2014-01-06",
            "horizon": 1,
            "target_week": "2014-01-13",
            "actual": 100.0,
            "predicted": 80.0,
        },
        {
            "origin": "2014-01-13",
            "horizon": 1,
            "target_week": "2014-01-20",
            "actual": 110.0,
            "predicted": 80.0,
        },
        {
            "origin": "2014-01-20",
            "horizon": 1,
            "target_week": "2014-01-27",
            "actual": 120.0,
            "predicted": 80.0,
        },
        # Same origin as query -> must be excluded
        {
            "origin": "2014-02-03",
            "horizon": 1,
            "target_week": "2014-02-10",
            "actual": 9999.0,
            "predicted": 0.0,
        },
        # Earlier origin, but target_week > query origin -> unrealized, must be excluded
        {
            "origin": "2014-01-27",
            "horizon": 1,
            "target_week": "2014-02-10",
            "actual": 9999.0,
            "predicted": 0.0,
        },
    ]
    bands = compute_backtest_error_bands(
        records, origin="2014-02-03", predicted_cases=[100.0], quantiles=(0.1, 0.9), min_samples=3
    )
    assert len(bands) == 1
    b = bands[0]
    assert b.label == "back-test error range"
    assert b.n_samples == 3
    assert b.upper_bound is not None and b.upper_bound < 200.0


def test_rainfall_lag_early_horizon_uses_known_historical_rain() -> None:
    """With rainfall lag=2w, early horizon weeks must respond to known pre-origin rainfall."""
    df = _make_synthetic_weekly_table(n_years=2)
    origin_idx = 70
    origin = df["week_start"].iloc[origin_idx]
    params = replace(load_model_parameters(), kappa_r=1.0, lag_weeks=2)

    df_wet = df.copy()
    df_wet.loc[origin_idx - 1, "rainfall"] = 400.0

    fc_dry = forecast(
        df, origin=origin, horizon_weeks=4, weather_mode="persistence", base_params=params, n_scan=8
    )
    fc_wet = forecast(
        df_wet,
        origin=origin,
        horizon_weeks=4,
        weather_mode="persistence",
        base_params=params,
        n_scan=8,
    )
    # Horizon week 1 (t in [0, 1]) lags back 2 weeks to t in [-2, -1], hitting origin_idx - 1
    assert not np.isclose(fc_dry.predicted_cases[0], fc_wet.predicted_cases[0])


def test_baselines_tiny_series() -> None:
    """Verify persistence and seasonal naive (with persistence fallback) on a tiny series."""
    dates = pd.date_range("2013-01-07", periods=60, freq="W-MON")
    cases = np.arange(1.0, 61.0)
    # 2013-01-07 is ISO week 2, so dates[7] is ISO week 9
    cases[7] = np.nan  # ISO week 9 of 2013 missing -> seasonal naive falls back to persistence
    df = pd.DataFrame({"week_start": [str(d.date()) for d in dates], "cases": cases})

    origin = str(dates[57].date())  # 58th week (cases = 58.0, 2014-02-10, ISO week 7)
    pers = persistence_forecast(df, origin=origin, horizon_weeks=3)
    assert np.allclose(pers, [58.0, 58.0, 58.0])

    sn = seasonal_naive_forecast(df, origin=origin, horizon_weeks=3)
    # Target 1 = dates[58] (2014-02-17, ISO week 8 -> 2013 ISO week 8 = cases[6] = 7.0)
    # Target 2 = dates[59] (2014-02-24, ISO week 9 -> 2013 ISO week 9 is NaN -> fallback 58.0)
    assert np.isclose(sn[0], 7.0)
    assert np.isclose(sn[1], 58.0)


def test_backtest_caching_reproduces_identical_results_and_handles_missing_near_origin(
    tmp_path: Path,
) -> None:
    """Second run loads identical cached payload; missing weeks near origin are handled cleanly."""
    df = _make_synthetic_weekly_table(n_years=2)
    df.loc[92:93, "cases"] = np.nan
    df.loc[92:93, "cases_is_interpolated"] = True

    cfg = BacktestConfig(horizon_weeks=4, min_train_obs=90, n_scan=6, tol=1e-2, step_h=0.5)
    res1 = run_backtest(df, config=cfg, cache_dir=tmp_path, n_workers=1)
    res2 = run_backtest(df, config=cfg, cache_dir=tmp_path, n_workers=1)

    assert res1 == res2
    assert res1["n_origins"] > 0
    for rec in res1["records"]:
        assert rec["train_end"] <= rec["origin"]


def test_risk_rules_boundaries() -> None:
    """Verify Low / Moderate / High / Critical classification boundaries."""
    rules = RiskRules(capacity_cases_per_week=500.0)

    low = evaluate_risk_level(
        current_cases=20.0,
        predicted_cases=[21.0, 20.0],
        current_temp_c=15.0,
        t_low_c=23.0,
        t_high_c=35.0,
        rules=rules,
    )
    assert low.level == "Low"

    mod = evaluate_risk_level(
        current_cases=50.0,
        predicted_cases=[60.0, 65.0],  # growth 1.3x >= 1.15 with temp in band
        current_temp_c=28.0,
        t_low_c=23.0,
        t_high_c=35.0,
        rules=rules,
    )
    assert mod.level == "Moderate"

    high = evaluate_risk_level(
        current_cases=260.0,
        predicted_cases=[260.0, 270.0],  # peak/cap = 0.54 >= 0.50 with temp in band
        current_temp_c=28.0,
        t_low_c=23.0,
        t_high_c=35.0,
        rules=rules,
    )
    assert high.level == "High"

    crit = evaluate_risk_level(
        current_cases=300.0,
        predicted_cases=[400.0, 520.0],  # peak >= 500 and growth >= 1.25
        current_temp_c=28.0,
        t_low_c=23.0,
        t_high_c=35.0,
        rules=rules,
    )
    assert crit.level == "Critical"


def test_verdict_generator_honest_labels() -> None:
    """Verdict says 'no demonstrated skill' when losing and 'accurate' only when earned."""
    losing_rows = [
        {
            "season": yr,
            "mode": "climatology",
            "horizon": h,
            "skill_vs_persistence": -0.2,
            "skill_vs_seasonal_naive": -0.1,
            "mean_relative_error_ge5": 0.65,
        }
        for yr in (2013, 2014, 2017)
        for h in (1, 2, 3, 4)
    ]
    v_lose = generate_verdict(losing_rows, max_horizon=4)
    assert v_lose.verdict_label == "no demonstrated skill"
    assert "accurate" not in v_lose.summary_text.lower()

    winning_rows = [
        {
            "season": yr,
            "mode": "climatology",
            "horizon": h,
            "skill_vs_persistence": 0.35,
            "skill_vs_seasonal_naive": 0.40,
            "mean_relative_error_ge5": 0.15,
        }
        for yr in (2013, 2014, 2017)
        for h in (1, 2, 3, 4)
    ]
    v_win = generate_verdict(winning_rows, max_horizon=4)
    assert v_win.verdict_label == "accurate"
