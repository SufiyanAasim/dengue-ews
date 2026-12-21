"""Weekly ISO alignment and raw-to-weekly aggregation for dengue and weather data."""

from __future__ import annotations

import zipfile
from pathlib import Path

import numpy as np
import pandas as pd


def to_iso_week_start(dates: pd.Series) -> pd.Series:
    """Map each date to the Monday (week_start) of its ISO week."""
    dt = pd.to_datetime(dates, errors="raise")
    return dt - pd.to_timedelta(dt.dt.weekday, unit="D")


def monthly_sum_observation_operator(
    week_starts: pd.Series,
    weekly_incidence: pd.Series,
) -> pd.DataFrame:
    """Aggregate weekly simulated incidence to calendar months without splitting months."""
    ws = pd.Series(pd.to_datetime(week_starts)).reset_index(drop=True)
    vals = pd.Series(pd.to_numeric(weekly_incidence, errors="raise")).reset_index(drop=True)
    df = pd.DataFrame(
        {
            "month_start": ws.dt.to_period("M").dt.to_timestamp(),
            "value": vals,
        }
    )
    return df.groupby("month_start", as_index=False)["value"].sum()


def aggregate_nasa_power_weekly(
    csv_path: Path,
    *,
    min_valid_days: int = 6,
) -> pd.DataFrame:
    """Load NASA POWER daily CSV and aggregate to ISO weekly (Monday) means/totals.

    Weeks with fewer than `min_valid_days` valid days are set to NaN.
    """
    if not csv_path.exists():
        raise FileNotFoundError(f"NASA POWER file not found: {csv_path}")

    with csv_path.open("r", encoding="utf-8") as fh:
        lines = fh.readlines()
    header_idx = next((i for i, ln in enumerate(lines) if ln.startswith("YEAR,")), None)
    if header_idx is None:
        raise ValueError(f"Corrupted NASA POWER CSV (missing 'YEAR,' header): {csv_path}")

    df = pd.read_csv(csv_path, skiprows=header_idx)
    required_cols = {"YEAR", "DOY", "T2M", "PRECTOTCORR", "RH2M"}
    missing = required_cols - set(df.columns)
    if missing:
        raise ValueError(f"Missing NASA POWER columns {sorted(missing)} in {csv_path}")

    for col in ("T2M", "PRECTOTCORR", "RH2M"):
        df[col] = pd.to_numeric(df[col], errors="raise")
        df.loc[df[col] <= -900.0, col] = np.nan

    # Unit sanity check: T2M must be Celsius (not Kelvin > 100)
    valid_t = df["T2M"].dropna()
    if len(valid_t) > 0 and (valid_t.max() > 65.0 or valid_t.min() < -50.0):
        raise ValueError(
            f"Unexpected T2M temperature units/range [{valid_t.min()}, {valid_t.max()}] "
            f"in {csv_path}"
        )

    dates = pd.to_datetime(df["YEAR"].astype(int).astype(str), format="%Y") + pd.to_timedelta(
        df["DOY"].astype(int) - 1, unit="D"
    )
    df["week_start"] = to_iso_week_start(dates)

    grouped = df.groupby("week_start", sort=True)
    out = pd.DataFrame({"week_start": sorted(grouped.groups.keys())})
    t_cnt = grouped["T2M"].count().values
    p_cnt = grouped["PRECTOTCORR"].count().values
    h_cnt = grouped["RH2M"].count().values

    t_mean = grouped["T2M"].mean().values
    p_sum = grouped["PRECTOTCORR"].sum(min_count=1).values
    h_mean = grouped["RH2M"].mean().values

    out["avg_temp"] = np.where(t_cnt >= min_valid_days, t_mean, np.nan)
    out["rainfall"] = np.where(p_cnt >= min_valid_days, p_sum, np.nan)
    out["humidity"] = np.where(h_cnt >= min_valid_days, h_mean, np.nan)
    out["weather_source_id"] = "nasa_power_karachi_daily"
    return out


def aggregate_noaa_ghcnd_weekly(
    csv_path: Path,
    *,
    min_valid_days: int = 6,
) -> pd.DataFrame:
    """Load NOAA GHCN-Daily CSV (tenths of C / tenths of mm) and aggregate to ISO weeks."""
    if not csv_path.exists():
        raise FileNotFoundError(f"NOAA GHCND file not found: {csv_path}")

    df = pd.read_csv(csv_path, low_memory=False)
    required_cols = {"DATE", "TAVG", "PRCP"}
    missing = required_cols - set(df.columns)
    if missing:
        raise ValueError(f"Missing NOAA GHCND columns {sorted(missing)} in {csv_path}")

    df["TAVG_C"] = pd.to_numeric(df["TAVG"], errors="coerce") / 10.0
    df["PRCP_MM"] = pd.to_numeric(df["PRCP"], errors="coerce") / 10.0
    df["week_start"] = to_iso_week_start(df["DATE"])

    grouped = df.groupby("week_start", sort=True)
    out = pd.DataFrame({"week_start": sorted(grouped.groups.keys())})
    t_cnt = grouped["TAVG_C"].count().values
    p_cnt = grouped["PRCP_MM"].count().values

    out["ghcn_avg_temp"] = np.where(
        t_cnt >= min_valid_days, grouped["TAVG_C"].mean().values, np.nan
    )
    out["ghcn_rainfall"] = np.where(
        p_cnt >= min_valid_days, grouped["PRCP_MM"].sum(min_count=1).values, np.nan
    )
    return out


def load_opendengue_national_weekly(zip_path: Path) -> pd.DataFrame:
    """Load Pakistan Admin0 weekly confirmed dengue series from OpenDengue zip."""
    if not zip_path.exists():
        raise FileNotFoundError(f"OpenDengue zip not found: {zip_path}")

    with zipfile.ZipFile(zip_path) as zf:
        csv_names = [n for n in zf.namelist() if n.endswith(".csv")]
        if not csv_names:
            raise ValueError(f"No CSV found inside {zip_path}")
        with zf.open(csv_names[0]) as fh:
            df = pd.read_csv(fh, low_memory=False)

    required_cols = {
        "adm_0_name",
        "S_res",
        "T_res",
        "calendar_start_date",
        "calendar_end_date",
        "dengue_total",
        "case_definition_standardised",
        "UUID",
    }
    missing = required_cols - set(df.columns)
    if missing:
        raise ValueError(f"Missing OpenDengue columns {sorted(missing)} in {zip_path}")

    pak = df[
        (df["adm_0_name"].astype(str).str.upper() == "PAKISTAN")
        & (df["S_res"] == "Admin0")
        & (df["T_res"] == "Week")
    ].copy()
    if pak.empty:
        raise ValueError("No Pakistan Admin0 Week records found in OpenDengue extract")

    start_dt = pd.to_datetime(pak["calendar_start_date"], errors="raise")
    # Use week midpoint (+3 days) so Sunday-Saturday epi-weeks map 1-to-1 to ISO Monday
    pak["week_start"] = to_iso_week_start(start_dt + pd.to_timedelta(3, unit="D"))
    pak["cases"] = pd.to_numeric(pak["dengue_total"], errors="raise")

    if np.any(pak["cases"].dropna() < 0):
        raise ValueError("Negative dengue case counts encountered in OpenDengue")
    if pak["week_start"].duplicated().any():
        dups = pak.loc[pak["week_start"].duplicated(), "week_start"].tolist()
        raise ValueError(f"Duplicate ISO week_start values in OpenDengue: {dups[:5]}")

    out = pak[
        ["week_start", "cases", "case_definition_standardised", "UUID"]
    ].rename(
        columns={
            "case_definition_standardised": "case_definition",
            "UUID": "case_source_id",
        }
    )
    return out.sort_values("week_start").reset_index(drop=True)
