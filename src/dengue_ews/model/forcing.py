"""Time-continuous weather forcing built from weekly knots via numerics.interpolation."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import ArrayLike, NDArray

from dengue_ews.numerics.interpolation import linear_interpolate


@dataclass(frozen=True)
class WeatherForcing:
    """Weekly-knot weather forcing with optional rainfall lag and scenario overrides."""

    t_knots: NDArray[np.float64]
    temp_knots: NDArray[np.float64]
    rain_knots: NDArray[np.float64]
    rain_lag_weeks: int = 0
    temp_delta_c: float = 0.0
    rain_scale: float = 1.0
    humidity_knots: NDArray[np.float64] | None = None

    def __post_init__(self) -> None:
        t_arr = np.asarray(self.t_knots, dtype=np.float64)
        temp_arr = np.asarray(self.temp_knots, dtype=np.float64)
        rain_arr = np.asarray(self.rain_knots, dtype=np.float64)
        if t_arr.ndim != 1 or temp_arr.ndim != 1 or rain_arr.ndim != 1:
            raise ValueError("t_knots, temp_knots, and rain_knots must be 1D arrays")
        if not (t_arr.size == temp_arr.size == rain_arr.size) or t_arr.size < 2:
            raise ValueError("Knots must have equal length >= 2")
        if (
            not np.all(np.isfinite(t_arr))
            or not np.all(np.isfinite(temp_arr))
            or not np.all(np.isfinite(rain_arr))
        ):
            raise ValueError("Weather forcing knots must be finite (no NaN or Inf)")
        if not np.all(np.diff(t_arr) > 0.0):
            raise ValueError("t_knots must be strictly increasing")
        if np.any(rain_arr < 0.0):
            raise ValueError("rain_knots must be non-negative")
        if self.rain_lag_weeks < 0:
            raise ValueError("rain_lag_weeks must be non-negative")
        if self.rain_scale < 0.0:
            raise ValueError("rain_scale must be non-negative")

        if self.humidity_knots is not None:
            hum_arr = np.asarray(self.humidity_knots, dtype=np.float64)
            if hum_arr.ndim != 1 or hum_arr.size != t_arr.size:
                raise ValueError("humidity_knots must be 1D with same length as t_knots")
            if not np.all(np.isfinite(hum_arr)) or np.any(hum_arr < 0.0):
                raise ValueError("humidity_knots must be finite and non-negative")
            object.__setattr__(self, "humidity_knots", hum_arr.copy())

        object.__setattr__(self, "t_knots", t_arr.copy())
        object.__setattr__(self, "temp_knots", temp_arr.copy())
        object.__setattr__(self, "rain_knots", rain_arr.copy())

    @classmethod
    def from_arrays(
        cls,
        t_knots: ArrayLike,
        temp_knots: ArrayLike,
        rain_knots: ArrayLike,
        *,
        rain_lag_weeks: int = 0,
        temp_delta_c: float = 0.0,
        rain_scale: float = 1.0,
        humidity_knots: ArrayLike | None = None,
    ) -> WeatherForcing:
        """Construct WeatherForcing from array-like inputs."""
        return cls(
            t_knots=np.asarray(t_knots, dtype=np.float64),
            temp_knots=np.asarray(temp_knots, dtype=np.float64),
            rain_knots=np.asarray(rain_knots, dtype=np.float64),
            rain_lag_weeks=rain_lag_weeks,
            temp_delta_c=temp_delta_c,
            rain_scale=rain_scale,
            humidity_knots=(
                None if humidity_knots is None else np.asarray(humidity_knots, dtype=np.float64)
            ),
        )

    @property
    def t_min(self) -> float:
        """Start of valid forcing domain (weeks)."""
        return float(self.t_knots[0])

    @property
    def t_max(self) -> float:
        """End of valid forcing domain (weeks)."""
        return float(self.t_knots[-1])

    def temperature(self, t: float) -> float:
        """Evaluate temperature (C) at time t (weeks); raises if t is outside [t_min, t_max]."""
        base = linear_interpolate(self.t_knots, self.temp_knots, float(t), out_of_range="raise")
        return float(base + self.temp_delta_c)

    def lagged_rainfall(self, t: float) -> float:
        """Evaluate lagged rainfall (mm/week) at time t; raises if t is outside [t_min, t_max]."""
        t_val = float(t)
        if t_val < self.t_min or t_val > self.t_max:
            raise ValueError(
                f"Query time t={t_val} is outside forcing domain [{self.t_min}, {self.t_max}]"
            )
        t_lag = max(self.t_min, t_val - float(self.rain_lag_weeks))
        base = linear_interpolate(self.t_knots, self.rain_knots, t_lag, out_of_range="raise")
        return float(max(0.0, base * self.rain_scale))

    def humidity(self, t: float) -> float:
        """Evaluate relative humidity (%) at time t (weeks), or 0.0 if not supplied."""
        t_val = float(t)
        if t_val < self.t_min or t_val > self.t_max:
            raise ValueError(
                f"Query time t={t_val} is outside forcing domain [{self.t_min}, {self.t_max}]"
            )
        if self.humidity_knots is None:
            return 0.0
        base = linear_interpolate(self.t_knots, self.humidity_knots, t_val, out_of_range="raise")
        return float(max(0.0, base))
