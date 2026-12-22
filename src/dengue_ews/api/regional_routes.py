"""/api/v1/regional: provincial observations, forecasts, warnings and environment."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Any

import numpy as np
import pandas as pd
from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from dengue_ews.api.errors import ProblemDetailError
from dengue_ews.api.routes import get_db
from dengue_ews.data.regional import OUT_DIR, SERIES_START
from dengue_ews.data.regions import DISTRICT_SHAPES, KARACHI_POPULATION, REGIONS, WEATHER_POINTS
from dengue_ews.data.weather_live import weather_forecast
from dengue_ews.db.models import Region, WeatherHistory
from dengue_ews.db.regional import fetch_cases
from dengue_ews.forecast import regional as rf
from dengue_ews.forecast.regional import FloatArray
from dengue_ews.model.traits import load_model_parameters, r0_squared

router = APIRouter(prefix="/api/v1/regional", tags=["regional"])
DbDep = Annotated[Session, Depends(get_db)]
START = date.fromisoformat(SERIES_START)
NORMAL_YEARS = (2010, 2022)


class RegionalForecastRequest(BaseModel):
    """Region, origin week (default: the latest reported week) and number of weeks ahead."""

    region: str
    origin: date | None = None
    horizon_weeks: int = Field(default=rf.MAX_HORIZON, ge=1, le=rf.MAX_HORIZON)


@lru_cache(maxsize=8)
def _read_json(path: Path, _modified: float) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))  # type: ignore[no-any-return]


def _stored(name: str) -> dict[str, Any]:
    path = OUT_DIR / name
    if not path.exists():
        raise ProblemDetailError(
            status_code=status.HTTP_409_CONFLICT,
            title="Regional Data Not Built",
            detail=f"{name} is missing; run scripts/refresh_data.py first.",
        )
    return _read_json(path, path.stat().st_mtime)


def _check_region(code: str, *, forecast: bool = False) -> None:
    if code not in REGIONS:
        raise ProblemDetailError(
            status_code=status.HTTP_404_NOT_FOUND,
            title="Unknown Region",
            detail=f"Region '{code}' is not one of {sorted(REGIONS)}.",
        )
    if forecast and not REGIONS[code].forecast:
        raise ProblemDetailError(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            title="No Forecast For This Region",
            detail=f"{REGIONS[code].name} did not report in most weeks, so there is no forecast.",
        )


def _cases(db: Session, code: str) -> FloatArray:
    """Counts on a complete weekly calendar from the first unbroken week."""
    s = fetch_cases(db, code)
    s = s[s.index >= SERIES_START]
    if s.empty:
        raise ProblemDetailError(
            status_code=status.HTTP_409_CONFLICT,
            title="Database Not Loaded",
            detail="No regional cases found in the database; run load-data first.",
        )
    calendar = pd.date_range(SERIES_START, s.index[-1], freq="7D").strftime("%Y-%m-%d")
    return np.asarray(s.reindex(calendar), dtype=np.float64)


def _errors(code: str, cases: FloatArray) -> FloatArray:
    """Errors of the back-test forecasts against the cases now in the database."""
    stored = _stored("evaluation.json")["regions"][code]["paths"]
    paths = np.full((len(cases), rf.MAX_HORIZON), np.nan)
    for t, row in enumerate(stored[: len(cases)]):
        if row is not None:
            paths[t] = row
    return rf.log_errors(cases, paths)


def _week(t: int) -> str:
    return (START + timedelta(weeks=t)).isoformat()


def _number(value: float | None, digits: int = 1) -> float | None:
    return None if value is None or not np.isfinite(value) else round(float(value), digits)


def _same_season(cases: FloatArray, t: int) -> dict[str, Any]:
    """Counts of the same time of year (plus or minus one week) in earlier years."""
    earlier = []
    for years in range(1, 1 + t // 52):
        centre = t - round(years * rf.WEEKS_PER_YEAR)
        window = cases[max(0, centre - 1) : centre + 2] if centre >= 0 else np.array([])
        if len(window) and np.any(np.isfinite(window)):
            earlier.append(float(np.nanmean(window)))
    return {
        "years": len(earlier),
        "mean": _number(float(np.mean(earlier))) if earlier else None,
        "last_year": _number(earlier[0]) if earlier else None,
    }


def _describe(db: Session, code: str, t: int | None = None) -> dict[str, Any]:
    """Outlook of one region from index ``t`` (default: the latest forecastable week)."""
    cases = _cases(db, code)
    errors = _errors(code, cases)
    if t is None:
        ready = [
            k for k in range(rf.HISTORY, len(cases))
            if np.all(np.isfinite(cases[k - rf.HISTORY : k + 1]))
        ]
        t = ready[-1]
    # An outlook for a past week uses only what was known then
    o = rf.make_outlook(cases[: t + 1], START, t, errors)
    spec = REGIONS[code]
    seen = [cases[t + h] if t + h < len(cases) else np.nan for h in range(1, rf.MAX_HORIZON + 1)]
    previous = float(cases[t - 1])
    return {
        "region": code,
        "name": spec.name,
        "basis": spec.basis,
        "population": spec.population,
        "origin": o.origin.isoformat(),
        "current_cases": o.current,
        "previous_cases": _number(previous),
        "four_week_mean": _number(float(np.mean(cases[t - 3 : t + 1]))),
        "previous_four_week_mean": _number(float(np.mean(cases[t - 7 : t - 3]))),
        "cases_per_100k": round(o.current / spec.population * 1e5, 3),
        "same_season": _same_season(cases, t),
        "highest_on_record": _number(float(np.nanmax(cases[: t + 1]))),
        "highest_week": _week(int(np.nanargmax(cases[: t + 1]))),
        "limits": {k: round(v, 1) for k, v in o.limits.items()},
        "current_level": o.current_level,
        "expected_level": o.expected_level,
        "possible_level": o.possible_level,
        "trend": o.trend,
        "warning": o.warning,
        "high_chance": _number(o.high_chance, 2),
        "first_week_high": o.first_week_high.isoformat() if o.first_week_high else None,
        "peak_week": o.peak_week.isoformat() if o.peak_week else None,
        "forecast": [
            {
                "week_start": w.isoformat(),
                "weeks_ahead": h,
                "cases": _number(p),
                "lower": _number(lo),
                "upper": _number(hi),
                "reported": _number(a),
            }
            for h, (w, p, lo, hi, a) in enumerate(
                zip(o.weeks, o.predicted, o.lower, o.upper, seen, strict=True), start=1
            )
        ],
    }


def _last_season(
    cases: FloatArray, last: str, carry_over: dict[str, dict[str, float | None]]
) -> dict[str, Any] | None:
    """What a region without a forecast reported in the same weeks of its newest full season."""
    t = (date.fromisoformat(last) - START).days // 7
    full = np.full(t + 1, np.nan)
    full[: min(len(cases), t + 1)] = cases[: t + 1]
    found = rf.last_season(full, t)
    if found is None:
        return None
    lag, seen = found
    factors = [v for v in carry_over.get(str(lag), {}).values() if v is not None]
    return {
        "years_back": lag // 52,
        "weeks": [
            {"week_start": _week(t + h), "reported_in": _week(t + h - lag), "cases": float(v)}
            for h, v in enumerate(seen, start=1)
        ],
        "typical_factor": [round(min(factors), 1), round(max(factors), 1)] if factors else None,
    }


@router.get("/outlook")
def outlook(db: DbDep) -> dict[str, Any]:
    """Current situation, forecast, risk level and warning for every region."""
    evaluation = _stored("evaluation.json")
    quality = _stored("quality.json")
    regions = [_describe(db, code) for code, spec in REGIONS.items() if spec.forecast]
    last = max(r["origin"] for r in regions)
    others = []
    for code, spec in REGIONS.items():
        if spec.forecast:
            continue
        s = fetch_cases(db, code).dropna()
        info = quality["regions"][code]
        others.append(
            {
                "region": code,
                "name": spec.name,
                "last_reported_week": s.index[-1] if len(s) else None,
                "last_reported_cases": float(s.iloc[-1]) if len(s) else None,
                "weeks_reported": info["weeks_reported"],
                "weeks_in_run": info["weeks_in_run"],
                "population": spec.population,
                "last_season": _last_season(_cases(db, code), last, evaluation["carry_over"]),
            }
        )
    week_end = date.fromisoformat(last) + timedelta(days=6)
    return {
        "latest_week": last,
        "days_since_week_end": (datetime.now(UTC).date() - week_end).days,
        "interval": rf.INTERVAL,
        "warning_window_weeks": rf.WARNING_WINDOW,
        "alert_chance": rf.ALERT_CHANCE,
        "level_percentiles": dict(rf.LEVEL_PERCENTILES),
        "level_minimum": rf.MIN_LIMITS,
        "model": evaluation["models"][evaluation["selected"]],
        "regions": regions,
        "reference": others,
    }


@router.get("/series")
def series(db: DbDep, region: str = Query()) -> dict[str, Any]:
    """Weekly reported cases and observed weather of one region."""
    _check_region(region)
    cases = _cases(db, region)
    weeks = [_week(t) for t in range(len(cases))]
    observed = _weather_frame(db, region).reindex(weeks)
    return {
        "region": region,
        "name": REGIONS[region].name,
        "population": REGIONS[region].population,
        "weeks": weeks,
        "cases": [_number(v, 0) for v in cases],
        "temperature": [_number(v) for v in observed["temperature"]],
        "rainfall": [_number(v) for v in observed["rainfall"]],
        "humidity": [_number(v) for v in observed["humidity"]],
    }


@router.post("/forecast")
def run_forecast(body: RegionalForecastRequest, db: DbDep) -> dict[str, Any]:
    """Fit the model on data up to the origin week and forecast the weeks after it."""
    _check_region(body.region, forecast=True)
    cases = _cases(db, body.region)
    t = None
    if body.origin is not None:
        t, off = divmod((body.origin - START).days, 7)
        first, last = rf.MIN_TRAIN_WEEKS, len(cases) - 1
        if off or not first <= t <= last:
            raise ProblemDetailError(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                title="Invalid Origin",
                detail=f"The origin must be a Monday from {_week(first)} to {_week(last)}.",
            )
    result = _describe(db, body.region, t)
    result["forecast"] = result["forecast"][: body.horizon_weeks]
    origin = (date.fromisoformat(result["origin"]) - START).days // 7
    first = max(0, origin - 51)
    result["recent"] = [
        {"week_start": _week(k), "cases": _number(cases[k], 0)} for k in range(first, origin + 1)
    ]
    result["training_weeks"] = origin + 1
    return result


@router.get("/evaluation")
def evaluation(region: str = Query()) -> dict[str, Any]:
    """Back-test scores, range coverage and warning record of one region."""
    _check_region(region, forecast=True)
    stored = _stored("evaluation.json")
    result = {k: v for k, v in stored.items() if k != "regions"}
    result["region"] = region
    result.update({k: v for k, v in stored["regions"][region].items() if k != "paths"})
    check = OUT_DIR / "host_vector_check.json"
    result["host_vector"] = _stored(check.name).get(region) if check.exists() else None
    return result


@router.get("/districts")
def districts(region: str = Query(), week: date | None = None) -> dict[str, Any]:
    """District counts for one of the weeks in which the bulletin lists them."""
    _check_region(region)
    df = pd.read_csv(OUT_DIR / "districts.csv")
    df = df[df["province"] == REGIONS[region].province]
    weeks = sorted(df["week_start"].unique())
    if not weeks:
        return {"region": region, "weeks": [], "week": None, "districts": [], "karachi": None}
    chosen = weeks[-1] if week is None else week.isoformat()
    if chosen not in weeks:
        raise ProblemDetailError(
            status_code=status.HTTP_404_NOT_FOUND,
            title="No District Table",
            detail=f"The bulletin for {chosen} does not list dengue by district.",
        )
    rows = df[df["week_start"] == chosen].sort_values("cases", ascending=False)
    karachi = rows[rows["district"].str.startswith("Karachi")]["cases"].dropna()
    return {
        "region": region,
        "weeks": weeks,
        "week": chosen,
        "districts": [
            {
                "name": r.district,
                "shape": DISTRICT_SHAPES.get(r.district, r.district),
                "cases": _number(r.cases, 0),
            }
            for r in rows.itertuples(index=False)
        ],
        "karachi": None
        if karachi.empty
        else {"cases": float(karachi.sum()), "population": KARACHI_POPULATION},
    }


def _weather_frame(db: Session, code: str) -> pd.DataFrame:
    rows = db.execute(
        select(WeatherHistory)
        .join(Region)
        .where(Region.code == code)
        .order_by(WeatherHistory.week_start)
    ).scalars().all()
    return pd.DataFrame(
        {
            "temperature": [r.avg_temp for r in rows],
            "rainfall": [r.rainfall for r in rows],
            "humidity": [r.humidity for r in rows],
        },
        index=[r.week_start.isoformat() for r in rows],
        dtype=float,
    )


@lru_cache(maxsize=1)
def _suitability_scale() -> tuple[float, float]:
    """Largest temperature effect on transmission and the temperature where it occurs."""
    params = load_model_parameters()
    grid = np.arange(10.0, 40.01, 0.1)
    values = [r0_squared(float(c), params)[0] for c in grid]
    best = int(np.argmax(values))
    return float(values[best]), float(grid[best])


def _suitability(temp_c: float | None) -> int | None:
    """Modelled transmission at this temperature as a percentage of its maximum."""
    if temp_c is None or not np.isfinite(temp_c):
        return None
    top, _ = _suitability_scale()
    return round(100.0 * r0_squared(float(temp_c), load_model_parameters())[0] / top)


@router.get("/environment")
def environment(db: DbDep, region: str = Query()) -> dict[str, Any]:
    """Observed weather, long-run normals, the 16-day forecast and temperature suitability."""
    _check_region(region)
    df = _weather_frame(db, region)
    if df.empty:
        raise ProblemDetailError(
            status_code=status.HTTP_409_CONFLICT,
            title="Database Not Loaded",
            detail="No regional weather found in the database; run load-data first.",
        )
    iso = pd.to_datetime(df.index.to_series()).dt.isocalendar()
    week = iso["week"].clip(upper=52).astype(int)
    base = df[(iso["year"] >= NORMAL_YEARS[0]) & (iso["year"] <= NORMAL_YEARS[1])]
    normal = base.groupby(week.loc[base.index]).mean()
    recent = df.tail(52)

    def row(day: str, observed: pd.Series) -> dict[str, Any]:
        usual = normal.loc[week[day]]
        return {
            "week_start": day,
            **{k: _number(observed[k]) for k in ("temperature", "rainfall", "humidity")},
            **{f"{k}_normal": _number(usual[k]) for k in ("temperature", "rainfall", "humidity")},
            "suitability": _suitability(observed["temperature"]),
        }

    live = weather_forecast(region)
    live = {
        **live,
        "days": [
            {
                "date": d["date"],
                "temperature": d["temperature_2m_mean"],
                "temperature_min": d["temperature_2m_min"],
                "temperature_max": d["temperature_2m_max"],
                "rainfall": d["precipitation_sum"],
                "humidity": d["relative_humidity_2m_mean"],
                "suitability": _suitability(d["temperature_2m_mean"]),
            }
            for d in live["days"]
        ],
    }
    scores = None
    if REGIONS[region].forecast:
        val = _stored("evaluation.json")["regions"][region]["all"]
        scores = {
            g: {m: round(val[g][m]["log_skill"], 3) for m in ("seasonal_growth", "with_weather")}
            for g in val
        }
    return {
        "region": region,
        "name": REGIONS[region].name,
        "places": [WEATHER_POINTS[c].name for c in REGIONS[region].weather],
        "normal_years": list(NORMAL_YEARS),
        "observed": [row(str(day), r) for day, r in recent.iterrows()],
        "normals": [
            {"week": int(str(w)), **{k: _number(v) for k, v in r.items()}}
            for w, r in normal.iterrows()
        ],
        "forecast": live,
        "best_temperature": round(_suitability_scale()[1], 1),
        "weather_test": scores,
    }


@router.get("/quality")
def quality() -> dict[str, Any]:
    """Coverage and checks of the regional data set."""
    return _stored("quality.json")
