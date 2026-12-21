"""Empirical back-test error bands from strictly earlier origins (D11)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class ErrorBand:
    """Empirical residual quantile band for a single forecast horizon."""

    horizon: int
    label: str
    n_samples: int
    lower_quantile: float
    upper_quantile: float
    residual_low: float | None
    residual_high: float | None
    lower_bound: float | None
    upper_bound: float | None


def compute_backtest_error_bands(
    records: Sequence[dict[str, object]],
    *,
    origin: str | pd.Timestamp,
    predicted_cases: Sequence[float],
    quantiles: tuple[float, float] = (0.10, 0.90),
    min_samples: int = 3,
) -> list[ErrorBand]:
    """Compute empirical 'back-test error range' using strictly earlier origins only.

    A historical residual (actual - predicted) at (r_origin, r_target_week) is eligible
    at forecast origin `origin` ONLY if:
      1. r_origin < origin  (strictly earlier forecast origin)
      2. r_target_week <= origin  (actual realization was already known by origin)
    """
    q_lo, q_hi = float(quantiles[0]), float(quantiles[1])
    if not (0.0 <= q_lo < q_hi <= 1.0):
        raise ValueError(f"Invalid quantiles: {quantiles}")

    origin_ts = pd.to_datetime(origin)
    n_h = len(predicted_cases)
    bands: list[ErrorBand] = []

    for h in range(1, n_h + 1):
        resids: list[float] = []
        for rec in records:
            if int(str(rec["horizon"])) != h:
                continue
            r_origin = pd.to_datetime(str(rec["origin"]))
            r_target = pd.to_datetime(str(rec["target_week"]))
            if r_origin >= origin_ts or r_target > origin_ts:
                continue
            actual = rec.get("actual")
            pred = rec.get("predicted")
            if actual is None or pred is None:
                continue
            a_f = float(actual)  # type: ignore[arg-type]
            p_f = float(pred)  # type: ignore[arg-type]
            if np.isfinite(a_f) and np.isfinite(p_f):
                resids.append(a_f - p_f)

        pred_h = float(predicted_cases[h - 1])
        if len(resids) < min_samples:
            bands.append(
                ErrorBand(
                    horizon=h,
                    label="back-test error range",
                    n_samples=len(resids),
                    lower_quantile=q_lo,
                    upper_quantile=q_hi,
                    residual_low=None,
                    residual_high=None,
                    lower_bound=None,
                    upper_bound=None,
                )
            )
        else:
            arr = np.asarray(resids, dtype=np.float64)
            r_lo = float(np.quantile(arr, q_lo))
            r_hi = float(np.quantile(arr, q_hi))
            bands.append(
                ErrorBand(
                    horizon=h,
                    label="back-test error range",
                    n_samples=len(resids),
                    lower_quantile=q_lo,
                    upper_quantile=q_hi,
                    residual_low=r_lo,
                    residual_high=r_hi,
                    lower_bound=max(0.0, pred_h + r_lo),
                    upper_bound=max(0.0, pred_h + r_hi),
                )
            )
    return bands
