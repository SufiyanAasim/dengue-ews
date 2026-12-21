"""Canonical weekly dataset builder CLI: `python -m dengue_ews.data.build`."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from dengue_ews.data.align import (
    aggregate_nasa_power_weekly,
    aggregate_noaa_ghcnd_weekly,
    load_opendengue_national_weekly,
)
from dengue_ews.data.cleaning import (
    GapMethod,
    fill_short_gaps,
    flag_robust_outliers,
    validate_weekly_frame,
)
from dengue_ews.data.manifest import REPO_ROOT

CANONICAL_COLUMNS = [
    "week_start",
    "cases",
    "cases_is_interpolated",
    "case_definition",
    "case_source_id",
    "avg_temp",
    "rainfall",
    "humidity",
    "weather_is_interpolated",
    "weather_source_id",
]


@dataclass(frozen=True)
class BuildResult:
    """Paths and deterministic content hash produced by the canonical data build."""

    parquet_path: Path
    csv_path: Path
    quality_report_path: Path
    quality_doc_path: Path
    content_sha256: str
    total_weeks: int


WEATHER_HISTORY_FILENAME = "weekly_weather_karachi.csv"


def _find_long_gaps(
    week_starts: pd.Series,
    values: pd.Series,
    *,
    variable: str,
    min_gap_weeks: int = 3,
) -> list[dict[str, Any]]:
    is_miss = pd.to_numeric(values, errors="coerce").isna().to_numpy()
    ws_str = pd.to_datetime(week_starts).dt.strftime("%Y-%m-%d").tolist()
    gaps: list[dict[str, Any]] = []
    n = len(is_miss)
    i = 0
    while i < n:
        if not is_miss[i]:
            i += 1
            continue
        j = i
        while j < n and is_miss[j]:
            j += 1
        length = j - i
        if length >= min_gap_weeks:
            gaps.append(
                {
                    "variable": variable,
                    "start_week": ws_str[i],
                    "end_week": ws_str[j - 1],
                    "length_weeks": int(length),
                }
            )
        i = j
    return gaps


def _pearson_corr(a: pd.Series, b: pd.Series) -> tuple[float | None, int]:
    joined = pd.DataFrame({"a": a, "b": b}).dropna()
    n = len(joined)
    if n < 3:
        return None, n
    x = joined["a"].to_numpy(dtype=np.float64)
    y = joined["b"].to_numpy(dtype=np.float64)
    dx = x - np.mean(x)
    dy = y - np.mean(y)
    denom = float(np.sqrt(np.sum(dx * dx) * np.sum(dy * dy)))
    if denom == 0.0:
        return None, n
    return float(np.sum(dx * dy) / denom), n


def build_canonical_dataset(
    *,
    raw_dir: Path | None = None,
    processed_dir: Path | None = None,
    docs_dir: Path | None = None,
    study_config_path: Path | None = None,
    gap_method: GapMethod = "linear",
) -> BuildResult:
    """Build canonical weekly parquet/CSV, quality report JSON, and quality markdown doc."""
    raw_root = raw_dir or (REPO_ROOT / "data" / "raw")
    proc_root = processed_dir or (REPO_ROOT / "data" / "processed")
    docs_root = docs_dir or (REPO_ROOT / "docs")
    proc_root.mkdir(parents=True, exist_ok=True)
    docs_root.mkdir(parents=True, exist_ok=True)

    cfg_path = study_config_path or (REPO_ROOT / "data" / "processed" / "study_config.json")
    if not cfg_path.exists():
        raise FileNotFoundError(f"Missing study_config.json at {cfg_path}")
    study_cfg = json.loads(cfg_path.read_text(encoding="utf-8"))

    # 1. Load raw cases & weather
    cases_df = load_opendengue_national_weekly(
        raw_root / "opendengue" / "Temporal_extract_V1_4.zip"
    )
    weather_df = aggregate_nasa_power_weekly(
        raw_root / "nasa_power" / "karachi_daily_1981_2026.csv",
        min_valid_days=6,
    )
    ghcn_df = aggregate_noaa_ghcnd_weekly(
        raw_root / "noaa_ghcnd" / "PKM00041780.csv",
        min_valid_days=6,
    )

    # 2. Continuous Monday-to-Monday calendar over the case study span
    cal_start = pd.to_datetime(cases_df["week_start"].min())
    cal_end = pd.to_datetime(cases_df["week_start"].max())
    calendar = pd.DataFrame({"week_start": pd.date_range(cal_start, cal_end, freq="7D")})

    merged = calendar.merge(cases_df, on="week_start", how="left").merge(
        weather_df, on="week_start", how="left"
    )

    # Validate pre-fill frame (strictly continuous, physical weather, non-negative integer cases)
    validate_weekly_frame(merged)

    # Record pre-fill missing counts & robust outlier flags (never deleting observations)
    merged["year"] = merged["week_start"].dt.year
    pre_missing_cases = merged["cases"].isna().copy()
    pre_missing_temp = merged["avg_temp"].isna().copy()
    pre_missing_rain = merged["rainfall"].isna().copy()
    pre_missing_hum = merged["humidity"].isna().copy()

    outlier_cases = flag_robust_outliers(merged["cases"])
    outlier_temp = flag_robust_outliers(merged["avg_temp"])
    outlier_rain = flag_robust_outliers(merged["rainfall"])
    outlier_hum = flag_robust_outliers(merged["humidity"])

    # 3. Fill short gaps (<= 2 weeks) via numerics.interpolation; longer gaps remain NaN
    filled = fill_short_gaps(merged, method=gap_method, max_gap=2, max_degree=3)
    # Re-validate weather physical ranges and calendar after filling
    validate_weekly_frame(
        filled.assign(
            cases=np.where(filled["cases_is_interpolated"], np.nan, filled["cases"])
        )
    )

    # Format week_start as ISO date string YYYY-MM-DD for deterministic CSV/Parquet
    out_df = filled[CANONICAL_COLUMNS].copy()
    out_df["week_start"] = pd.to_datetime(out_df["week_start"]).dt.strftime("%Y-%m-%d")

    csv_path = proc_root / "weekly_pakistan_national.csv"
    parquet_path = proc_root / "weekly_pakistan_national.parquet"
    out_df.to_csv(csv_path, index=False, float_format="%.6f", lineterminator="\n")
    out_df.to_parquet(parquet_path, index=False)

    content_sha256 = hashlib.sha256(csv_path.read_bytes()).hexdigest()

    # 4. Cross-check NASA POWER vs NOAA GHCN-Daily over overlapping weeks in study span
    w_cross = merged[["week_start", "avg_temp", "rainfall"]].merge(
        ghcn_df, on="week_start", how="inner"
    )
    temp_corr, temp_n = _pearson_corr(w_cross["avg_temp"], w_cross["ghcn_avg_temp"])
    rain_corr, rain_n = _pearson_corr(w_cross["rainfall"], w_cross["ghcn_rainfall"])

    # 5. By-year quality breakdown & outbreak season detection
    by_year: list[dict[str, Any]] = []
    outbreak_seasons: list[dict[str, Any]] = []
    for yr, grp in filled.groupby("year", sort=True):
        idx = grp.index
        obs_cases = grp["cases"].loc[~grp["cases_is_interpolated"]].dropna()
        ann_total = float(obs_cases.sum()) if len(obs_cases) > 0 else 0.0
        peak_wk = float(obs_cases.max()) if len(obs_cases) > 0 else 0.0
        is_season = bool(ann_total >= 100.0 and peak_wk >= 50.0)
        if is_season:
            outbreak_seasons.append(
                {
                    "year": int(yr),
                    "observed_weeks": int(len(obs_cases)),
                    "total_confirmed_cases": int(round(ann_total)),
                    "peak_weekly_cases": int(round(peak_wk)),
                }
            )
        by_year.append(
            {
                "year": int(yr),
                "calendar_weeks": int(len(grp)),
                "cases_missing_raw": int(pre_missing_cases.loc[idx].sum()),
                "cases_filled": int(grp["cases_is_interpolated"].sum()),
                "cases_missing_after_fill": int(grp["cases"].isna().sum()),
                "cases_outliers_flagged": int(outlier_cases[idx].sum()),
                "weather_missing_raw": int(
                    (
                        pre_missing_temp.loc[idx]
                        | pre_missing_rain.loc[idx]
                        | pre_missing_hum.loc[idx]
                    ).sum()
                ),
                "weather_filled": int(grp["weather_is_interpolated"].sum()),
                "weather_outliers_flagged": int(
                    (outlier_temp[idx] | outlier_rain[idx] | outlier_hum[idx]).sum()
                ),
            }
        )

    long_gaps = (
        _find_long_gaps(out_df["week_start"], out_df["cases"], variable="cases")
        + _find_long_gaps(out_df["week_start"], out_df["avg_temp"], variable="avg_temp")
        + _find_long_gaps(out_df["week_start"], out_df["rainfall"], variable="rainfall")
        + _find_long_gaps(out_df["week_start"], out_df["humidity"], variable="humidity")
    )

    quality_report: dict[str, Any] = {
        "region": study_cfg["region"],
        "temporal_resolution": study_cfg["temporal_resolution"],
        "case_definition": study_cfg["case_definition"],
        "gap_fill_method": gap_method,
        "date_range": [str(out_df["week_start"].iloc[0]), str(out_df["week_start"].iloc[-1])],
        "total_calendar_weeks": int(len(out_df)),
        "observed_case_weeks": int(merged["cases"].notna().sum()),
        "observed_weather_weeks": int(merged["avg_temp"].notna().sum()),
        "content_sha256": content_sha256,
        "by_year": by_year,
        "longest_gaps_gt_2_weeks": long_gaps,
        "weather_cross_check_noaa_ghcnd": {
            "station": "PKM00041780 (Jinnah International Airport, Karachi)",
            "temp_pearson_r": round(temp_corr, 4) if temp_corr is not None else None,
            "temp_overlap_weeks": temp_n,
            "rainfall_pearson_r": round(rain_corr, 4) if rain_corr is not None else None,
            "rainfall_overlap_weeks": rain_n,
        },
        "outbreak_season_rule": (
            "Calendar year with >= 100 total confirmed cases AND peak weekly cases >= 50"
        ),
        "outbreak_seasons_detected": outbreak_seasons,
        "limitation_statement": study_cfg["limitation_statement"],
    }

    qr_path = proc_root / "quality_report.json"
    with qr_path.open("w", encoding="utf-8") as fh:
        json.dump(quality_report, fh, indent=2)
        fh.write("\n")

    # 6. Write docs/architecture/data-quality.md
    qdoc_path = docs_root / "architecture" / "data-quality.md"
    qdoc_path.parent.mkdir(parents=True, exist_ok=True)
    qdoc_lines = [
        "# Canonical Dataset & Data Quality Report",
        "",
        "Generated deterministically by `python -m dengue_ews.data.build`.",
        "",
        f"- **Region:** {quality_report['region']} (`{quality_report['temporal_resolution']}`)",
        f"- **Case Definition:** `{quality_report['case_definition']}`",
        f"- **Calendar Span:** `{quality_report['date_range'][0]}` to "
        f"`{quality_report['date_range'][1]}` "
        f"(`{quality_report['total_calendar_weeks']}` ISO weeks)",
        f"- **Observed Case Weeks:** `{quality_report['observed_case_weeks']}` / "
        f"`{quality_report['total_calendar_weeks']}`",
        f"- **Observed Weather Weeks:** `{quality_report['observed_weather_weeks']}` / "
        f"`{quality_report['total_calendar_weeks']}`",
        f"- **Gap-Fill Method:** `{gap_method}` (max gap `<= 2` weeks, D8)",
        f"- **Canonical CSV SHA-256:** `{content_sha256}`",
        "",
        "## 1. Missing, Filled, and Flagged Counts by Year",
        "",
        "| Year | Weeks | Cases Missing (Raw) | Cases Filled | Cases Missing (Final) | "
        "Case Outliers | Weather Missing (Raw) | Weather Filled | Weather Outliers |",
        "| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in by_year:
        qdoc_lines.append(
            f"| {row['year']} | {row['calendar_weeks']} | {row['cases_missing_raw']} | "
            f"{row['cases_filled']} | {row['cases_missing_after_fill']} | "
            f"{row['cases_outliers_flagged']} | {row['weather_missing_raw']} | "
            f"{row['weather_filled']} | {row['weather_outliers_flagged']} |"
        )

    qdoc_lines.extend(
        [
            "",
            "## 2. Longest Gaps (`> 2` Weeks, Preserved as Missing per D8)",
            "",
        ]
    )
    if long_gaps:
        qdoc_lines.append("| Variable | Start Week | End Week | Length (Weeks) |")
        qdoc_lines.append("| :--- | :--- | :--- | ---: |")
        for g in long_gaps:
            qdoc_lines.append(
                f"| `{g['variable']}` | `{g['start_week']}` | "
                f"`{g['end_week']}` | {g['length_weeks']} |"
            )
    else:
        qdoc_lines.append("No gaps longer than 2 weeks.")

    qdoc_lines.extend(
        [
            "",
            "## 3. Weather Cross-Check (NASA POWER vs. NOAA GHCN-Daily `PKM00041780`)",
            "",
            f"- **Weekly Mean Temperature Correlation:** $r = {temp_corr:.4f}$ "
            f"(`n = {temp_n}` overlapping weeks)"
            if temp_corr is not None
            else "- **Weekly Mean Temperature Correlation:** N/A",
            f"- **Weekly Total Rainfall Correlation:** $r = {rain_corr:.4f}$ "
            f"(`n = {rain_n}` overlapping weeks)"
            if rain_corr is not None
            else "- **Weekly Total Rainfall Correlation:** N/A",
            "",
            "## 4. Outbreak Seasons Detected",
            "",
            f"**Rule:** {quality_report['outbreak_season_rule']}.",
            "",
            "| Year | Observed Weeks | Total Confirmed Cases | Peak Weekly Cases |",
            "| ---: | ---: | ---: | ---: |",
        ]
    )
    for s in outbreak_seasons:
        qdoc_lines.append(
            f"| {s['year']} | {s['observed_weeks']} | "
            f"{s['total_confirmed_cases']} | {s['peak_weekly_cases']} |"
        )

    qdoc_lines.extend(
        [
            "",
            "## 5. Mandatory Limitation Statement (D1)",
            "",
            f"> {quality_report['limitation_statement']}",
            "",
        ]
    )
    qdoc_path.write_text("\n".join(qdoc_lines), encoding="utf-8", newline="\n")

    return BuildResult(
        parquet_path=parquet_path,
        csv_path=csv_path,
        quality_report_path=qr_path,
        quality_doc_path=qdoc_path,
        content_sha256=content_sha256,
        total_weeks=len(out_df),
    )


def build_weather_history(
    *,
    raw_dir: Path | None = None,
    processed_dir: Path | None = None,
) -> Path:
    """Write the full weekly Karachi weather record (NASA POWER, 1981+) for climatology.

    Only complete ISO weeks (>= 6 valid days for every variable) are kept; no gap filling.
    """
    raw_root = raw_dir or (REPO_ROOT / "data" / "raw")
    proc_root = processed_dir or (REPO_ROOT / "data" / "processed")
    proc_root.mkdir(parents=True, exist_ok=True)
    weekly = aggregate_nasa_power_weekly(
        raw_root / "nasa_power" / "karachi_daily_1981_2026.csv", min_valid_days=6
    )
    weekly = weekly.dropna(subset=["avg_temp", "rainfall", "humidity"]).copy()
    weekly["week_start"] = pd.to_datetime(weekly["week_start"]).dt.strftime("%Y-%m-%d")
    out_path = proc_root / WEATHER_HISTORY_FILENAME
    weekly[["week_start", "avg_temp", "rainfall", "humidity"]].to_csv(
        out_path, index=False, float_format="%.6f", lineterminator="\n"
    )
    return out_path


def main() -> None:
    hist_path = build_weather_history()
    print(f"Built weekly weather history: {hist_path}")
    res = build_canonical_dataset()
    print(f"Built canonical dataset ({res.total_weeks} weeks)")
    print(f"  CSV:     {res.csv_path}")
    print(f"  Parquet: {res.parquet_path}")
    print(f"  Report:  {res.quality_report_path}")
    print(f"  Doc:     {res.quality_doc_path}")
    print(f"  SHA-256: {res.content_sha256}")


if __name__ == "__main__":
    main()
