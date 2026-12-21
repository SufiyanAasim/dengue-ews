"""Idempotent loaders for data_sources, regions, dengue_cases, and weather_data."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from dengue_ews.data.manifest import REPO_ROOT
from dengue_ews.db.models import DataSource, DengueCase, Region, WeatherData, WeatherHistory

DEFAULT_MANIFEST_PATH = REPO_ROOT / "data" / "raw" / "MANIFEST.json"
DEFAULT_STUDY_CONFIG_PATH = REPO_ROOT / "data" / "processed" / "study_config.json"
DEFAULT_WEEKLY_CSV_PATH = REPO_ROOT / "data" / "processed" / "weekly_pakistan_national.csv"
DEFAULT_WEATHER_HISTORY_CSV_PATH = REPO_ROOT / "data" / "processed" / "weekly_weather_karachi.csv"


def _parse_iso_dt(val: str) -> datetime:
    return datetime.fromisoformat(val.replace("Z", "+00:00"))


def load_data_sources_and_region(
    session: Session,
    *,
    manifest_path: Path = DEFAULT_MANIFEST_PATH,
    study_config_path: Path = DEFAULT_STUDY_CONFIG_PATH,
    region_code: str = "pakistan_national",
) -> tuple[Region, list[str]]:
    """Idempotently upsert provenance records into data_sources and the study region."""
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    study_cfg = json.loads(study_config_path.read_text(encoding="utf-8"))

    # Manifest may be a dict with 'files' list or a list of dicts
    entries: list[dict[str, Any]] = (
        manifest["files"] if isinstance(manifest, dict) and "files" in manifest else manifest
    )

    source_ids: list[str] = []
    # Also register logical source_ids used by canonical weekly table
    logical_map: dict[str, dict[str, Any]] = {}
    for entry in entries:
        src_name = str(entry.get("source", entry.get("id", "unknown")))
        path_str = str(entry.get("path", ""))
        if "opendengue" in path_str.lower() or "opendengue" in src_name.lower():
            logical_id = "opendengue_v1_4"
        elif src_name == "nasa_power_regional":
            logical_id = src_name
        elif "nasa_power" in path_str.lower() or "nasa" in src_name.lower():
            logical_id = "nasa_power_karachi"
        else:
            logical_id = Path(path_str).stem[:64] if path_str else src_name[:64]

        if logical_id not in logical_map:
            logical_map[logical_id] = {
                "id": logical_id,
                "name": str(entry.get("name", src_name)),
                "url": str(entry["url"]),
                "licence": str(entry.get("licence", entry.get("license", "Unknown"))),
                "retrieved_at": _parse_iso_dt(str(entry["retrieved_at"])),
                "sha256": str(entry["sha256"]),
            }

    for src_id, row in logical_map.items():
        stmt = pg_insert(DataSource).values(**row)
        stmt = stmt.on_conflict_do_update(
            index_elements=["id"],
            set_={
                "name": stmt.excluded.name,
                "url": stmt.excluded.url,
                "licence": stmt.excluded.licence,
                "retrieved_at": stmt.excluded.retrieved_at,
                "sha256": stmt.excluded.sha256,
            },
        )
        session.execute(stmt)
        source_ids.append(src_id)

    reg_stmt = pg_insert(Region).values(
        code=region_code,
        name=str(study_cfg["region"]),
        admin_level=str(study_cfg["admin_level"]),
        weather_proxy=str(study_cfg["weather_proxy"]),
        limitation_statement=str(study_cfg["limitation_statement"]),
    )
    reg_stmt = reg_stmt.on_conflict_do_update(
        index_elements=["code"],
        set_={
            "name": reg_stmt.excluded.name,
            "admin_level": reg_stmt.excluded.admin_level,
            "weather_proxy": reg_stmt.excluded.weather_proxy,
            "limitation_statement": reg_stmt.excluded.limitation_statement,
        },
    )
    session.execute(reg_stmt)
    session.flush()

    region = session.execute(select(Region).where(Region.code == region_code)).scalar_one()
    return region, source_ids


def load_processed_weekly_data(
    session: Session,
    *,
    csv_path: Path = DEFAULT_WEEKLY_CSV_PATH,
    manifest_path: Path = DEFAULT_MANIFEST_PATH,
    study_config_path: Path = DEFAULT_STUDY_CONFIG_PATH,
    region_code: str = "pakistan_national",
) -> dict[str, int]:
    """Idempotently load canonical weekly cases and weather into PostgreSQL."""
    region, source_ids = load_data_sources_and_region(
        session,
        manifest_path=manifest_path,
        study_config_path=study_config_path,
        region_code=region_code,
    )
    df = pd.read_csv(csv_path)
    df["week_start"] = pd.to_datetime(df["week_start"]).dt.date

    # Ensure any source_id referenced in CSV exists in data_sources
    existing_sources = set(session.execute(select(DataSource.id)).scalars().all())
    fallback_src = source_ids[0] if source_ids else next(iter(existing_sources))

    case_rows: list[dict[str, Any]] = []
    weather_rows: list[dict[str, Any]] = []
    for _, r in df.iterrows():
        c_src = str(r["case_source_id"]) if pd.notna(r["case_source_id"]) else fallback_src
        if c_src not in existing_sources:
            c_src = "opendengue_v1_4" if "opendengue_v1_4" in existing_sources else fallback_src

        w_src = str(r["weather_source_id"]) if pd.notna(r["weather_source_id"]) else fallback_src
        if w_src not in existing_sources:
            w_src = (
                "nasa_power_karachi"
                if "nasa_power_karachi" in existing_sources
                else fallback_src
            )

        cases_val = None if pd.isna(r["cases"]) else float(r["cases"])
        case_rows.append(
            {
                "region_id": region.id,
                "week_start": r["week_start"],
                "reported_cases": cases_val,
                "is_interpolated": bool(r["cases_is_interpolated"]),
                "case_definition": str(r["case_definition"]),
                "source_id": c_src,
            }
        )
        weather_rows.append(
            {
                "region_id": region.id,
                "week_start": r["week_start"],
                "avg_temp": float(r["avg_temp"]),
                "rainfall": float(r["rainfall"]),
                "humidity": float(r["humidity"]),
                "is_interpolated": bool(r["weather_is_interpolated"]),
                "source_id": w_src,
            }
        )

    if case_rows:
        c_stmt = pg_insert(DengueCase).values(case_rows)
        c_stmt = c_stmt.on_conflict_do_update(
            constraint="uq_dengue_cases_region_week",
            set_={
                "reported_cases": c_stmt.excluded.reported_cases,
                "is_interpolated": c_stmt.excluded.is_interpolated,
                "case_definition": c_stmt.excluded.case_definition,
                "source_id": c_stmt.excluded.source_id,
            },
        )
        session.execute(c_stmt)

    if weather_rows:
        w_stmt = pg_insert(WeatherData).values(weather_rows)
        w_stmt = w_stmt.on_conflict_do_update(
            constraint="uq_weather_data_region_week",
            set_={
                "avg_temp": w_stmt.excluded.avg_temp,
                "rainfall": w_stmt.excluded.rainfall,
                "humidity": w_stmt.excluded.humidity,
                "is_interpolated": w_stmt.excluded.is_interpolated,
                "source_id": w_stmt.excluded.source_id,
            },
        )
        session.execute(w_stmt)

    return {
        "region_id": region.id,
        "cases_upserted": len(case_rows),
        "weather_upserted": len(weather_rows),
    }


def fetch_weekly_dataframe(
    session: Session,
    *,
    region_code: str = "pakistan_national",
) -> pd.DataFrame:
    """Load canonical weekly DataFrame from PostgreSQL dengue_cases + weather_data."""
    region = session.execute(select(Region).where(Region.code == region_code)).scalar_one_or_none()
    if region is None:
        return pd.DataFrame()

    cases = session.execute(
        select(DengueCase)
        .where(DengueCase.region_id == region.id)
        .order_by(DengueCase.week_start)
    ).scalars().all()
    weather = session.execute(
        select(WeatherData)
        .where(WeatherData.region_id == region.id)
        .order_by(WeatherData.week_start)
    ).scalars().all()

    w_map = {w.week_start: w for w in weather}
    rows: list[dict[str, Any]] = []
    for c in cases:
        w = w_map.get(c.week_start)
        if w is None:
            continue
        rows.append(
            {
                "week_start": str(c.week_start),
                "cases": c.reported_cases,
                "cases_is_interpolated": c.is_interpolated,
                "case_definition": c.case_definition,
                "case_source_id": c.source_id,
                "avg_temp": w.avg_temp,
                "rainfall": w.rainfall,
                "humidity": w.humidity,
                "weather_is_interpolated": w.is_interpolated,
                "weather_source_id": w.source_id,
            }
        )
    return pd.DataFrame(rows)


def load_weather_history(
    session: Session,
    *,
    csv_path: Path = DEFAULT_WEATHER_HISTORY_CSV_PATH,
    region_code: str = "pakistan_national",
    source_id: str = "nasa_power_karachi",
) -> int:
    """Idempotently upsert the long-run weekly weather record into weather_history."""
    region = session.execute(select(Region).where(Region.code == region_code)).scalar_one()
    df = pd.read_csv(csv_path)
    rows = [
        {
            "region_id": region.id,
            "week_start": pd.to_datetime(r.week_start).date(),
            "avg_temp": float(r.avg_temp),
            "rainfall": float(r.rainfall),
            "humidity": float(r.humidity),
            "source_id": source_id,
        }
        for r in df.itertuples(index=False)
    ]
    for start in range(0, len(rows), 1000):
        stmt = pg_insert(WeatherHistory).values(rows[start : start + 1000])
        stmt = stmt.on_conflict_do_update(
            constraint="uq_weather_history_region_week",
            set_={
                "avg_temp": stmt.excluded.avg_temp,
                "rainfall": stmt.excluded.rainfall,
                "humidity": stmt.excluded.humidity,
                "source_id": stmt.excluded.source_id,
            },
        )
        session.execute(stmt)
    return len(rows)


def fetch_weather_history(
    session: Session,
    *,
    region_code: str = "pakistan_national",
) -> pd.DataFrame | None:
    """Return the long-run weekly weather record, or None when it has not been loaded."""
    region = session.execute(select(Region).where(Region.code == region_code)).scalar_one_or_none()
    if region is None:
        return None
    recs = session.execute(
        select(WeatherHistory)
        .where(WeatherHistory.region_id == region.id)
        .order_by(WeatherHistory.week_start)
    ).scalars().all()
    if not recs:
        return None
    return pd.DataFrame(
        {
            "week_start": [str(r.week_start) for r in recs],
            "avg_temp": [r.avg_temp for r in recs],
            "rainfall": [r.rainfall for r in recs],
            "humidity": [r.humidity for r in recs],
        }
    )
