"""Load and read the regional data set (NIH bulletins and regional weather)."""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path
from typing import Any

import pandas as pd
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from dengue_ews.data.regional import OUT_DIR
from dengue_ews.data.regions import REGIONS, WEATHER_POINTS
from dengue_ews.db.models import DengueCase, Region, WeatherHistory

CASE_SOURCE = "nih_idsr"
WEATHER_SOURCE = "nasa_power_regional"
CASE_DEFINITION = "Suspected"


def _upsert(
    session: Session, model: Any, rows: list[dict[str, Any]], constraint: str, fields: Iterable[str]
) -> None:
    for i in range(0, len(rows), 1000):
        stmt = pg_insert(model).values(rows[i : i + 1000])
        stmt = stmt.on_conflict_do_update(
            constraint=constraint, set_={f: stmt.excluded[f] for f in fields}
        )
        session.execute(stmt)


def load_regional_data(session: Session, directory: Path = OUT_DIR) -> dict[str, int]:
    """Idempotently load regions, weekly cases and weekly weather. Needs data_sources rows."""
    for spec in REGIONS.values():
        places = " and ".join(WEATHER_POINTS[c].name for c in spec.weather)
        stmt = pg_insert(Region).values(
            code=spec.code,
            name=spec.name,
            admin_level="Admin1",
            weather_proxy=f"NASA POWER daily weather at {places}",
            limitation_statement=(
                "Suspected cases reported by health facilities to NIH, not confirmed infections."
            ),
        )
        fields = ("name", "admin_level", "weather_proxy", "limitation_statement")
        session.execute(
            stmt.on_conflict_do_update(
                index_elements=["code"], set_={f: stmt.excluded[f] for f in fields}
            )
        )
    session.flush()
    ids = {
        r.code: r.id
        for r in session.execute(select(Region).where(Region.code.in_(REGIONS))).scalars()
    }
    cases = pd.read_csv(directory / "cases.csv", parse_dates=["week_start"])
    case_rows = [
        {
            "region_id": ids[r.region],
            "week_start": r.week_start.date(),
            "reported_cases": None if pd.isna(r.cases) else float(r.cases),
            "is_interpolated": False,
            "case_definition": CASE_DEFINITION,
            "source_id": CASE_SOURCE,
        }
        for r in cases.itertuples(index=False)
    ]
    _upsert(
        session,
        DengueCase,
        case_rows,
        "uq_dengue_cases_region_week",
        ("reported_cases", "is_interpolated", "case_definition", "source_id"),
    )
    weather = pd.read_csv(directory / "weather.csv", parse_dates=["week_start"])
    weather_rows = [
        {
            "region_id": ids[r.region],
            "week_start": r.week_start.date(),
            "avg_temp": r.temp_mean,
            "rainfall": r.rainfall,
            "humidity": r.humidity,
            "source_id": WEATHER_SOURCE,
        }
        for r in weather.itertuples(index=False)
    ]
    _upsert(
        session,
        WeatherHistory,
        weather_rows,
        "uq_weather_history_region_week",
        ("avg_temp", "rainfall", "humidity", "source_id"),
    )
    return {"regional_cases": len(case_rows), "regional_weather": len(weather_rows)}


def fetch_cases(session: Session, region: str) -> pd.Series:
    """Weekly counts of a region indexed by ISO date; NaN where the region did not report."""
    rows = session.execute(
        select(DengueCase.week_start, DengueCase.reported_cases)
        .join(Region)
        .where(Region.code == region)
        .order_by(DengueCase.week_start)
    ).all()
    return pd.Series(
        [r.reported_cases for r in rows],
        index=[r.week_start.isoformat() for r in rows],
        dtype=float,
    )
