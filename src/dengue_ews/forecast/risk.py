"""Configurable heuristic early-warning risk rules and retrospective evaluation (D12)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

import numpy as np
import pandas as pd
import yaml  # type: ignore[import-untyped]
from numpy.typing import ArrayLike

RiskLevel = Literal["Low", "Moderate", "High", "Critical"]
DEFAULT_RISK_RULES_PATH = Path(__file__).resolve().with_name("risk_rules.yaml")


@dataclass(frozen=True)
class RiskRules:
    """Explicit configurable thresholds for heuristic dengue early warning (D12)."""

    capacity_cases_per_week: float = 500.0
    baseline_floor_cases: float = 10.0
    critical_min_peak_capacity_ratio: float = 1.0
    critical_min_growth_ratio: float = 1.25
    high_min_peak_capacity_ratio: float = 0.50
    high_require_temp_for_capacity: bool = True
    high_alt_min_growth_ratio: float = 1.50
    high_alt_min_peak_cases: float = 100.0
    moderate_min_growth_ratio: float = 1.15
    moderate_require_temp_for_growth: bool = True
    moderate_alt_min_peak_capacity_ratio: float = 0.20


def load_risk_rules(path: Path = DEFAULT_RISK_RULES_PATH) -> RiskRules:
    """Load RiskRules from YAML."""
    raw: dict[str, Any] = yaml.safe_load(path.read_text(encoding="utf-8"))
    return RiskRules(
        capacity_cases_per_week=float(raw["capacity_cases_per_week"]),
        baseline_floor_cases=float(raw["baseline_floor_cases"]),
        critical_min_peak_capacity_ratio=float(raw["critical"]["min_peak_capacity_ratio"]),
        critical_min_growth_ratio=float(raw["critical"]["min_growth_ratio"]),
        high_min_peak_capacity_ratio=float(raw["high"]["min_peak_capacity_ratio"]),
        high_require_temp_for_capacity=bool(
            raw["high"]["require_temp_in_critical_band_for_capacity"]
        ),
        high_alt_min_growth_ratio=float(raw["high"]["alt_min_growth_ratio"]),
        high_alt_min_peak_cases=float(raw["high"]["alt_min_peak_cases"]),
        moderate_min_growth_ratio=float(raw["moderate"]["min_growth_ratio"]),
        moderate_require_temp_for_growth=bool(
            raw["moderate"]["require_temp_in_critical_band_for_growth"]
        ),
        moderate_alt_min_peak_capacity_ratio=float(
            raw["moderate"]["alt_min_peak_capacity_ratio"]
        ),
    )


@dataclass(frozen=True)
class RiskAssessment:
    """Single-origin heuristic risk assessment."""

    level: RiskLevel
    growth_ratio: float
    peak_capacity_ratio: float
    predicted_peak_cases: float
    temp_in_critical_band: bool
    reasons: list[str]
    is_heuristic: bool = True


def evaluate_risk_level(
    *,
    current_cases: float,
    predicted_cases: ArrayLike,
    current_temp_c: float,
    t_low_c: float | None,
    t_high_c: float | None,
    rules: RiskRules | None = None,
) -> RiskAssessment:
    """Classify forecast into Low / Moderate / High / Critical via explicit heuristic rules."""
    r = load_risk_rules() if rules is None else rules
    preds = np.asarray(predicted_cases, dtype=np.float64)
    if preds.size == 0:
        raise ValueError("predicted_cases must be non-empty")

    pred_peak = float(np.max(preds))
    denom = max(float(current_cases), r.baseline_floor_cases)
    growth_ratio = pred_peak / denom
    peak_cap_ratio = pred_peak / r.capacity_cases_per_week

    temp_in_band = (
        t_low_c is not None
        and t_high_c is not None
        and float(t_low_c) <= float(current_temp_c) <= float(t_high_c)
    )

    reasons: list[str] = []
    if peak_cap_ratio >= r.critical_min_peak_capacity_ratio and (
        growth_ratio >= r.critical_min_growth_ratio
        or current_cases >= r.capacity_cases_per_week
    ):
        reasons.append(
            f"Predicted peak ({pred_peak:.1f}) >= capacity ({r.capacity_cases_per_week:.0f}) "
            f"with growth={growth_ratio:.2f}x"
        )
        return RiskAssessment(
            level="Critical",
            growth_ratio=growth_ratio,
            peak_capacity_ratio=peak_cap_ratio,
            predicted_peak_cases=pred_peak,
            temp_in_critical_band=temp_in_band,
            reasons=reasons,
        )

    high_cap_cond = peak_cap_ratio >= r.high_min_peak_capacity_ratio and (
        temp_in_band or not r.high_require_temp_for_capacity
    )
    high_growth_cond = (
        growth_ratio >= r.high_alt_min_growth_ratio
        and pred_peak >= r.high_alt_min_peak_cases
    )
    if high_cap_cond or high_growth_cond:
        if high_cap_cond:
            reasons.append(
                f"Peak/capacity={peak_cap_ratio:.2f} >= {r.high_min_peak_capacity_ratio:.2f} "
                f"and temp_in_band={temp_in_band}"
            )
        if high_growth_cond:
            reasons.append(
                f"Growth={growth_ratio:.2f}x >= {r.high_alt_min_growth_ratio:.2f}x "
                f"with peak={pred_peak:.1f}"
            )
        return RiskAssessment(
            level="High",
            growth_ratio=growth_ratio,
            peak_capacity_ratio=peak_cap_ratio,
            predicted_peak_cases=pred_peak,
            temp_in_critical_band=temp_in_band,
            reasons=reasons,
        )

    mod_growth_cond = growth_ratio >= r.moderate_min_growth_ratio and (
        temp_in_band or not r.moderate_require_temp_for_growth
    )
    mod_cap_cond = peak_cap_ratio >= r.moderate_alt_min_peak_capacity_ratio
    if mod_growth_cond or mod_cap_cond:
        reasons.append(
            f"Moderate trigger (growth={growth_ratio:.2f}x, "
            f"peak/cap={peak_cap_ratio:.2f}, temp_in_band={temp_in_band})"
        )
        return RiskAssessment(
            level="Moderate",
            growth_ratio=growth_ratio,
            peak_capacity_ratio=peak_cap_ratio,
            predicted_peak_cases=pred_peak,
            temp_in_critical_band=temp_in_band,
            reasons=reasons,
        )

    reasons.append("All indicators below Moderate thresholds")
    return RiskAssessment(
        level="Low",
        growth_ratio=growth_ratio,
        peak_capacity_ratio=peak_cap_ratio,
        predicted_peak_cases=pred_peak,
        temp_in_critical_band=temp_in_band,
        reasons=reasons,
    )


def evaluate_risk_timeline(
    origin_summaries: Sequence[dict[str, Any]],
    table: pd.DataFrame,
    *,
    seasons: Sequence[int],
    rules: RiskRules | None = None,
) -> dict[int, dict[str, Any]]:
    """Evaluate first-firing weeks, lead times to peak/capacity, and false alarms per season."""
    r = load_risk_rules() if rules is None else rules
    df = table.copy()
    df["_ws"] = pd.to_datetime(df["week_start"])
    df["_iso_year"] = df["_ws"].dt.isocalendar().year.astype(int)

    out: dict[int, dict[str, Any]] = {}
    for year in seasons:
        sdf = df.loc[(df["_iso_year"] == year) & df["cases"].notna()].sort_values("_ws")
        if sdf.empty:
            continue
        peak_row = sdf.loc[sdf["cases"].idxmax()]
        actual_peak_ws = pd.to_datetime(peak_row["week_start"])
        actual_peak_cases = float(peak_row["cases"])

        cap_rows = sdf.loc[sdf["cases"] >= r.capacity_cases_per_week]
        actual_cap_ws = (
            pd.to_datetime(cap_rows.iloc[0]["week_start"]) if not cap_rows.empty else None
        )

        season_origins = [
            o for o in origin_summaries if int(o["season"]) == int(year)
        ]
        season_origins.sort(key=lambda x: str(x["origin"]))

        first_fired: dict[str, str | None] = {
            "Low": None,
            "Moderate": None,
            "High": None,
            "Critical": None,
        }
        lead_to_peak_weeks: dict[str, float | None] = {
            "Low": None,
            "Moderate": None,
            "High": None,
            "Critical": None,
        }
        lead_to_cap_weeks: dict[str, float | None] = {
            "Low": None,
            "Moderate": None,
            "High": None,
            "Critical": None,
        }
        false_alarms = 0
        unverifiable_alarms = 0

        for o in season_origins:
            lvl = str(o["risk_level"])
            o_ws = pd.to_datetime(str(o["origin"]))
            if first_fired[lvl] is None:
                first_fired[lvl] = str(o["origin"])
                lead_to_peak_weeks[lvl] = float((actual_peak_ws - o_ws).days / 7.0)
                if actual_cap_ws is not None:
                    lead_to_cap_weeks[lvl] = float((actual_cap_ws - o_ws).days / 7.0)
            # False alarm: High or Critical fires when next 12w never reaches half-capacity.
            # Alarms with no observed weeks in the window cannot be judged and are counted
            # separately instead of being called false.
            if lvl in ("High", "Critical"):
                horizon_end = o_ws + pd.Timedelta(weeks=12)
                win = df.loc[(df["_ws"] > o_ws) & (df["_ws"] <= horizon_end), "cases"].dropna()
                if win.empty:
                    unverifiable_alarms += 1
                elif float(win.max()) < r.capacity_cases_per_week * 0.5:
                    false_alarms += 1

        out[int(year)] = {
            "actual_peak_week": str(actual_peak_ws.date()),
            "actual_peak_cases": actual_peak_cases,
            "actual_capacity_crossing_week": (
                None if actual_cap_ws is None else str(actual_cap_ws.date())
            ),
            "first_fired": first_fired,
            "lead_to_peak_weeks": lead_to_peak_weeks,
            "lead_to_capacity_weeks": lead_to_cap_weeks,
            "false_alarms_high_or_critical": false_alarms,
            "unverifiable_alarms_high_or_critical": unverifiable_alarms,
            "n_origins": len(season_origins),
        }
    return out


def evaluate_warning_skill(
    origin_summaries: Sequence[dict[str, Any]],
    table: pd.DataFrame,
    *,
    windows: Sequence[int] = (4, 8, 12),
    rules: RiskRules | None = None,
) -> dict[str, dict[str, Any]]:
    """2x2 contingency table of warnings against capacity events, per look-ahead window.

    A warning is a High or Critical level at the origin. An event is at least one observed
    (non-interpolated) week with cases >= capacity in origin+1 .. origin+k. Origins with no
    observed week in that window are skipped. Reported: hits (TP), false alarms (FP),
    misses (FN), correct negatives (TN), precision = TP/(TP+FP), recall (probability of
    detection) = TP/(TP+FN) and false-alarm ratio = FP/(TP+FP).
    """
    r = load_risk_rules() if rules is None else rules
    df = table.copy()
    df["_ws"] = pd.to_datetime(df["week_start"])
    valid = df["cases"].notna() & ~df["cases_is_interpolated"].astype(bool)
    obs = df.loc[valid, ["_ws", "cases"]]

    out: dict[str, dict[str, Any]] = {}
    for k in windows:
        tp = fp = fn = tn = skipped = 0
        for o in origin_summaries:
            o_ws = pd.to_datetime(str(o["origin"]))
            win = obs.loc[(obs["_ws"] > o_ws) & (obs["_ws"] <= o_ws + pd.Timedelta(weeks=k))]
            if win.empty:
                skipped += 1
                continue
            event = bool(float(win["cases"].max()) >= r.capacity_cases_per_week)
            warned = str(o["risk_level"]) in ("High", "Critical")
            if warned and event:
                tp += 1
            elif warned:
                fp += 1
            elif event:
                fn += 1
            else:
                tn += 1
        out[str(k)] = {
            "window_weeks": int(k),
            "hits": tp,
            "false_alarms": fp,
            "misses": fn,
            "correct_negatives": tn,
            "skipped_no_data": skipped,
            "precision": (tp / (tp + fp)) if (tp + fp) else None,
            "recall": (tp / (tp + fn)) if (tp + fn) else None,
            "false_alarm_ratio": (fp / (tp + fp)) if (tp + fp) else None,
        }
    return out
