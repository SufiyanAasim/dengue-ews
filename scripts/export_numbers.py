"""Export key verified numerical results from processed artifacts into docs/results.json."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from dengue_ews.forecast.backtest import DEFAULT_BACKTEST_DIR, BacktestConfig, load_cached_backtest


def _latest_backtest() -> dict[str, Any]:
    payload = load_cached_backtest(BacktestConfig(), DEFAULT_BACKTEST_DIR)
    if payload is None:
        raise SystemExit("No default back-test cache; run scripts/run_backtest.py first")
    return payload


def main() -> None:
    study = json.loads(Path("data/processed/study_config.json").read_text(encoding="utf-8"))
    quality = json.loads(Path("data/processed/quality_report.json").read_text(encoding="utf-8"))
    cal = json.loads(Path("data/processed/calibration_summary.json").read_text(encoding="utf-8"))
    solver = json.loads(Path("data/processed/solver_study.json").read_text(encoding="utf-8"))
    analysis = json.loads(Path("data/processed/analysis_traces.json").read_text(encoding="utf-8"))
    bt = _latest_backtest()
    abl = json.loads((DEFAULT_BACKTEST_DIR / "ablation_summary.json").read_text(encoding="utf-8"))
    holdout = json.loads((DEFAULT_BACKTEST_DIR / "season_holdout.json").read_text(encoding="utf-8"))

    recs = pd.DataFrame(bt["records"])
    clim = recs.loc[(recs["mode"] == "climatology") & recs["actual"].notna()]

    def _pooled(col: str, max_h: int = 12) -> float:
        sub = clim.loc[clim["horizon"] <= max_h]
        return round(float(np.mean(np.abs(sub[col] - sub["actual"]))), 1)

    warn4 = bt["warning_skill"]["4"]
    metas = bt["origin_summaries"]
    upper = max(float(o["beta0"]) for o in metas)
    n_at_upper = sum(1 for o in metas if float(o["beta0"]) >= upper * (1 - 1e-6))

    sup_regime = next(
        r for r in solver["regimes"] if "super" in r["regime_name"]
    )
    sub_regime = next(
        r for r in solver["regimes"] if "sub" in r["regime_name"]
    )

    th = analysis["threshold"]
    pk = analysis["peak"]
    bd = analysis["burden"]
    verdict = bt["verdict"]
    per_h = verdict["per_horizon"]
    avg_sp = sum(h["mean_skill_vs_persistence"] for h in per_h) / len(per_h)
    avg_ssn = sum(h["mean_skill_vs_seasonal_naive"] for h in per_h) / len(per_h)

    results: dict[str, Any] = {
        "data": {
            "region": study["region"],
            "temporal_resolution": study["temporal_resolution"],
            "total_calendar_weeks": quality["total_calendar_weeks"],
            "observed_case_weeks": quality["observed_case_weeks"],
            "observed_weather_weeks": quality["observed_weather_weeks"],
            "noaa_temp_pearson_r": quality["weather_cross_check_noaa_ghcnd"]["temp_pearson_r"],
            "noaa_rain_pearson_r": quality["weather_cross_check_noaa_ghcnd"]["rainfall_pearson_r"],
        },
        "calibration": {
            "calibration_train_end": cal["train_end"],
            "beta0": round(float(cal["beta0"]), 6),
            "kappa_hat": float(f"{float(cal['kappa_hat']):.6e}"),
            "rmse_train": round(float(cal["rmse_train"]), 2),
            "iterations": int(cal["iterations"]),
            "n_evals": int(cal["n_evals"]),
            "identifiability_5pct_log_ratio": round(
                float(cal["identifiability_5pct_log_ratio"]), 4
            ),
            "legacy_s_end_2013": round(
                float(cal["whole_history_fit"]["2013-12-30"]["susceptible_fraction_end"]), 4
            ),
            "legacy_rho_2017": round(
                float(cal["whole_history_fit"][cal["train_end"]]["rho"]), 3
            ),
        },
        "solver_study": {
            "reference_step_h": solver["reference_step_h"],
            "super_euler_order": round(float(sup_regime["euler_order_slope"]), 4),
            "super_rk4_order": round(float(sup_regime["rk4_order_slope"]), 4),
            "sub_euler_order": round(float(sub_regime["euler_order_slope"]), 4),
            "sub_rk4_order": round(float(sub_regime["rk4_order_slope"]), 4),
        },
        "thresholds": {
            "t_opt_c": round(float(th["t_opt_c"]), 4),
            "max_r0_squared": round(float(th["max_r0_squared"]), 4),
            "t_low_c": round(float(th["t_low_c"]), 4),
            "t_high_c": round(float(th["t_high_c"]), 4),
            "lower_newton_iters": int(th["lower_comparison"]["newton_result"]["iterations"]),
            "lower_bisection_iters": int(
                th["lower_comparison"]["bisection_result"]["iterations"]
            ),
            "upper_newton_iters": int(th["upper_comparison"]["newton_result"]["iterations"]),
            "upper_bisection_iters": int(
                th["upper_comparison"]["bisection_result"]["iterations"]
            ),
        },
        "peak": {
            "showcase_origin": analysis["origin"],
            "showcase_beta0": round(float(analysis["beta0"]), 6),
            "primary_peak_week": round(float(pk["primary_peak_week"]), 4),
            "primary_peak_cases": round(float(pk["primary_peak_cases"]), 2),
            "prevalence_peak_week": round(float(pk["prevalence_peak_week"]), 4),
        },
        "burden": {
            "capacity_per_week": float(bd["capacity_per_week"]),
            "total_cases_trapezoid": round(float(bd["total_cases_trapezoid"]), 2),
            "total_cases_simpson": round(float(bd["total_cases_simpson"]), 2),
            "total_cases_ode_cumulative": round(float(bd["total_cases_ode_cumulative"]), 2),
            "discrete_weeks_above_capacity": int(bd["discrete_weeks_above_capacity"]),
            "refined_weeks_above_capacity": round(float(bd["refined_weeks_above_capacity"]), 3),
        },
        "backtest": {
            "n_origins": int(bt["n_origins"]),
            "seasons": bt["seasons"],
            "verdict_label": verdict["verdict_label"],
            "mean_skill_vs_persistence": round(avg_sp, 3),
            "mean_skill_vs_seasonal_naive": round(avg_ssn, 3),
            "pooled_mae_model": _pooled("predicted"),
            "pooled_mae_persistence": _pooled("persistence"),
            "pooled_mae_seasonal_naive": _pooled("seasonal_naive"),
            "pooled_mae_model_h1_4": _pooled("predicted", 4),
            "pooled_mae_persistence_h1_4": _pooled("persistence", 4),
            "n_origins_beta0_at_upper_bound": n_at_upper,
            "warning_precision_4w": round(float(warn4["precision"]), 3),
            "warning_recall_4w": round(float(warn4["recall"]), 3),
            "loso_mean_skill_vs_persistence": round(
                float(holdout["mean_holdout_skill_vs_persistence"]), 3
            ),
            "loso_mean_skill_vs_seasonal_naive": round(
                float(holdout["mean_holdout_skill_vs_seasonal_naive"]), 3
            ),
            "ablation_baseline_mae": round(float(abl["baseline_off"]["mean_climatology_mae"]), 2),
            "ablation_rainfall_mae": round(float(abl["rainfall_on"]["mean_climatology_mae"]), 2),
            "ablation_humidity_mae": round(float(abl["humidity_on"]["mean_climatology_mae"]), 2),
        },
    }

    Path("docs/results.json").write_text(
        json.dumps(results, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    print("Exported docs/results.json")


if __name__ == "__main__":
    main()
