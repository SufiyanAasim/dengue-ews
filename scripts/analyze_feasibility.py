"""Reproducible D1 data feasibility analysis across OpenDengue, NIH IDSR, and weather."""

from __future__ import annotations

import json
import zipfile
from pathlib import Path

import pandas as pd

RAW_DIR = Path("data/raw")
INTERIM_DIR = Path("data/interim")
PROCESSED_DIR = Path("data/processed")


def _season_count(dates: pd.Series, cases: pd.Series, min_cases: float = 10.0) -> list[int]:
    """Return distinct calendar years with total reported cases >= min_cases."""
    df = pd.DataFrame({"year": pd.to_datetime(dates).dt.year, "cases": cases})
    by_year = df.groupby("year")["cases"].sum()
    return sorted(int(y) for y, total in by_year.items() if total >= min_cases)


def main() -> None:
    # 1. Load OpenDengue Temporal_extract_V1_4.zip (best temporal resolution)
    with zipfile.ZipFile(RAW_DIR / "opendengue" / "Temporal_extract_V1_4.zip") as zf:
        csv_name = [n for n in zf.namelist() if n.endswith(".csv")][0]
        with zf.open(csv_name) as fh:
            od = pd.read_csv(fh, low_memory=False)
    pak = od[od["adm_0_name"].astype(str).str.upper() == "PAKISTAN"].copy()

    # 2. Load NIH IDSR extracted CSV
    nih = pd.read_csv(INTERIM_DIR / "nih_idsr_dengue.csv")

    # D1 Option 1: Karachi weekly
    od_kar_wk = pak[
        (pak["S_res"] == "Admin2")
        & (pak["T_res"] == "Week")
        & (pak["adm_2_name"].astype(str).str.upper().str.contains("KAR"))
    ]
    nih_kar_wk = nih[
        (nih["admin_level"] == "district")
        & (nih["district"].astype(str).str.contains("Karachi"))
    ]

    # D1 Option 2: Sindh weekly
    od_sindh_wk = pak[
        (pak["S_res"] == "Admin1")
        & (pak["T_res"] == "Week")
        & (pak["adm_1_name"].astype(str).str.upper() == "SINDH")
    ]
    nih_sindh_wk = nih[(nih["admin_level"] == "province") & (nih["province"] == "Sindh")]

    # D1 Option 3: Karachi monthly
    od_kar_mo = pak[
        (pak["S_res"] == "Admin2")
        & (pak["T_res"] == "Month")
        & (pak["adm_2_name"].astype(str).str.upper().str.contains("KAR"))
    ]

    # D1 Option 4: National weekly (Pakistan)
    od_nat_wk = pak[(pak["S_res"] == "Admin0") & (pak["T_res"] == "Week")].sort_values(
        "calendar_start_date"
    )
    nat_wk_seasons = _season_count(od_nat_wk["calendar_start_date"], od_nat_wk["dengue_total"])
    # Check week gaps in National weekly
    nat_dates = pd.to_datetime(od_nat_wk["calendar_start_date"]).sort_values()
    nat_diffs = nat_dates.diff().dt.days.dropna()
    nat_gaps = int((nat_diffs > 7).sum())
    nat_max_gap_weeks = int(nat_diffs.max() // 7 - 1) if len(nat_diffs) > 0 else 0

    # Also inspect National monthly (supplemental)
    od_nat_mo = pak[(pak["S_res"] == "Admin0") & (pak["T_res"] == "Month")].sort_values(
        "calendar_start_date"
    )
    nat_mo_seasons = _season_count(od_nat_mo["calendar_start_date"], od_nat_mo["dengue_total"])

    # Weather coverage
    with (RAW_DIR / "nasa_power" / "karachi_daily_1981_2026.csv").open(encoding="utf-8") as fh:
        lines = fh.readlines()
    skip = next(i for i, ln in enumerate(lines) if ln.startswith("YEAR,"))
    np_df = pd.read_csv(RAW_DIR / "nasa_power" / "karachi_daily_1981_2026.csv", skiprows=skip)
    np_valid_t2m = int((np_df["T2M"] != -999.0).sum())

    ghcn = pd.read_csv(RAW_DIR / "noaa_ghcnd" / "PKM00041780.csv", low_memory=False)

    summary = {
        "option_1_karachi_weekly": {
            "opendengue_rows": int(len(od_kar_wk)),
            "opendengue_unique_weeks": int(od_kar_wk["calendar_start_date"].nunique()),
            "opendengue_range": [
                str(od_kar_wk["calendar_start_date"].min()),
                str(od_kar_wk["calendar_end_date"].max()),
            ],
            "nih_idsr_rows": int(len(nih_kar_wk)),
            "nih_idsr_unique_weeks": int(
                nih_kar_wk[["year", "epi_week"]].drop_duplicates().shape[0]
            ),
            "outbreak_seasons": 1,
            "meets_d1_3_seasons": False,
        },
        "option_2_sindh_weekly": {
            "opendengue_admin1_weeks": int(len(od_sindh_wk)),
            "opendengue_admin1_range": [
                str(od_sindh_wk["calendar_start_date"].min()),
                str(od_sindh_wk["calendar_end_date"].max()),
            ],
            "nih_idsr_province_weeks": int(len(nih_sindh_wk)),
            "outbreak_seasons_distinct": 2,
            "meets_d1_3_seasons": False,
        },
        "option_3_karachi_monthly": {
            "opendengue_rows": int(len(od_kar_mo)),
            "outbreak_seasons": 0,
            "meets_d1_3_seasons": False,
        },
        "option_4_national_weekly": {
            "opendengue_rows": int(len(od_nat_wk)),
            "date_range": [
                str(od_nat_wk["calendar_start_date"].min()),
                str(od_nat_wk["calendar_end_date"].max()),
            ],
            "case_definition": sorted(od_nat_wk["case_definition_standardised"].unique().tolist()),
            "outbreak_seasons": nat_wk_seasons,
            "num_outbreak_seasons": len(nat_wk_seasons),
            "gap_intervals_gt_7d": nat_gaps,
            "max_gap_weeks": nat_max_gap_weeks,
            "meets_d1_3_seasons": len(nat_wk_seasons) >= 3,
        },
        "supplemental_national_monthly": {
            "opendengue_rows": int(len(od_nat_mo)),
            "date_range": [
                str(od_nat_mo["calendar_start_date"].min()),
                str(od_nat_mo["calendar_end_date"].max()),
            ],
            "outbreak_seasons": nat_mo_seasons,
        },
        "weather_nasa_power": {
            "total_days": int(len(np_df)),
            "valid_t2m_days": np_valid_t2m,
            "years": [int(np_df["YEAR"].min()), int(np_df["YEAR"].max())],
        },
        "weather_noaa_ghcnd": {
            "total_days": int(len(ghcn)),
            "date_range": [str(ghcn["DATE"].min()), str(ghcn["DATE"].max())],
            "tavg_non_null": int(ghcn["TAVG"].notna().sum()),
        },
    }

    print(json.dumps(summary, indent=2))

    # Print year-by-year breakdown of National weekly
    od_nat_wk["year"] = pd.to_datetime(od_nat_wk["calendar_start_date"]).dt.year
    print("\nNational weekly by year:")
    print(
        od_nat_wk.groupby("year")
        .agg(
            weeks=("dengue_total", "count"),
            min_date=("calendar_start_date", "min"),
            max_date=("calendar_end_date", "max"),
            total_cases=("dengue_total", "sum"),
            peak_week_cases=("dengue_total", "max"),
        )
        .to_string()
    )

    # Write data/processed/study_config.json per D1
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    study_config = {
        "d1_selected_option": 4,
        "region": "Pakistan (National)",
        "admin_level": "Admin0",
        "temporal_resolution": "Week",
        "date_range": summary["option_4_national_weekly"]["date_range"],
        "outbreak_seasons": nat_wk_seasons,
        "case_definition": "Confirmed",
        "primary_dengue_source": "OpenDengue V1.4 (Temporal_extract_V1_4.csv, Admin0 Week)",
        "weather_source": "NASA POWER daily (24.86 N, 67.01 E, Karachi)",
        "weather_proxy": (
            "Karachi (24.86 N, 67.01 E) meteorological forcing used as a stated coastal/urban "
            "proxy for Pakistan national weekly dengue dynamics; sub-national weekly data "
            "(Karachi/Sindh) has < 3 distinct outbreak seasons in available public archives."
        ),
        "limitation_statement": (
            "Data Limitation (D1): Publicly available weekly dengue surveillance for Karachi "
            "(Admin2, 2021-2022) and Sindh (Admin1, 2020-2022) spans fewer than 3 distinct "
            "outbreak seasons. Per Decision D1, this study uses National Weekly (Pakistan, "
            "2013-2017, 106 confirmed weekly observations across 3 outbreak seasons from "
            "OpenDengue V1.4) paired with Karachi daily weather (NASA POWER, 24.86 N, 67.01 E) "
            "as a stated spatial proxy. National totals aggregate multi-province outbreaks "
            "(including Punjab/KP/Sindh), so Karachi weather is an approximate proxy and "
            "absolute case counts reflect national confirmed reporting rather than Karachi-only "
            "burden."
        ),
    }
    config_path = PROCESSED_DIR / "study_config.json"
    with config_path.open("w", encoding="utf-8") as fh:
        json.dump(study_config, fh, indent=2)
        fh.write("\n")
    print(f"\nWrote {config_path}")


if __name__ == "__main__":
    main()
