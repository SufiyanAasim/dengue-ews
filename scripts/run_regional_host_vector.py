"""Run the host-vector model on the regional series and compare it with the chosen forecast.

Writes data/processed/regional/host_vector_check.json. The model uses climatological weather
after each origin, exactly like the national back-test.
"""

from __future__ import annotations

import json
from concurrent.futures import ProcessPoolExecutor
from datetime import timedelta
from typing import Any

import numpy as np
import pandas as pd

from dengue_ews.data.regional import OUT_DIR
from dengue_ews.data.regions import REGIONS
from dengue_ews.forecast import regional as rf
from dengue_ews.forecast.forecaster import forecast
from dengue_ews.forecast.regional_backtest import HORIZON_GROUPS, compare_models, load_series


def one(job: tuple[str, int]) -> list[float] | None:
    """Host-vector forecast of log cases for one region and origin; None if the fit fails."""
    region, t = job
    start, cases = load_series(region)
    weather = pd.read_csv(OUT_DIR / "weather.csv")
    weather = weather[weather["region"] == region].rename(columns={"temp_mean": "avg_temp"})
    weather = weather[["week_start", "avg_temp", "rainfall", "humidity"]]
    weeks = [(start + timedelta(weeks=k)).isoformat() for k in range(t + 1)]
    df = weather.set_index("week_start").loc[weeks].rename_axis("week_start").reset_index()
    df["cases"] = cases[: t + 1]
    df["cases_is_interpolated"] = False
    past = weather[weather["week_start"] <= weeks[-1]].reset_index(drop=True)
    try:
        fc = forecast(
            df,
            origin=weeks[-1],
            horizon_weeks=rf.MAX_HORIZON,
            weather_mode="climatology",
            weather_history=past,
        )
    except ValueError:
        return None
    return [float(v) for v in np.log1p(np.maximum(0.0, fc.predicted_cases))]


def main() -> None:
    evaluation = json.loads((OUT_DIR / "evaluation.json").read_text(encoding="utf-8"))
    codes = [c for c, s in REGIONS.items() if s.forecast]
    out: dict[str, Any] = {}
    with ProcessPoolExecutor(max_workers=8) as pool:
        for code in codes:
            _, cases = load_series(code)
            n = len(cases)
            rows = range(rf.MIN_TRAIN_WEEKS, n)
            paths = np.full((n, rf.MAX_HORIZON), np.nan)
            failed = 0
            for t, row in zip(rows, pool.map(one, [(code, t) for t in rows], chunksize=8),
                              strict=True):
                if row is None:
                    failed += 1
                else:
                    paths[t] = row
            chosen = np.array(
                [[np.nan] * rf.MAX_HORIZON if p is None else p
                 for p in evaluation["regions"][code]["paths"]]
            )
            y = np.log1p(cases)
            flat = np.repeat(y[:, None], rf.MAX_HORIZON, axis=1)
            hole = np.isnan(paths)  # compare all models on the same weeks
            chosen[hole] = np.nan
            flat[hole] = np.nan
            models = {"host_vector": paths, "seasonal_growth": chosen, "persistence": flat}
            out[code] = {"failed_fits": failed, "all": compare_models(cases, models, rows, n)}
    (OUT_DIR / "host_vector_check.json").write_text(
        json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n"
    )
    for code in codes:
        for g in HORIZON_GROUPS:
            r = out[code]["all"][g]
            print(code, g, {m: (round(v["mae"], 1), round(v["log_skill"], 2))
                            for m, v in r.items()})


if __name__ == "__main__":
    main()
