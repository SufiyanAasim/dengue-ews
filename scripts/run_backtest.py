"""Run chronological back-test, D6 ablations, and write docs/guides/backtest-report.md."""

from __future__ import annotations

import json
import logging

import pandas as pd

from dengue_ews.data.manifest import REPO_ROOT
from dengue_ews.forecast.backtest import (
    DEFAULT_BACKTEST_DIR,
    BacktestConfig,
    run_ablations,
    run_backtest,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")


def _format_report(bt: dict, ablations: dict, study_cfg: dict) -> str:
    lines: list[str] = [
        "# Chronological Back-Test & Early-Warning Evaluation",
        "",
        "## 1. Study Scope & Mandatory Limitation Disclosure (D1 & Scientific Note)",
        "",
        f"> {study_cfg['limitation_statement']}",
        "",
        "> **Scientific Note (Susceptible Depletion):** Because reported cases represent a very "
        "small fraction of the national population ($N_h = 241,499,431$), susceptible depletion "
        "($S_h / N_h$) is negligible within a single season. Forecasts therefore run the model in "
        "its linear regime ($s \\approx 1$): $\\beta_0$ is re-fitted at every origin on the "
        "last 8 weeks (weights $0.4^{\\text{age}}$, ridge prior towards "
        "$R_0^2(28^\\circ\\text{C}) = 0.4$) and the epidemic trend is driven by temperature.",
        "",
        "## 2. Back-Test Design & Causality Rules",
        "",
        "- **Season Rule:** ISO years with $\\ge 10$ valid non-interpolated case weeks and a "
        "peak $\\ge 100$ cases (`[2013, 2014, 2017]`).",
        "- **Origin Eligibility:** `origin` with $\\ge 12$ prior non-interpolated case "
        "observations, a finite non-interpolated observation at `origin`, and at least 1 valid "
        "target week in `origin+1 .. origin+12`.",
        f"- **Calibration:** `{bt['config']['calibration_mode']}` mode, "
        f"window `{bt['config']['window_weeks']}` weeks, decay `{bt['config']['window_decay']}`, "
        f"prior weight `{bt['config']['prior_weight']}`, prior $R_0^2(28^\\circ$C$)$ = "
        f"`{bt['config']['prior_r0_squared']}`, search range $\\pm$"
        f"`{bt['config']['half_range_log']}` in $\\log\\beta_0$.",
        f"- **Climatology:** mean weekly weather of the `{bt['config']['climatology_years']}` full "
        "years before the origin year from the NASA POWER 1981+ record (strictly causal).",
        f"- **Origins Evaluated:** `{bt['n_origins']}` origins across seasons `{bt['seasons']}`.",
        f"- **Runtime:** `{bt['runtime_seconds']} s` using `{bt['n_workers']}` worker(s) "
        f"(code version `{bt['code_version']}`, config hash `{bt['config_hash'][:12]}`).",
        "",
        "## 3. Generated Plain-Language Verdict",
        "",
        f"**Verdict:** `{bt['verdict']['verdict_label']}`",
        "",
        f"{bt['verdict']['summary_text']}",
        "",
        "### Per-Horizon Skill Summary (Headline `climatology` Mode)",
        "",
        "| Horizon (w) | Seasons Beating Both | Mean Skill vs Persistence "
        "| Mean Skill vs Seasonal Naive | Majority Beat Both? |",
        "| ---: | ---: | ---: | ---: | :---: |",
    ]

    for hv in bt["verdict"]["per_horizon"]:
        lines.append(
            f"| {hv['horizon']} | {hv['seasons_beating_both']}/{hv['n_seasons']} | "
            f"{hv['mean_skill_vs_persistence']:+.3f} | "
            f"{hv['mean_skill_vs_seasonal_naive']:+.3f} | "
            f"{'Yes' if hv['beats_both_in_majority'] else 'No'} |"
        )

    lines.extend(
        [
            "",
            "## 4. Per-Season Performance "
            "(Headline `climatology` vs Baselines & Hindcast `observed`)",
            "",
            "| Season | Mode | Horizon | N | MAE | RMSE | MAE Persist "
            "| MAE SeasNaive | Skill vs Persist | Skill vs SeasNaive | Mean Rel Err (>=5) |",
            "| ---: | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        ]
    )

    for r in bt["per_season_horizon"]:
        if r["horizon"] not in (1, 4, 8, 12):
            continue
        rel_str = (
            f"{r['mean_relative_error_ge5']:.1%}"
            if r["mean_relative_error_ge5"] is not None
            else "N/A"
        )
        mode_lbl = "observed (hindcast)" if r["mode"] == "observed" else r["mode"]
        lines.append(
            f"| {r['season']} | {mode_lbl} | {r['horizon']} | {r['n_eval']} | "
            f"{r['mae']:.1f} | {r['rmse']:.1f} | {r['mae_persistence']:.1f} | "
            f"{r['mae_seasonal_naive']:.1f} | {r['skill_vs_persistence']:+.3f} | "
            f"{r['skill_vs_seasonal_naive']:+.3f} | {rel_str} |"
        )

    lines.extend(
        [
            "",
            "## 5. Early-Warning Risk Timeline (Heuristic Rules, D12)",
            "",
            "> **Note:** Risk levels (`Low`, `Moderate`, `High`, `Critical`) are heuristic "
            "rules configured in `src/dengue_ews/forecast/risk_rules.yaml` against "
            "`capacity = 500` reported cases/week.",
            "",
            "| Season | Actual Peak Week (Cases) | First Moderate (Lead) "
            "| First High (Lead) | First Critical (Lead) | False Alarms (High/Crit) "
            "| Unverifiable (no data) |",
            "| ---: | :--- | :--- | :--- | :--- | ---: | ---: |",
        ]
    )

    for yr_str, tl in sorted(bt["risk_timeline"].items()):
        ff = tl["first_fired"]
        lp = tl["lead_to_peak_weeks"]

        def _fmt(
            lvl: str,
            ff_map: dict[str, str | None] = ff,
            lp_map: dict[str, float | None] = lp,
        ) -> str:
            if ff_map[lvl] is None:
                return "Never"
            lead = lp_map[lvl]
            return f"{ff_map[lvl]} ({lead:+.1f}w)" if lead is not None else str(ff_map[lvl])

        lines.append(
            f"| {yr_str} | {tl['actual_peak_week']} ({tl['actual_peak_cases']:.0f}) | "
            f"{_fmt('Moderate')} | {_fmt('High')} | {_fmt('Critical')} | "
            f"{tl['false_alarms_high_or_critical']} | "
            f"{tl.get('unverifiable_alarms_high_or_critical', 0)} |"
        )

    lines.extend(
        [
            "",
            "### Warning Skill (High/Critical vs. an observed week >= capacity)",
            "",
            "| Look-ahead | Hits | False alarms | Misses | Correct negatives "
            "| Precision | Recall |",
            "| ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for k, ws in sorted(bt.get("warning_skill", {}).items(), key=lambda kv: int(kv[0])):
        prec = "N/A" if ws["precision"] is None else f"{ws['precision']:.2f}"
        rec = "N/A" if ws["recall"] is None else f"{ws['recall']:.2f}"
        lines.append(
            f"| {k} w | {ws['hits']} | {ws['false_alarms']} | {ws['misses']} | "
            f"{ws['correct_negatives']} | {prec} | {rec} |"
        )

    lines.extend(
        [
            "",
            "## 6. Weather Forcing Ablation Study (D6)",
            "",
            "| Variant | Mean Climatology MAE | Mean Climatology RMSE | Keep in Default? |",
            "| :--- | ---: | ---: | :---: |",
        ]
    )
    decs = ablations["decisions"]
    for key, label, keep in [
        ("baseline_off", "Baseline (Rainfall OFF, Humidity OFF)", True),
        ("rainfall_on", "Rainfall ON (kappa_r=0.5, lag=2w)", decs["keep_rainfall"]),
        ("humidity_on", "Humidity ON (kappa_h=0.5)", decs["keep_humidity"]),
    ]:
        v = ablations[key]
        lines.append(
            f"| {label} | {v['mean_climatology_mae']:.2f} | "
            f"{v['mean_climatology_rmse']:.2f} | {'Yes' if keep else 'No'} |"
        )

    lines.extend(
        [
            "",
            "## 7. Known Limitations",
            "",
            "- **Spatial Proxy (D1):** National weekly case totals are paired with Karachi "
            "meteorology; regional differences across Punjab/KP/Sindh reduce mechanistic "
            "forecast skill.",
            "- **Sudden Onsets:** The forecast extrapolates the recent trend; it cannot anticipate "
            "an abrupt onset (e.g. August 2013 and August 2017) before it shows in the data.",
            "- **Tuned Settings:** Window, decay, prior and search range were chosen on these same "
            "three seasons; see `docs/results.json` (`loso_*`) for the leave-one-season-out check.",
            "- **Data Gaps:** The 9-week summer gap in 2014 and missing 2015-2016 case records "
            "limit continuous multi-season state tracking.",
        ]
    )
    return "\n".join(lines) + "\n"


def main() -> None:
    """Execute back-test, ablations, and report generation."""
    table = pd.read_csv(REPO_ROOT / "data" / "processed" / "weekly_pakistan_national.csv")
    history = pd.read_csv(REPO_ROOT / "data" / "processed" / "weekly_weather_karachi.csv")
    study_cfg = json.loads(
        (REPO_ROOT / "data" / "processed" / "study_config.json").read_text(encoding="utf-8")
    )

    bt = run_backtest(
        table, config=BacktestConfig(), cache_dir=DEFAULT_BACKTEST_DIR, weather_history=history
    )
    ablations = run_ablations(table, cache_dir=DEFAULT_BACKTEST_DIR, weather_history=history)

    abl_path = DEFAULT_BACKTEST_DIR / "ablation_summary.json"
    abl_path.write_text(json.dumps(ablations, indent=2) + "\n", encoding="utf-8", newline="\n")

    report = _format_report(bt, ablations, study_cfg)
    (REPO_ROOT / "docs" / "guides" / "backtest-report.md").write_text(
        report, encoding="utf-8", newline="\n"
    )
    print(f"Verdict: {bt['verdict']['verdict_label']}")
    print(bt["verdict"]["summary_text"])
    print(f"Ablation decisions: {ablations['decisions']}")


if __name__ == "__main__":
    main()
