"""Leave-one-season-out check of the forecast calibration settings.

The default settings (window, decay, prior weight, prior R0^2) were chosen by looking at all
three back-test seasons. This script estimates how much of the reported skill survives when
the settings are chosen without the season being scored: for each held-out season it picks,
from a small grid, the setting with the best mean skill vs. persistence on the other seasons,
then scores that setting on the held-out season. Results go to
data/processed/backtests/season_holdout.json and are exported to docs/results.json.
"""

from __future__ import annotations

import itertools
import json
import logging
import tempfile
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from dengue_ews.data.manifest import REPO_ROOT
from dengue_ews.forecast.backtest import DEFAULT_BACKTEST_DIR, BacktestConfig, run_backtest

logging.basicConfig(level=logging.WARNING)

GRID = {
    "window_weeks": (4, 6, 8),
    "window_decay": (0.4, 0.6, 1.0),
    "prior_weight": (0.03, 0.1, 0.3),
    "prior_r0_squared": (0.4, 0.8, 1.2),
}


def _season_skill(payload: dict[str, Any]) -> dict[int, tuple[float, float]]:
    """Mean (over horizons) skill vs persistence and vs seasonal naive, per season."""
    rows = [r for r in payload["per_season_horizon"] if r["mode"] == "climatology"]
    df = pd.DataFrame(rows)
    out: dict[int, tuple[float, float]] = {}
    for season, grp in df.groupby("season"):
        out[int(season)] = (
            float(grp["skill_vs_persistence"].mean()),
            float(grp["skill_vs_seasonal_naive"].mean()),
        )
    return out


def main() -> None:
    table = pd.read_csv(REPO_ROOT / "data" / "processed" / "weekly_pakistan_national.csv")
    history = pd.read_csv(REPO_ROOT / "data" / "processed" / "weekly_weather_karachi.csv")
    keys = list(GRID)
    results: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory() as tmp:
        for values in itertools.product(*(GRID[k] for k in keys)):
            settings = dict(zip(keys, values, strict=True))
            cfg = BacktestConfig(weather_modes=("climatology",), **settings)  # type: ignore[arg-type]
            payload = run_backtest(
                table, config=cfg, cache_dir=Path(tmp), weather_history=history
            )
            results.append({"settings": settings, "skill": _season_skill(payload)})

    seasons = sorted(results[0]["skill"])
    holdout: list[dict[str, Any]] = []
    for held in seasons:
        others = [s for s in seasons if s != held]
        best = max(results, key=lambda r: np.mean([r["skill"][s][0] for s in others]))
        holdout.append(
            {
                "held_out_season": held,
                "chosen_settings": best["settings"],
                "skill_vs_persistence": best["skill"][held][0],
                "skill_vs_seasonal_naive": best["skill"][held][1],
            }
        )

    default = BacktestConfig()
    default_row = next(
        r
        for r in results
        if r["settings"]
        == {
            "window_weeks": default.window_weeks,
            "window_decay": default.window_decay,
            "prior_weight": default.prior_weight,
            "prior_r0_squared": default.prior_r0_squared,
        }
    )
    summary = {
        "grid": {k: list(v) for k, v in GRID.items()},
        "n_settings": len(results),
        "holdout": holdout,
        "mean_holdout_skill_vs_persistence": float(
            np.mean([h["skill_vs_persistence"] for h in holdout])
        ),
        "mean_holdout_skill_vs_seasonal_naive": float(
            np.mean([h["skill_vs_seasonal_naive"] for h in holdout])
        ),
        "default_in_sample_skill_vs_persistence": float(
            np.mean([v[0] for v in default_row["skill"].values()])
        ),
        "default_in_sample_skill_vs_seasonal_naive": float(
            np.mean([v[1] for v in default_row["skill"].values()])
        ),
    }
    out_path = DEFAULT_BACKTEST_DIR / "season_holdout.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8", newline="\n")
    for h in holdout:
        print(
            f"held-out {h['held_out_season']}: skill vs persistence "
            f"{h['skill_vs_persistence']:+.3f}, vs seasonal naive "
            f"{h['skill_vs_seasonal_naive']:+.3f} with {h['chosen_settings']}"
        )
    print(
        f"mean held-out skill: {summary['mean_holdout_skill_vs_persistence']:+.3f} vs persistence,"
        f" {summary['mean_holdout_skill_vs_seasonal_naive']:+.3f} vs seasonal naive"
    )
    print(f"Wrote {out_path}")


if __name__ == "__main__":
    main()
