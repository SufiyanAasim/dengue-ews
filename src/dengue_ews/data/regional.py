"""Build the regional weekly data set (NIH bulletins + NASA POWER weather).

Run with ``python -m dengue_ews.data.regional``. Outputs in data/processed/regional/:

* ``cases.csv``      suspected dengue cases per region and week, as printed by NIH
* ``districts.csv``  district counts, only for weeks in which the bulletin lists them
* ``lab_sindh.csv``  dengue tests done and positive in Sindh
* ``weather.csv``    weekly weather per region since 2010
* ``integrated.csv`` cases, incidence and weather in one row per region and week
* ``quality.json``   coverage, gaps and checksum results

Nothing is filled in: a week without a bulletin, or in which a region did not report, stays
missing.
"""

from __future__ import annotations

import csv
import json
import zipfile
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd

from dengue_ews.data.manifest import RAW_DIR, REPO_ROOT
from dengue_ews.data.nih_weekly import Bulletin, read_bulletin
from dengue_ews.data.regions import REGIONS, WEATHER_POINTS

INDEX_PATH = REPO_ROOT / "data" / "interim" / "nih_idsr_index.csv"
OUT_DIR = REPO_ROOT / "data" / "processed" / "regional"
SERIES_START = "2023-05-29"  # first week of the unbroken run of bulletins
WEATHER_COLUMNS = ("temp_mean", "temp_min", "temp_max", "rainfall", "humidity", "wind")
MIN_VALID_DAYS = 6
DISTRICT_ALIASES = {"Karachi Kemari": "Karachi Keamari", "SWU": "South Waziristan (Upper)"}


def _read_one(row: dict[str, str]) -> Bulletin | None:
    path = RAW_DIR / "nih_idsr" / row["file"]
    if not path.exists():
        return None
    return read_bulletin(path, year=int(row["year"]), epi_week=int(row["epi_week"]))


def read_all_bulletins(index_path: Path = INDEX_PATH) -> list[Bulletin]:
    """Extract every downloaded bulletin, oldest first."""
    with index_path.open(encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    with ProcessPoolExecutor(max_workers=8) as pool:
        found = [b for b in pool.map(_read_one, rows, chunksize=8) if b is not None]
    return sorted(found, key=lambda b: (b.year, b.epi_week))


def week_start(year: int, epi_week: int) -> str:
    """Monday of the bulletin's week. NIH weeks run Monday to Sunday, like ISO weeks."""
    return date.fromisocalendar(year, epi_week, 1).isoformat()


def build_cases(bulletins: list[Bulletin]) -> pd.DataFrame:
    """One row per region and bulletin; ``cases`` is empty when the region did not report."""
    rows: list[dict[str, Any]] = []
    for b in bulletins:
        if not b.provinces:
            continue
        reported = sum(v for v in b.provinces.values() if v is not None)
        for spec in REGIONS.values():
            value = b.provinces.get(spec.province)
            if spec.code == "punjab" and value == 0:
                value = None  # printed between unreported weeks; reported weeks run to hundreds
            rows.append(
                {
                    "region": spec.code,
                    "week_start": week_start(b.year, b.epi_week),
                    "cases": value,
                    "checksum_ok": reported == b.province_total,
                    "source_file": b.file,
                }
            )
    out = pd.DataFrame(rows)
    out["cases"] = out["cases"].astype("Int64")
    if out.duplicated(["region", "week_start"]).any():
        raise ValueError("Two bulletins cover the same week")
    return out.sort_values(["region", "week_start"]).reset_index(drop=True)


def build_districts(bulletins: list[Bulletin]) -> pd.DataFrame:
    """District counts for the weeks in which dengue is among the listed diseases."""
    rows = [
        {
            "province": province,
            "district": DISTRICT_ALIASES.get(district, district),
            "week_start": week_start(b.year, b.epi_week),
            "cases": cases,
            "source_file": b.file,
        }
        for b in bulletins
        for province, districts in b.districts.items()
        for district, cases in districts.items()
    ]
    out = pd.DataFrame(rows)
    return out.sort_values(["province", "week_start", "district"]).reset_index(drop=True)


def build_lab(bulletins: list[Bulletin]) -> pd.DataFrame:
    """Dengue tests and positives reported by laboratories in Sindh."""
    rows = [
        {
            "week_start": week_start(b.year, b.epi_week),
            "tests": b.lab_sindh[0],
            "positives": b.lab_sindh[1],
            "source_file": b.file,
        }
        for b in bulletins
        if b.lab_sindh is not None
    ]
    return pd.DataFrame(rows)


def latest_weather_file(point: str) -> Path:
    """Newest download for a weather point (the end date is in the file name)."""
    files = sorted((RAW_DIR / "nasa_power_regional").glob(f"{point}_daily_*.csv"))
    if not files:
        raise FileNotFoundError(
            f"No weather file for {point}; run scripts/download_regional_weather.py"
        )
    return files[-1]


def weekly_weather(point: str) -> pd.DataFrame:
    """Weekly means (rainfall: totals) for one point; weeks with under 6 valid days are missing."""
    path = latest_weather_file(point)
    text = path.read_text(encoding="utf-8").splitlines()
    header = next(i for i, ln in enumerate(text) if ln.startswith("YEAR,"))
    df = pd.read_csv(path, skiprows=header, na_values=[-999.0, -999])
    day = pd.to_datetime(df["YEAR"].astype(str), format="%Y") + pd.to_timedelta(
        df["DOY"] - 1, unit="D"
    )
    df["week_start"] = (day - pd.to_timedelta(day.dt.weekday, unit="D")).dt.strftime("%Y-%m-%d")
    raw = ["T2M", "T2M_MIN", "T2M_MAX", "PRECTOTCORR", "RH2M", "WS2M"]
    grouped = df.groupby("week_start")[raw]
    out = grouped.mean()
    out["PRECTOTCORR"] = grouped.sum(min_count=1)["PRECTOTCORR"]
    out = out.where(grouped.count() >= MIN_VALID_DAYS)
    out.columns = pd.Index(WEATHER_COLUMNS)
    return out


def build_weather() -> pd.DataFrame:
    """Weekly weather per region: the mean over the region's weather points."""
    points = {code: weekly_weather(code) for code in WEATHER_POINTS}
    parts = []
    for spec in REGIONS.values():
        mean = sum((points[c] for c in spec.weather[1:]), points[spec.weather[0]]) / len(
            spec.weather
        )
        mean = mean.dropna().round(3).reset_index()
        mean.insert(0, "region", spec.code)
        parts.append(mean)
    return pd.concat(parts, ignore_index=True)


def build_integrated(cases: pd.DataFrame, weather: pd.DataFrame) -> pd.DataFrame:
    """Join cases and weather on region and week, and add cases per 100,000 people."""
    out = cases.drop(columns=["source_file"]).merge(
        weather, on=["region", "week_start"], how="left", validate="one_to_one"
    )
    population = out["region"].map({c: s.population for c, s in REGIONS.items()})
    out.insert(3, "cases_per_100k", (out["cases"].astype(float) / population * 1e5).round(4))
    iso = pd.to_datetime(out["week_start"]).dt.isocalendar()
    out.insert(2, "iso_year", iso["year"].astype(int))
    out.insert(3, "iso_week", iso["week"].astype(int))
    return out


def opendengue_check(cases: pd.DataFrame) -> dict[str, Any] | None:
    """Compare monthly sums of all listed regions with the national months in OpenDengue."""
    files = sorted((RAW_DIR / "opendengue").glob("*.zip"))
    for path in files:
        with zipfile.ZipFile(path) as zf:
            name = next(n for n in zf.namelist() if n.endswith(".csv"))
            od = pd.read_csv(zf.open(name), low_memory=False)
        if "adm_0_name" not in od.columns:
            continue
        od = od[
            (od["adm_0_name"].astype(str).str.upper() == "PAKISTAN")
            & (od["S_res"] == "Admin0")
            & (od["T_res"] == "Month")
            & (od["calendar_start_date"] >= "2023-06")
        ]
        if od.empty:
            continue
        theirs = od.groupby(od["calendar_start_date"].str[:7])["dengue_total"].sum()
        ours = cases.groupby(cases["week_start"].str[:7])["cases"].sum().astype(float)
        both = pd.DataFrame({"nih": ours, "opendengue": theirs}).dropna()
        return {
            "months": len(both),
            "nih_total": int(both["nih"].sum()),
            "opendengue_total": int(both["opendengue"].sum()),
            "monthly_correlation": round(float(both["nih"].corr(both["opendengue"])), 3),
        }
    return None


def quality_report(
    bulletins: list[Bulletin], cases: pd.DataFrame, districts: pd.DataFrame, lab: pd.DataFrame
) -> dict[str, Any]:
    """Coverage and checksum results for the data-quality page and document."""
    calendar = pd.date_range(SERIES_START, cases["week_start"].max(), freq="7D")
    regions = {}
    for code in REGIONS:
        run = cases[(cases["region"] == code) & (cases["week_start"] >= SERIES_START)]
        have = run.dropna(subset=["cases"])
        regions[code] = {
            "weeks_in_run": len(calendar),
            "weeks_reported": len(have),
            "weeks_missing": len(calendar) - len(have),
            "total_cases": int(have["cases"].sum()),
            "max_cases": int(have["cases"].max()) if len(have) else None,
            "max_week": str(have.loc[have["cases"].idxmax(), "week_start"]) if len(have) else None,
        }
    with_table = [b for b in bulletins if b.provinces]
    return {
        "bulletins_read": len(bulletins),
        "bulletins_with_dengue_row": len(with_table),
        "first_week": str(cases["week_start"].min()),
        "unbroken_run_start": SERIES_START,
        "last_week": str(cases["week_start"].max()),
        "weeks_without_dengue_row": [
            week_start(b.year, b.epi_week) for b in bulletins if not b.provinces
        ],
        "checksum_mismatches": [
            {"week_start": week_start(b.year, b.epi_week), "file": b.file, "detail": b.problems}
            for b in with_table
            if b.problems
        ],
        "punjab_zero_weeks_treated_as_missing": [
            week_start(b.year, b.epi_week) for b in with_table if b.provinces.get("Punjab") == 0
        ],
        "opendengue_check": opendengue_check(cases),
        "district_weeks": {
            str(p): int(g["week_start"].nunique()) for p, g in districts.groupby("province")
        },
        "karachi_weeks": sorted(
            districts.loc[districts["district"].str.startswith("Karachi"), "week_start"].unique()
        ),
        "lab_weeks": len(lab),
        "regions": regions,
        "case_definition": "Suspected cases reported to NIH IDSR; not laboratory confirmed",
    }


def main() -> None:
    bulletins = read_all_bulletins()
    cases = build_cases(bulletins)
    districts = build_districts(bulletins)
    lab = build_lab(bulletins)
    weather = build_weather()
    integrated = build_integrated(cases, weather)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for name, frame in (
        ("cases", cases),
        ("districts", districts),
        ("lab_sindh", lab),
        ("weather", weather),
        ("integrated", integrated),
    ):
        frame.to_csv(OUT_DIR / f"{name}.csv", index=False, lineterminator="\n")
    report = quality_report(bulletins, cases, districts, lab)
    (OUT_DIR / "quality.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    print(json.dumps({k: v for k, v in report.items() if k != "karachi_weeks"}, indent=1))


if __name__ == "__main__":
    main()
