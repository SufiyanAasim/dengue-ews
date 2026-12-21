"""Current weather forecast (16 days) for the regions, from Open-Meteo.

The forecast describes coming conditions only. It is not an input of the case forecast, and it
is never stored as observed weather.
"""

from __future__ import annotations

import logging
import time
from datetime import UTC, datetime
from typing import Any

import requests

from dengue_ews.data.regions import REGIONS, WEATHER_POINTS

logger = logging.getLogger(__name__)

URL = "https://api.open-meteo.com/v1/forecast"
FIELDS = (
    "temperature_2m_mean",
    "temperature_2m_min",
    "temperature_2m_max",
    "precipitation_sum",
    "relative_humidity_2m_mean",
)
KEEP_SECONDS = 3 * 3600
RETRY_SECONDS = 300
_cache: dict[str, tuple[float, dict[str, Any]]] = {}


def _download(region: str) -> dict[str, Any]:
    points = [WEATHER_POINTS[c] for c in REGIONS[region].weather]
    params = {
        "latitude": ",".join(str(p.lat) for p in points),
        "longitude": ",".join(str(p.lon) for p in points),
        "daily": ",".join(FIELDS),
        "timezone": "Asia/Karachi",
        "forecast_days": "16",
    }
    response = requests.get(URL, params=params, timeout=8)
    response.raise_for_status()
    body = response.json()
    places = [p["daily"] for p in (body if isinstance(body, list) else [body])]
    days = []
    for i, day in enumerate(places[0]["time"]):
        row: dict[str, Any] = {"date": day}
        for field in FIELDS:
            values = [p[field][i] for p in places]
            row[field] = (
                None if any(v is None for v in values) else round(sum(values) / len(values), 1)
            )
        if row["temperature_2m_mean"] is not None:
            days.append(row)
    return {
        "available": True,
        "retrieved_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "places": [p.name for p in points],
        "days": days,
    }


def weather_forecast(region: str) -> dict[str, Any]:
    """Forecast for a region, kept for three hours; ``available`` is False if it failed."""
    now = time.monotonic()
    hit = _cache.get(region)
    if hit is not None and now < hit[0]:
        return hit[1]
    try:
        result, keep = _download(region), KEEP_SECONDS
    except (requests.RequestException, KeyError, ValueError, IndexError, TypeError) as exc:
        logger.warning("Weather forecast for %s not available: %s", region, exc)
        result, keep = {"available": False, "retrieved_at": None, "places": [], "days": []}, (
            RETRY_SECONDS
        )
    _cache[region] = (now + keep, result)
    return result
