"""Weekly dengue forecasts and outbreak warnings for provinces.

Forecast model: the growth of log(1 + cases) from the origin week to a target week is a ridge
regression on recent growth and on the time of year. One regression is fitted per region and
horizon, using only weeks up to the origin. The other candidates (persistence, same week last
year, and the same regression with weather) are kept here so that the back-test can compare
them; the choice is explained in docs/guides/regional-forecast.md.

A series is an array of weekly counts with NaN for a week that was not reported.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any, Literal

import numpy as np
from numpy.typing import NDArray

from dengue_ews.numerics.linear import gaussian_elimination

FloatArray = NDArray[np.float64]
Level = Literal["Normal", "Elevated", "High", "Critical"]
Signal = Literal["none", "watch", "alert", "warning"]

MAX_HORIZON = 12
HISTORY = 8  # weeks before the origin that the features look back on
MIN_TRAIN_WEEKS = 52
RIDGE = 0.1  # chosen on origins before the 2025-26 test season
MAX_LOG_GROWTH = 3.0
WARNING_WINDOW = 4  # weeks ahead that the risk level and the warnings cover
ALERT_CHANCE = 0.5  # chosen in regional_candidates.py on weeks before the test season
INTERVAL = 0.80
MIN_ERRORS = 20  # past forecast errors needed before an interval is given
WEEKS_PER_YEAR = 365.25 / 7

# Percentiles of the region's own weekly counts up to the origin. The upper quartile is the
# usual upper limit of an endemic channel; the two higher levels mark rarer weeks.
LEVEL_PERCENTILES: tuple[tuple[Level, float], ...] = (
    ("Elevated", 75.0),
    ("High", 90.0),
    ("Critical", 97.5),
)
# With very few cases a percentile can be 0 or 2; a level then needs at least this many a week.
MIN_LIMITS: dict[str, float] = {"Elevated": 5.0, "High": 10.0, "Critical": 20.0}
LEVELS: tuple[Level, ...] = ("Normal", "Elevated", "High", "Critical")


def _season(week: date) -> FloatArray:
    """Annual and half-yearly harmonics for the week starting on ``week``."""
    phase = 2.0 * np.pi * week.timetuple().tm_yday / 365.25
    return np.array(
        [np.sin(phase), np.cos(phase), np.sin(2 * phase), np.cos(2 * phase)], dtype=np.float64
    )


def design(
    y: FloatArray, start: date, horizon: int, weather: FloatArray | None = None
) -> FloatArray:
    """Feature row for every origin week (NaN where the look-back is incomplete).

    Features: current level; growth over 1, 2 and 4 weeks; distance from the mean of the last
    nine weeks; change in the seasonal harmonics between origin and target week. With
    ``weather`` (weekly anomalies of temperature, log rainfall and humidity) the mean anomaly
    3 to 6 weeks before the target week is added, using only weeks up to the origin and the
    long-run normal (zero) after it.
    """
    n = len(y)
    x = np.full((n, 9 + (0 if weather is None else weather.shape[1])), np.nan)
    weeks = [start + timedelta(weeks=k) for k in range(n + horizon)]
    season = np.array([_season(w) for w in weeks])
    for t in range(HISTORY, n):
        x[t, :5] = (
            y[t],
            y[t] - y[t - 1],
            y[t] - y[t - 2],
            y[t] - y[t - 4],
            y[t] - float(np.mean(y[t - HISTORY : t + 1])),
        )
        x[t, 5:9] = season[t + horizon] - season[t]
        if weather is not None:
            lagged = [t + horizon - lag for lag in range(3, 7)]
            x[t, 9:] = np.mean(
                [weather[k] if k <= t else np.zeros(weather.shape[1]) for k in lagged], axis=0
            )
    return x


def ridge_predict(
    x: FloatArray, z: FloatArray, x_new: FloatArray, *, penalty: float = RIDGE
) -> float:
    """Fit standardised ridge regression by the normal equations and predict one row."""
    mean, sd = x.mean(axis=0), x.std(axis=0) + 1e-9
    s = (x - mean) / sd
    a = s.T @ s + penalty * len(z) * np.eye(s.shape[1])
    coef = gaussian_elimination(a, s.T @ (z - z.mean()))
    return float(z.mean() + ((x_new - mean) / sd) @ coef)


def predict_log(
    y: FloatArray, start: date, t: int, horizon: int, weather: FloatArray | None = None
) -> float:
    """Forecast log(1 + cases) ``horizon`` weeks after index ``t``, from data up to ``t``."""
    past = y[: t + 1]
    x = design(past, start, horizon, None if weather is None else weather[: t + 1])
    rows = np.arange(0, t + 1 - horizon)
    z = past[rows + horizon] - past[rows]
    ok = np.isfinite(z) & np.all(np.isfinite(x[rows]), axis=1)
    if not np.all(np.isfinite(x[t])):
        raise ValueError("The last nine weeks before the origin must all be reported")
    if int(ok.sum()) < MIN_TRAIN_WEEKS - HISTORY - MAX_HORIZON:
        raise ValueError("Too few reported weeks before this origin to fit the forecast")
    growth = ridge_predict(x[rows][ok], z[ok], x[t])
    return max(0.0, float(past[t]) + float(np.clip(growth, -MAX_LOG_GROWTH, MAX_LOG_GROWTH)))


def forecast_path(
    cases: FloatArray, start: date, t: int, weather: FloatArray | None = None
) -> FloatArray:
    """Forecast log(1 + cases) for 1..MAX_HORIZON weeks after index ``t``."""
    y = np.log1p(cases)
    return np.array(
        [predict_log(y, start, t, h, weather) for h in range(1, MAX_HORIZON + 1)],
        dtype=np.float64,
    )


def log_errors(cases: FloatArray, paths: FloatArray) -> FloatArray:
    """Observed minus predicted log cases per origin row and horizon column (NaN: unknown)."""
    y = np.log1p(cases)
    out = np.full(paths.shape, np.nan)
    for t in range(len(paths)):
        for h in range(1, paths.shape[1] + 1):
            if t + h < len(y):
                out[t, h - 1] = y[t + h] - paths[t, h - 1]
    return out


def error_range(errors: FloatArray, t: int, horizon: int) -> tuple[float, float] | None:
    """10th and 90th percentile of the errors whose target week had passed by index ``t``."""
    known = errors[: max(0, t + 1 - horizon), horizon - 1]
    known = known[np.isfinite(known)]
    if len(known) < MIN_ERRORS:
        return None
    tail = 50.0 * (1.0 - INTERVAL)
    lo, hi = np.percentile(known, [tail, 100.0 - tail])
    return float(lo), float(hi)


def high_chance(path: FloatArray, errors: FloatArray, t: int, limit: float) -> float | None:
    """Share of past errors that would lift one of the next four weeks to ``limit``.

    Each past forecast gives its four errors together, so that errors which last for several
    weeks are not counted as independent. Only forecasts whose four weeks had passed are used.
    """
    known = errors[: max(0, t + 1 - WARNING_WINDOW), :WARNING_WINDOW]
    known = known[np.all(np.isfinite(known), axis=1)]
    if len(known) < MIN_ERRORS:
        return None
    top = np.expm1(np.maximum(0.0, path[:WARNING_WINDOW] + known)).max(axis=1)
    return float(np.mean((top >= limit) & (top > 0)))


def level_limits(cases: FloatArray, t: int) -> dict[str, float]:
    """Lower limits of the Elevated, High and Critical levels from data up to index ``t``."""
    past = cases[: t + 1]
    past = past[np.isfinite(past)]
    return {
        name: max(MIN_LIMITS[name], float(np.percentile(past, p))) for name, p in LEVEL_PERCENTILES
    }


def level_of(value: float, limits: dict[str, float]) -> Level:
    """Highest level whose limit ``value`` reaches."""
    level: Level = "Normal"
    for name, _ in LEVEL_PERCENTILES:
        if value > 0 and value >= limits[name]:
            level = name
    return level


@dataclass(frozen=True)
class Outlook:
    """Everything the application says about one region from one origin week."""

    origin: date
    current: float
    weeks: list[date]
    predicted: FloatArray
    lower: list[float | None]
    upper: list[float | None]
    limits: dict[str, float]
    current_level: Level
    expected_level: Level
    possible_level: Level
    trend: Literal["increasing", "decreasing", "stable"]
    warning: Signal
    high_chance: float | None
    first_week_high: date | None
    peak_week: date | None


def make_outlook(cases: FloatArray, start: date, t: int, errors: FloatArray) -> Outlook:
    """Forecast from index ``t`` and derive trend, risk level, peak and warning."""
    path = forecast_path(cases, start, t)
    predicted = np.expm1(path)
    ranges = [error_range(errors, t, h) for h in range(1, MAX_HORIZON + 1)]
    lower = [None if r is None else float(np.expm1(max(0.0, p + r[0])))
             for p, r in zip(path, ranges, strict=True)]
    upper = [None if r is None else float(np.expm1(max(0.0, p + r[1])))
             for p, r in zip(path, ranges, strict=True)]
    weeks = [start + timedelta(weeks=t + h) for h in range(1, MAX_HORIZON + 1)]
    limits = level_limits(cases, t)
    current = float(cases[t])
    near = predicted[:WARNING_WINDOW]
    expected = level_of(float(near.max()), limits)
    near_upper = [u for u in upper[:WARNING_WINDOW] if u is not None]
    possible = level_of(max([float(near.max()), *near_upper]), limits)

    ratio = (float(near.mean()) + 1.0) / (current + 1.0)
    trend: Literal["increasing", "decreasing", "stable"] = (
        "increasing" if ratio >= 1.2 else "decreasing" if ratio <= 1 / 1.2 else "stable"
    )
    chance = high_chance(path, errors, t, limits["High"])
    warning: Signal = "none"
    if LEVELS.index(expected) >= 2:
        warning = "warning"
    elif chance is not None and chance >= ALERT_CHANCE:
        warning = "alert"
    elif LEVELS.index(possible) >= 2:
        warning = "watch"
    high = [w for w, v in zip(weeks, predicted, strict=True) if v >= limits["High"] and v > 0]
    top = int(np.argmax(predicted))
    rises = predicted[top] >= 1.2 * (current + 1.0)
    peak = weeks[top] if rises and top < MAX_HORIZON - 1 else None
    return Outlook(
        origin=start + timedelta(weeks=t),
        current=current,
        weeks=weeks,
        predicted=predicted,
        lower=lower,
        upper=upper,
        limits=limits,
        current_level=level_of(current, limits),
        expected_level=expected,
        possible_level=possible,
        trend=trend,
        warning=warning,
        high_chance=chance,
        first_week_high=high[0] if high else None,
        peak_week=peak,
    )


def last_season(cases: FloatArray, t: int) -> tuple[int, FloatArray] | None:
    """Counts of the next twelve calendar weeks in the newest year that reported them all.

    Returns the number of weeks back (a multiple of 52) and the counts. This is what was
    reported then, not a forecast.
    """
    for lag in range(52, t + 1, 52):
        seen = cases[t + 1 - lag : t + 1 - lag + MAX_HORIZON]
        if len(seen) == MAX_HORIZON and bool(np.all(np.isfinite(seen))):
            return lag, seen
    return None


def carry_over_factor(cases: FloatArray, lag: int) -> float | None:
    """Typical factor between a week's count and the count ``lag`` weeks earlier (median)."""
    size = np.abs(np.log1p(cases[lag:]) - np.log1p(cases[:-lag]))
    size = size[np.isfinite(size)]
    return float(np.exp(np.median(size))) if len(size) >= 26 else None


def summarise(actual: FloatArray, predicted: FloatArray) -> dict[str, Any]:
    """MAE, RMSE, sMAPE, bias and mean absolute log error of paired values."""
    if len(actual) == 0:
        return {"n": 0}
    e = predicted - actual
    size = np.abs(actual) + np.abs(predicted)
    smape = np.where(size > 0, 200.0 * np.abs(e) / np.where(size > 0, size, 1.0), 0.0)
    return {
        "n": len(actual),
        "mae": float(np.mean(np.abs(e))),
        "rmse": float(np.sqrt(np.mean(e**2))),
        "smape": float(np.mean(smape)),
        "bias": float(np.mean(e)),
        "log_mae": float(np.mean(np.abs(np.log1p(predicted) - np.log1p(actual)))),
    }
