"""Validation, robust outlier flagging, and causal gap filling using numerics.interpolation."""

from __future__ import annotations

from typing import Literal

import numpy as np
import pandas as pd
from numpy.typing import NDArray

from dengue_ews.numerics.interpolation import fill_gaps_windowed, linear_interpolate

GapMethod = Literal["linear", "newton"]

PHYSICAL_RANGES: dict[str, tuple[float, float]] = {
    "avg_temp": (-10.0, 55.0),
    "rainfall": (0.0, 1500.0),
    "humidity": (0.0, 100.0),
}


def validate_weekly_frame(df: pd.DataFrame) -> None:
    """Validate continuous Monday calendar, no duplicates, non-negative cases, physical weather."""
    if df.empty:
        raise ValueError("Weekly dataframe is empty")
    if "week_start" not in df.columns:
        raise ValueError("Missing required column 'week_start'")

    ws = pd.to_datetime(df["week_start"], errors="raise")
    if not (ws.dt.weekday == 0).all():
        raise ValueError("All week_start dates must be Mondays (ISO week start)")
    if ws.duplicated().any():
        raise ValueError("Duplicate week_start values found")
    if not ws.is_monotonic_increasing:
        raise ValueError("week_start must be strictly increasing")

    diffs = ws.diff().dt.days.dropna()
    if not (diffs == 7).all():
        bad = diffs[diffs != 7].tolist()
        raise ValueError(f"Weekly calendar is not continuous (non-7-day steps: {bad[:5]})")

    if "cases" in df.columns:
        valid_cases = df["cases"].dropna()
        if np.any(valid_cases < 0):
            raise ValueError("Negative case counts are invalid")
        if not np.all(np.isclose(valid_cases, np.round(valid_cases))):
            raise ValueError("Non-integer observed case counts encountered")

    for col, (lo, hi) in PHYSICAL_RANGES.items():
        if col in df.columns:
            vals = df[col].dropna()
            if len(vals) > 0 and (vals.min() < lo or vals.max() > hi):
                raise ValueError(
                    f"Weather column '{col}' out of physical range [{lo}, {hi}]: "
                    f"[{vals.min()}, {vals.max()}]"
                )


def flag_robust_outliers(
    series: pd.Series,
    *,
    z_thresh: float = 3.5,
) -> NDArray[np.bool_]:
    """Flag outliers via modified z-score (0.6745 * (x - median) / MAD) without deleting data."""
    arr = pd.to_numeric(series, errors="coerce").to_numpy(dtype=np.float64)
    flags = np.zeros(arr.size, dtype=np.bool_)
    valid_mask = np.isfinite(arr)
    vals = arr[valid_mask]
    if vals.size < 3:
        return flags

    med = float(np.median(vals))
    abs_dev = np.abs(vals - med)
    mad = float(np.median(abs_dev))
    if mad == 0.0:
        # Fallback to mean absolute deviation if >50% of values equal the median
        mean_ad = float(np.mean(abs_dev))
        if mean_ad == 0.0:
            return flags
        mod_z = (arr[valid_mask] - med) / (1.2533 * mean_ad)
    else:
        mod_z = 0.6745 * (arr[valid_mask] - med) / mad

    flags[valid_mask] = np.abs(mod_z) > z_thresh
    return flags


def _fill_short_gaps_linear(
    x: NDArray[np.float64],
    y: NDArray[np.float64],
    *,
    max_gap: int,
) -> tuple[NDArray[np.float64], NDArray[np.bool_]]:
    """Fill interior NaN gaps of length <= max_gap using numerics.linear_interpolate."""
    filled = y.copy()
    is_interp = np.zeros(y.size, dtype=np.bool_)
    valid_idx = np.where(np.isfinite(y))[0]
    if valid_idx.size < 2 or max_gap <= 0:
        return filled, is_interp

    n = y.size
    i = 0
    while i < n:
        if np.isfinite(y[i]):
            i += 1
            continue
        j = i
        while j < n and not np.isfinite(y[j]):
            j += 1
        gap_len = j - i
        if gap_len <= max_gap and i > 0 and j < n:
            left_idx = int(valid_idx[valid_idx < i][-1])
            right_idx = int(valid_idx[valid_idx >= j][0])
            xq = x[i:j]
            filled[i:j] = linear_interpolate(
                [x[left_idx], x[right_idx]],
                [y[left_idx], y[right_idx]],
                xq,
            )
            is_interp[i:j] = True
        i = j
    return filled, is_interp


def fill_short_gaps(
    df: pd.DataFrame,
    *,
    method: GapMethod = "linear",
    max_gap: int = 2,
    max_degree: int = 3,
) -> pd.DataFrame:
    """Fill gaps <= max_gap in cases and weather columns using numerics.interpolation."""
    if method not in ("linear", "newton"):
        raise ValueError(f"Unsupported gap-fill method: {method!r}")

    out = df.copy()
    x = np.arange(len(out), dtype=np.float64)

    def _apply(col: str) -> NDArray[np.bool_]:
        y = pd.to_numeric(out[col], errors="coerce").to_numpy(dtype=np.float64)
        if method == "linear":
            filled, mask = _fill_short_gaps_linear(x, y, max_gap=max_gap)
        else:
            filled, mask = fill_gaps_windowed(
                x, y, max_gap=max_gap, max_degree=max_degree, causal=False
            )
        out[col] = filled
        return mask

    cases_mask = _apply("cases") if "cases" in out.columns else np.zeros(len(out), dtype=bool)
    out["cases_is_interpolated"] = cases_mask

    weather_mask = np.zeros(len(out), dtype=bool)
    for wcol in ("avg_temp", "rainfall", "humidity"):
        if wcol in out.columns:
            weather_mask = weather_mask | _apply(wcol)
    out["weather_is_interpolated"] = weather_mask
    return out


def fill_causal(
    table: pd.DataFrame,
    origin: str | pd.Timestamp,
    *,
    method: GapMethod = "linear",
    max_gap: int = 2,
    max_degree: int = 3,
) -> pd.DataFrame:
    """Strictly causal gap fill using only observations with week_start <= origin (D8).

    Never uses any observation after `origin` and never fills a gap extending past `origin`
    (trailing NaNs at/before `origin` remain NaN).
    """
    origin_ts = pd.to_datetime(origin)
    ws = pd.to_datetime(table["week_start"])
    prefix = table.loc[ws <= origin_ts].copy().reset_index(drop=True)
    if prefix.empty:
        return prefix
    return fill_short_gaps(prefix, method=method, max_gap=max_gap, max_degree=max_degree)
