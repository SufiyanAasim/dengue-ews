"""Changes to the provincial forecast that were tested, with the rules fixed before the test.

Two weaknesses were examined: forecasts that are too low in outbreaks, and warnings that come
late. The settings were chosen only on weeks before the test season:

* Forecast: a blend with the same week last year, or a correction by the median past error,
  replaces the model only if its mean log skill is at least one point higher, it is better in at
  least two of the three provinces, and its mean MAE skill is not lower.
* Alert: the most sensitive chance threshold for which, in weeks that are not yet High, at least
  half of the signals are right and the sensitivity is 20 points above that of the warning.

Weeks from ``LOCKED_FROM`` on were not available when this was decided. They are scored
separately and are the only fully blind test.
"""

from __future__ import annotations

from datetime import date
from typing import Any

import numpy as np

from dengue_ews.forecast import regional as rf
from dengue_ews.forecast.regional import FloatArray

LOCKED_FROM = date(2026, 11, 23)
MIN_GAIN = 0.01
MIN_PRECISION = 0.5
MIN_SENSITIVITY_GAIN = 0.2
CHANCES = (0.3, 0.4, 0.5)
LABELS = {
    "seasonal_growth": "Current model",
    "blend_equal": "Half model, half last year",
    "blend_ramp": "Share of last year growing to one half at 12 weeks",
    "blend_learned": "Share of last year learned from past errors",
    "corrected": "Current model, corrected by its median past error",
    "blend_equal_corrected": "Half and half, corrected",
    "blend_learned_corrected": "Learned share, corrected",
}


def corrected(cases: FloatArray, paths: FloatArray) -> FloatArray:
    """Add the median of the errors known at each origin to the forecast made there."""
    errors = rf.log_errors(cases, paths)
    out = paths.copy()
    for t in range(len(paths)):
        for h in range(1, paths.shape[1] + 1):
            known = errors[: max(0, t + 1 - h), h - 1]
            known = known[np.isfinite(known)]
            if len(known) >= rf.MIN_ERRORS:
                out[t, h - 1] = max(0.0, paths[t, h - 1] + float(np.median(known)))
    return out


def learned_blend(cases: FloatArray, a: FloatArray, b: FloatArray) -> FloatArray:
    """Blend with the share of ``b`` that had the smallest log error in the past (0 to 1)."""
    ea, eb = rf.log_errors(cases, a), rf.log_errors(cases, b)
    shares = np.linspace(0.0, 1.0, 11)
    out = np.full(a.shape, np.nan)
    for t in range(len(a)):
        for h in range(1, a.shape[1] + 1):
            ka, kb = ea[: max(0, t + 1 - h), h - 1], eb[: max(0, t + 1 - h), h - 1]
            ok = np.isfinite(ka) & np.isfinite(kb)
            w = 0.5
            if int(ok.sum()) >= rf.MIN_ERRORS:
                size = [float(np.mean(np.abs((1 - s) * ka[ok] + s * kb[ok]))) for s in shares]
                w = float(shares[int(np.argmin(size))])
            out[t, h - 1] = (1 - w) * a[t, h - 1] + w * b[t, h - 1]
    return out


def candidate_paths(cases: FloatArray, paths: FloatArray, naive: FloatArray) -> dict[str, Any]:
    """Every candidate's forecasts on the log scale."""
    ramp = np.arange(1, rf.MAX_HORIZON + 1) / (2 * rf.MAX_HORIZON)
    equal = 0.5 * paths + 0.5 * naive
    learned = learned_blend(cases, paths, naive)
    return {
        "seasonal_growth": paths,
        "blend_equal": equal,
        "blend_ramp": (1 - ramp) * paths + ramp * naive,
        "blend_learned": learned,
        "corrected": corrected(cases, paths),
        "blend_equal_corrected": corrected(cases, equal),
        "blend_learned_corrected": corrected(cases, learned),
    }


def signal_rows(
    cases: FloatArray, history: list[dict[str, Any]], split: int, first: int
) -> list[dict[str, Any]]:
    """Checked weeks that were not yet High, marked by whether they may be used for choosing."""
    rows = []
    for k, h in enumerate(history):
        t = first + k
        if h["high_reached"] is None or h["current_level"] in ("High", "Critical"):
            continue
        if t + rf.WARNING_WINDOW < split:
            period = "choice"
        elif t >= split:
            period = "newest"
        else:
            continue
        rows.append(
            {
                "period": period,
                "warning": h["warning"] == "warning",
                "chance": h["high_chance"] or 0.0,
                "event": h["high_reached"],
            }
        )
    return rows


def _count(rows: list[dict[str, Any]], chance: float | None) -> dict[str, Any]:
    on = [r["warning"] or (chance is not None and r["chance"] >= chance) for r in rows]
    event = [r["event"] for r in rows]
    hits = sum(a and e for a, e in zip(on, event, strict=True))
    given, happened = sum(on), sum(event)
    return {
        "hits": hits,
        "false_alarms": given - hits,
        "misses": happened - hits,
        "precision": hits / given if given else None,
        "sensitivity": hits / happened if happened else None,
    }


def alert_table(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Warning alone and with an alert at each chance threshold, per period."""
    out: dict[str, Any] = {}
    for period in ("choice", "newest"):
        part = [r for r in rows if r["period"] == period]
        out[period] = {"warning": _count(part, None)} | {str(c): _count(part, c) for c in CHANCES}
    return out


def choose_alert(table: dict[str, Any]) -> float | None:
    """Most sensitive threshold that passes the rule; the higher one if they are equal."""
    base = table["choice"]["warning"]["sensitivity"] or 0.0
    passed = [
        (row["sensitivity"], c)
        for c in CHANCES
        if (row := table["choice"][str(c)])["precision"] is not None
        and row["precision"] >= MIN_PRECISION
        and row["sensitivity"] is not None
        and row["sensitivity"] >= base + MIN_SENSITIVITY_GAIN
    ]
    return max(passed)[1] if passed else None


def choose_model(scores: dict[str, Any]) -> str:
    """Name of the forecast that passes the rule, or the current one."""
    now = scores["seasonal_growth"]["validation"]
    best, best_skill = "seasonal_growth", now["log_skill"] + MIN_GAIN
    for name, s in scores.items():
        v = s["validation"]
        wins = sum(v["by_region"][r] > now["by_region"][r] for r in now["by_region"])
        if v["log_skill"] >= best_skill and wins >= 2 and v["mae_skill"] >= now["mae_skill"]:
            best, best_skill = name, v["log_skill"]
    return best


def blind_scores(cases: FloatArray, models: dict[str, FloatArray], locked: int) -> dict[str, Any]:
    """Errors of all models for target weeks from index ``locked`` on."""
    out = {}
    for name, paths in models.items():
        pairs = [
            (cases[t + h], np.expm1(paths[t, h - 1]))
            for t in range(max(0, locked - rf.MAX_HORIZON), len(cases))
            for h in range(1, rf.MAX_HORIZON + 1)
            if locked <= t + h < len(cases)
            and np.isfinite(cases[t + h])
            and np.isfinite(paths[t, h - 1])
        ]
        out[name] = rf.summarise(
            np.array([p[0] for p in pairs]), np.array([p[1] for p in pairs])
        )
    return out
