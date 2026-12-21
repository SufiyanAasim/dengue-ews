"""Data-driven plain-language verdict generator from back-test metrics (Rule e)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class HorizonVerdict:
    """Skill verdict for a single forecast horizon."""

    horizon: int
    n_seasons: int
    seasons_beating_persistence: int
    seasons_beating_seasonal_naive: int
    seasons_beating_both: int
    mean_skill_vs_persistence: float
    mean_skill_vs_seasonal_naive: float
    beats_both_in_majority: bool


@dataclass(frozen=True)
class VerdictReport:
    """Overall plain-language verdict derived strictly from back-test numbers."""

    headline_mode: str
    verdict_label: str
    summary_text: str
    per_horizon: list[HorizonVerdict]


def generate_verdict(
    per_season_horizon: Sequence[dict[str, Any]],
    *,
    headline_mode: str = "climatology",
    max_horizon: int = 12,
) -> VerdictReport:
    """Compute an honest plain-language verdict from per-season, per-horizon metrics."""
    horizon_verdicts: list[HorizonVerdict] = []
    for h in range(1, max_horizon + 1):
        rows = [
            r
            for r in per_season_horizon
            if int(r["horizon"]) == h and str(r["mode"]) == headline_mode
        ]
        if not rows:
            continue
        n_s = len(rows)
        beat_p = sum(1 for r in rows if float(r["skill_vs_persistence"]) > 0.0)
        beat_sn = sum(1 for r in rows if float(r["skill_vs_seasonal_naive"]) > 0.0)
        beat_both = sum(
            1
            for r in rows
            if float(r["skill_vs_persistence"]) > 0.0
            and float(r["skill_vs_seasonal_naive"]) > 0.0
        )
        mean_sp = sum(float(r["skill_vs_persistence"]) for r in rows) / n_s
        mean_ssn = sum(float(r["skill_vs_seasonal_naive"]) for r in rows) / n_s
        majority = beat_both > (n_s / 2.0)
        horizon_verdicts.append(
            HorizonVerdict(
                horizon=h,
                n_seasons=n_s,
                seasons_beating_persistence=beat_p,
                seasons_beating_seasonal_naive=beat_sn,
                seasons_beating_both=beat_both,
                mean_skill_vs_persistence=mean_sp,
                mean_skill_vs_seasonal_naive=mean_ssn,
                beats_both_in_majority=majority,
            )
        )

    if not horizon_verdicts:
        return VerdictReport(
            headline_mode=headline_mode,
            verdict_label="no demonstrated skill",
            summary_text="No back-test horizons were available; no demonstrated skill.",
            per_horizon=[],
        )

    n_majority_horizons = sum(1 for hv in horizon_verdicts if hv.beats_both_in_majority)
    n_total_h = len(horizon_verdicts)
    avg_sp = sum(hv.mean_skill_vs_persistence for hv in horizon_verdicts) / n_total_h
    avg_ssn = sum(hv.mean_skill_vs_seasonal_naive for hv in horizon_verdicts) / n_total_h

    # Also check relative error where actual >= 5 cases across all headline rows
    rel_vals = [
        float(r["mean_relative_error_ge5"])
        for r in per_season_horizon
        if str(r["mode"]) == headline_mode and r.get("mean_relative_error_ge5") is not None
    ]
    mean_rel = (sum(rel_vals) / len(rel_vals)) if rel_vals else float("inf")

    if (
        n_majority_horizons >= int(0.75 * n_total_h)
        and avg_sp > 0.15
        and avg_ssn > 0.15
        and mean_rel < 0.25
    ):
        label = "accurate"
        summary = (
            f"The {headline_mode} model is accurate across {n_majority_horizons}/{n_total_h} "
            f"horizons, beating both baselines in most seasons (mean skill {avg_sp:+.3f} vs "
            f"persistence, {avg_ssn:+.3f} vs seasonal naive; mean rel err {mean_rel:.1%})."
        )
    elif n_majority_horizons > n_total_h / 2.0 and avg_sp > 0.0 and avg_ssn > 0.0:
        label = "moderate skill (not yet accurate)"
        summary = (
            f"The {headline_mode} model beats both baselines in a majority of seasons on "
            f"{n_majority_horizons}/{n_total_h} horizons (mean skill {avg_sp:+.3f} vs "
            f"persistence, {avg_ssn:+.3f} vs seasonal naive), but error magnitudes "
            f"(mean rel err {mean_rel:.1%} where actual >= 5) do not support calling it accurate."
        )
    else:
        label = "no demonstrated skill"
        summary = (
            f"The {headline_mode} model has no demonstrated skill over the baselines: it beats "
            f"both persistence and seasonal naive in a majority of seasons on only "
            f"{n_majority_horizons}/{n_total_h} horizons (mean MAE skill {avg_sp:+.3f} vs "
            f"persistence, {avg_ssn:+.3f} vs seasonal naive)."
        )

    return VerdictReport(
        headline_mode=headline_mode,
        verdict_label=label,
        summary_text=summary,
        per_horizon=horizon_verdicts,
    )
