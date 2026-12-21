"""Leakage-proof forecasting baselines: persistence and seasonal naive (D11)."""

from __future__ import annotations

import numpy as np
import pandas as pd
from numpy.typing import NDArray


def _slice_causal(table: pd.DataFrame, origin: str | pd.Timestamp) -> pd.DataFrame:
    """Return a copy of table strictly containing rows with week_start <= origin."""
    origin_ts = pd.to_datetime(origin)
    ws = pd.to_datetime(table["week_start"])
    sub = table.loc[ws <= origin_ts].copy()
    sub["_ws"] = pd.to_datetime(sub["week_start"])
    sub = sub.sort_values("_ws").reset_index(drop=True)
    if sub.empty:
        raise ValueError(f"No observations available at or before origin {origin_ts.date()}")
    return sub


def persistence_forecast(
    table: pd.DataFrame,
    *,
    origin: str | pd.Timestamp,
    horizon_weeks: int = 12,
) -> NDArray[np.float64]:
    """Hold the last observed case count at or before origin flat over horizon_weeks."""
    if horizon_weeks < 1:
        raise ValueError("horizon_weeks must be >= 1")
    hist = _slice_causal(table, origin)
    cases = pd.to_numeric(hist["cases"], errors="coerce").to_numpy(dtype=np.float64)
    finite_idx = np.where(np.isfinite(cases))[0]
    if finite_idx.size == 0:
        raise ValueError(f"No finite case observations at or before origin {origin}")
    last_val = float(cases[int(finite_idx[-1])])
    return np.full(horizon_weeks, last_val, dtype=np.float64)


def seasonal_naive_forecast(
    table: pd.DataFrame,
    *,
    origin: str | pd.Timestamp,
    horizon_weeks: int = 12,
) -> NDArray[np.float64]:
    """Same ISO week from the most recent earlier year <= origin, falling back to persistence."""
    if horizon_weeks < 1:
        raise ValueError("horizon_weeks must be >= 1")
    origin_ts = pd.to_datetime(origin)
    hist = _slice_causal(table, origin_ts)
    fallback = float(persistence_forecast(hist, origin=origin_ts, horizon_weeks=1)[0])

    iso = hist["_ws"].dt.isocalendar()
    hist["_iso_year"] = iso.year.astype(int)
    hist["_iso_week"] = iso.week.astype(int)
    hist["_cases_num"] = pd.to_numeric(hist["cases"], errors="coerce")

    preds = np.empty(horizon_weeks, dtype=np.float64)
    for h in range(1, horizon_weeks + 1):
        target_ws = origin_ts + pd.Timedelta(weeks=h)
        t_iso = target_ws.isocalendar()
        t_year = int(t_iso.year)
        t_week = int(t_iso.week)

        cand = hist.loc[
            (hist["_iso_year"] < t_year)
            & (hist["_iso_week"] == t_week)
            & (hist["_cases_num"].notna())
        ]
        if cand.empty:
            preds[h - 1] = fallback
        else:
            preds[h - 1] = float(cand.iloc[-1]["_cases_num"])
    return preds
