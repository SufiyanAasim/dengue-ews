"""Rolling-origin back-test of the regional forecasts and warnings.

Every forecast uses only weeks up to its origin. The candidates are compared on origins before
``TEST_START`` (validation); origins from ``TEST_START`` on are the test season, reported once
the choice is made. Run with ``python -m dengue_ews.cli evaluate-regional``.
"""

from __future__ import annotations

import json
from concurrent.futures import ProcessPoolExecutor
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from dengue_ews.data.regional import OUT_DIR, SERIES_START
from dengue_ews.data.regions import REGIONS
from dengue_ews.forecast import regional as rf
from dengue_ews.forecast import regional_candidates as rc
from dengue_ews.forecast.regional import FloatArray

EVALUATION_PATH = OUT_DIR / "evaluation.json"
TEST_START = date(2025, 11, 24)
CLIMATOLOGY_END = "2023-01-01"
HORIZON_GROUPS = {"1-4": (1, 4), "5-8": (5, 8), "9-12": (9, 12)}
MODEL_LABELS = {
    "seasonal_growth": "Seasonal growth regression",
    "with_weather": "Same regression with past weather",
    "seasonal_naive": "Same week last year",
    "persistence": "No change (last value)",
}


# Each signal together with the stronger ones
SIGNALS = {
    "warning": ("warning",),
    "alert_or_warning": ("alert", "warning"),
    "any_signal": ("watch", "alert", "warning"),
}


def load_series(region: str, directory: Path = OUT_DIR) -> tuple[date, FloatArray]:
    """Weekly counts of a region on a complete calendar from the first unbroken week."""
    df = pd.read_csv(directory / "cases.csv")
    s = df[(df["region"] == region) & (df["week_start"] >= SERIES_START)].set_index("week_start")
    calendar = pd.date_range(SERIES_START, df["week_start"].max(), freq="7D").strftime("%Y-%m-%d")
    return date.fromisoformat(SERIES_START), np.asarray(
        s["cases"].reindex(calendar), dtype=np.float64
    )


def weather_anomalies(region: str, start: date, n: int, directory: Path = OUT_DIR) -> FloatArray:
    """Anomalies of temperature, log rainfall and humidity from the 2010-2022 weekly normals."""
    df = pd.read_csv(directory / "weather.csv")
    df = df[df["region"] == region].copy()
    df["rainfall"] = np.log1p(df["rainfall"])
    df["woy"] = pd.to_datetime(df["week_start"]).dt.isocalendar()["week"].clip(upper=52).to_numpy()
    cols = ["temp_mean", "rainfall", "humidity"]
    normal = df[df["week_start"] < CLIMATOLOGY_END].groupby("woy")[cols].mean()
    values = df[cols].to_numpy() - normal.loc[df["woy"]].to_numpy()
    calendar = [(start + timedelta(weeks=k)).isoformat() for k in range(n)]
    frame = pd.DataFrame(values, index=df["week_start"]).reindex(calendar)
    return np.asarray(frame.fillna(0.0), dtype=np.float64)


def rolling_paths(cases: FloatArray, start: date, weather: FloatArray | None = None) -> FloatArray:
    """Predicted log cases per origin (row) and horizon (column); NaN before the first origin."""
    out = np.full((len(cases), rf.MAX_HORIZON), np.nan)
    for t in range(rf.MIN_TRAIN_WEEKS, len(cases)):
        try:
            out[t] = rf.forecast_path(cases, start, t, weather)
        except ValueError:  # an unreported week in the look-back
            continue
    return out


def _benchmarks(cases: FloatArray) -> dict[str, FloatArray]:
    y = np.log1p(cases)
    n = len(y)
    persistence = np.full((n, rf.MAX_HORIZON), np.nan)
    naive = persistence.copy()
    for t in range(rf.MIN_TRAIN_WEEKS, n):
        persistence[t] = y[t]
        naive[t] = [y[t + h - 52] for h in range(1, rf.MAX_HORIZON + 1)]
    return {"persistence": persistence, "seasonal_naive": naive}


def _pairs(
    cases: FloatArray, paths: FloatArray, rows: range, horizons: tuple[int, int], limit: int
) -> tuple[FloatArray, FloatArray, list[tuple[int, int]]]:
    actual, predicted, where = [], [], []
    for t in rows:
        for h in range(horizons[0], horizons[1] + 1):
            if t + h < limit and np.isfinite(cases[t + h]) and np.isfinite(paths[t, h - 1]):
                actual.append(cases[t + h])
                predicted.append(np.expm1(paths[t, h - 1]))
                where.append((t, h))
    return np.array(actual), np.array(predicted), where


def _skill(row: dict[str, Any], base: dict[str, Any], key: str) -> float:
    return 1.0 - float(row[key]) / float(base[key])


def compare_models(
    cases: FloatArray, models: dict[str, FloatArray], rows: range, limit: int
) -> dict[str, Any]:
    """Error measures of each candidate per horizon group, with skill against persistence."""
    out: dict[str, Any] = {}
    for group, horizons in HORIZON_GROUPS.items():
        scores = {}
        for name, paths in models.items():
            actual, predicted, _ = _pairs(cases, paths, rows, horizons, limit)
            scores[name] = rf.summarise(actual, predicted)
        base = scores["persistence"]
        for row in scores.values():
            row["mae_skill"] = _skill(row, base, "mae")
            row["log_skill"] = _skill(row, base, "log_mae")
        out[group] = scores
    return out


def interval_coverage(
    cases: FloatArray, paths: FloatArray, errors: FloatArray, rows: range
) -> dict[str, Any]:
    """Share of observed weeks inside the range that would have been given at each origin."""
    out: dict[str, Any] = {}
    for group, horizons in HORIZON_GROUPS.items():
        inside = []
        for t in rows:
            for h in range(horizons[0], horizons[1] + 1):
                rng = rf.error_range(errors, t, h)
                if rng is None or t + h >= len(cases) or not np.isfinite(errors[t, h - 1]):
                    continue
                inside.append(rng[0] <= errors[t, h - 1] <= rng[1])
        out[group] = {"n": len(inside), "coverage": float(np.mean(inside)) if inside else None}
    return out


def _confusion(alert: list[bool], event: list[bool]) -> dict[str, Any]:
    pairs = list(zip(alert, event, strict=True))
    tp, fp = pairs.count((True, True)), pairs.count((True, False))
    fn, tn = pairs.count((False, True)), pairs.count((False, False))
    return {
        "hits": tp,
        "false_alarms": fp,
        "misses": fn,
        "correct_quiet": tn,
        "sensitivity": tp / (tp + fn) if tp + fn else None,
        "precision": tp / (tp + fp) if tp + fp else None,
        "false_alarm_rate": fp / (fp + tn) if fp + tn else None,
    }


def evaluate_warnings(
    cases: FloatArray, start: date, errors: FloatArray
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Check each past warning against what was reported in the four weeks after it."""
    n = len(cases)
    history: list[dict[str, Any]] = []
    given: dict[str, list[bool]] = {k: [] for k in SIGNALS}
    simple_alert, event, onset_case = [], [], []
    for t in range(rf.MIN_TRAIN_WEEKS + rf.MIN_ERRORS, n):
        try:
            o = rf.make_outlook(cases, start, t, errors)
        except ValueError:
            continue
        seen = cases[t + 1 : t + 1 + rf.WARNING_WINDOW]
        complete = len(seen) == rf.WARNING_WINDOW and bool(np.all(np.isfinite(seen)))
        happened = bool(np.any(seen >= o.limits["High"])) if complete else None
        history.append(
            {
                "week_start": o.origin.isoformat(),
                "warning": o.warning,
                "high_chance": None if o.high_chance is None else round(o.high_chance, 3),
                "current_level": o.current_level,
                "expected_level": o.expected_level,
                "high_limit": round(o.limits["High"], 1),
                "peak_next_4": float(np.max(seen)) if complete else None,
                "high_reached": happened,
            }
        )
        if happened is None:
            continue
        for key, states in SIGNALS.items():
            given[key].append(o.warning in states)
        simple_alert.append(o.current >= o.limits["High"])
        event.append(happened)
        onset_case.append(o.current < o.limits["High"])
    onset = [i for i, quiet in enumerate(onset_case) if quiet]

    leads = []
    by_week = {h["week_start"]: h for h in history}
    limits = [np.nan] + [rf.level_limits(cases, k - 1)["High"] for k in range(1, n)]
    high = [bool(cases[k] >= limits[k]) if k else False for k in range(n)]
    for s in range(rf.MIN_TRAIN_WEEKS + rf.MIN_ERRORS + rf.WARNING_WINDOW, n):
        if not high[s] or any(high[s - rf.WARNING_WINDOW : s]):
            continue
        lead = dict.fromkeys(SIGNALS, 0)
        for back in range(1, rf.WARNING_WINDOW + 1):
            row = by_week.get((start + timedelta(weeks=s - back)).isoformat())
            for key, states in SIGNALS.items():
                if row is not None and row["warning"] in states:
                    lead[key] = back
        leads.append({"week_start": (start + timedelta(weeks=s)).isoformat(), "lead_weeks": lead})
    return (
        {
            "event": "At least one of the next four weeks at or above the High limit",
            "weeks_checked": len(event),
            **{key: _confusion(on, event) for key, on in given.items()},
            "current_level_only": _confusion(simple_alert, event),
            "from_quiet_weeks": {
                key: _confusion([on[i] for i in onset], [event[i] for i in onset])
                for key, on in given.items()
            },
            "outbreak_starts": leads,
        },
        history,
    )


def evaluate_region(region: str, directory: Path = OUT_DIR) -> dict[str, Any]:
    """Full evaluation of one region."""
    start, cases = load_series(region, directory)
    n = len(cases)
    split = (TEST_START - start).days // 7
    paths = rolling_paths(cases, start)
    benchmarks = _benchmarks(cases)
    models = {
        "seasonal_growth": paths,
        "with_weather": rolling_paths(
            cases, start, weather_anomalies(region, start, n, directory)
        ),
        **benchmarks,
    }
    errors = rf.log_errors(cases, paths)
    warnings, history = evaluate_warnings(cases, start, errors)

    changed = rc.candidate_paths(cases, paths, benchmarks["seasonal_naive"])
    tried = {**changed, "persistence": benchmarks["persistence"]}
    first = (date.fromisoformat(history[0]["week_start"]) - start).days // 7

    # Weeks at or above the High limit known at the origin, all horizons together
    everything = range(rf.MIN_TRAIN_WEEKS, n)
    actual, _, where = _pairs(cases, paths, everything, (1, rf.MAX_HORIZON), n)
    busy = np.array(
        [a >= rf.level_limits(cases, t)["High"] for a, (t, _) in zip(actual, where, strict=True)]
    )
    outbreak = {}
    for name, p in models.items():
        a, f, _ = _pairs(cases, p, everything, (1, rf.MAX_HORIZON), n)
        outbreak[name] = rf.summarise(a[busy], f[busy])
    return {
        "validation": compare_models(cases, models, range(rf.MIN_TRAIN_WEEKS, split), split),
        "test": compare_models(cases, models, range(split, n), n),
        "all": compare_models(cases, models, everything, n),
        "outbreak_weeks": outbreak,
        "always_zero_mae": {
            g: float(np.mean(_pairs(cases, paths, everything, h, n)[0]))
            for g, h in HORIZON_GROUPS.items()
        },
        "coverage": interval_coverage(cases, paths, errors, everything),
        "warnings": warnings,
        "warning_history": history,
        "candidates": {
            "validation": compare_models(cases, tried, range(rf.MIN_TRAIN_WEEKS, split), split),
            "test": compare_models(cases, tried, range(split, n), n),
            "signals": rc.signal_rows(cases, history, split, first),
            "blind": rc.blind_scores(cases, tried, (rc.LOCKED_FROM - start).days // 7),
        },
        "paths": [
            None if np.isnan(row[0]) else [round(float(v), 4) for v in row] for row in paths
        ],
    }


def _candidate_summary(found: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Pool what the regions found about the tested changes and apply the selection rules."""
    parts = {code: r.pop("candidates") for code, r in found.items()}
    parts = {code: p for code, p in parts.items() if REGIONS[code].basis == "model"}
    scores: dict[str, Any] = {}
    for name in rc.LABELS:
        scores[name] = {}
        for period in ("validation", "test"):
            by = {
                key: {
                    code: float(np.mean([p[period][g][name][key] for g in HORIZON_GROUPS]))
                    for code, p in parts.items()
                }
                for key in ("log_skill", "mae_skill")
            }
            scores[name][period] = {
                "log_skill": float(np.mean(list(by["log_skill"].values()))),
                "mae_skill": float(np.mean(list(by["mae_skill"].values()))),
                "by_region": by["log_skill"],
            }
    alerts = rc.alert_table([row for p in parts.values() for row in p["signals"]])
    return {
        "labels": rc.LABELS,
        "scores": scores,
        "chosen_model": rc.choose_model(scores),
        "alert": alerts,
        "chosen_alert": rc.choose_alert(alerts),
        "locked_from": rc.LOCKED_FROM.isoformat(),
        "blind": {code: p["blind"] for code, p in parts.items()},
    }


def evaluate(directory: Path = OUT_DIR) -> dict[str, Any]:
    """Evaluate every forecast region and write evaluation.json."""
    start, cases = load_series("sindh", directory)
    codes = [code for code, spec in REGIONS.items() if spec.forecast]
    with ProcessPoolExecutor(max_workers=len(codes)) as pool:
        found = list(pool.map(evaluate_region, codes, [directory] * len(codes)))
    regions = dict(zip(codes, found, strict=True))
    tested = _candidate_summary(regions)
    mean_skill = {
        name: float(
            np.mean(
                [r["validation"][g][name]["log_skill"] for code, r in regions.items()
                 for g in HORIZON_GROUPS if REGIONS[code].basis == "model"]
            )
        )
        for name in MODEL_LABELS
    }
    payload = {
        "series_start": start.isoformat(),
        "last_week": (start + timedelta(weeks=len(cases) - 1)).isoformat(),
        "first_origin": (start + timedelta(weeks=rf.MIN_TRAIN_WEEKS)).isoformat(),
        "test_start": TEST_START.isoformat(),
        "interval": rf.INTERVAL,
        "models": MODEL_LABELS,
        "selected": "seasonal_growth",
        "validation_mean_log_skill": mean_skill,
        "candidates": tested,
        "carry_over": {
            str(lag): {
                code: rf.carry_over_factor(load_series(code, directory)[1], lag)
                for code in codes
                if REGIONS[code].basis == "model"
            }
            for lag in (52, 104, 156)
        },
        "regions": regions,
    }
    (directory / "evaluation.json").write_text(
        json.dumps(payload, separators=(",", ":"), allow_nan=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    return payload
