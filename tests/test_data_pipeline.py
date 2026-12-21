"""Tests for weekly alignment, validation, causal gap filling, and canonical build."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from dengue_ews.data.align import (
    aggregate_nasa_power_weekly,
    monthly_sum_observation_operator,
)
from dengue_ews.data.build import CANONICAL_COLUMNS, build_canonical_dataset
from dengue_ews.data.cleaning import (
    fill_causal,
    fill_short_gaps,
    flag_robust_outliers,
    validate_weekly_frame,
)
from dengue_ews.data.manifest import REPO_ROOT


def _make_synthetic_weekly_table() -> pd.DataFrame:
    """Synthetic 12-week Monday table for unit/leakage tests only."""
    weeks = pd.date_range("2020-01-06", periods=12, freq="7D")
    cases = np.array(
        [10.0, 20.0, np.nan, np.nan, 50.0, 60.0, np.nan, np.nan, np.nan, 100.0, 110.0, 120.0]
    )
    temp = np.array(
        [20.0, 21.0, np.nan, 23.0, 24.0, 25.0, 26.0, 27.0, 28.0, 29.0, 30.0, 31.0]
    )
    return pd.DataFrame(
        {
            "week_start": weeks,
            "cases": cases,
            "avg_temp": temp,
            "rainfall": np.zeros(12),
            "humidity": np.full(12, 50.0),
        }
    )


def test_two_week_gap_filled_and_three_week_gap_preserved() -> None:
    """2-week gaps are filled and flagged; 3-week gaps stay NaN (D8)."""
    df = _make_synthetic_weekly_table()
    for method in ("linear", "newton"):
        filled = fill_short_gaps(df, method=method, max_gap=2, max_degree=3)
        # 2-week gap at indices 2, 3 -> filled and flagged
        assert filled.loc[2, "cases_is_interpolated"]
        assert filled.loc[3, "cases_is_interpolated"]
        assert filled.loc[2, "cases"] == pytest.approx(30.0, abs=1e-6)
        assert filled.loc[3, "cases"] == pytest.approx(40.0, abs=1e-6)

        # 3-week gap at indices 6, 7, 8 -> stays NaN and NOT flagged
        assert not filled.loc[6:8, "cases_is_interpolated"].any()
        assert filled.loc[6:8, "cases"].isna().all()

        # 1-week weather gap at index 2 -> filled and flagged
        assert filled.loc[2, "weather_is_interpolated"]
        assert filled.loc[2, "avg_temp"] == pytest.approx(22.0, abs=1e-6)


def test_fill_causal_no_leakage_and_trailing_gap_unfilled() -> None:
    """Changing any value after origin leaves fill_causal unchanged; trailing gap stays NaN."""
    df = _make_synthetic_weekly_table()
    origin = pd.Timestamp("2020-02-24")  # index 7 (inside the 3-week gap 6,7,8)

    out1 = fill_causal(df, origin, method="linear", max_gap=2)

    df_mut = df.copy()
    df_mut.loc[df_mut["week_start"] > origin, "cases"] = 99999.0
    df_mut.loc[df_mut["week_start"] > origin, "avg_temp"] = 45.0
    out2 = fill_causal(df_mut, origin, method="linear", max_gap=2)

    pd.testing.assert_frame_equal(out1, out2)
    # Also check a 1-week gap ending right AT origin is NOT filled (no right bracket <= origin)
    df_trail = df.copy()
    df_trail.loc[7, "cases"] = np.nan
    origin_trail = pd.Timestamp("2020-02-24")  # index 7
    out_trail = fill_causal(df_trail, origin_trail, method="linear", max_gap=2)
    assert pd.isna(out_trail.loc[6, "cases"])
    assert pd.isna(out_trail.loc[7, "cases"])


_CORE_RAW = (
    REPO_ROOT / "data" / "raw" / "opendengue" / "Temporal_extract_V1_4.zip",
    REPO_ROOT / "data" / "raw" / "nasa_power" / "karachi_daily_1981_2026.csv",
    REPO_ROOT / "data" / "raw" / "noaa_ghcnd" / "PKM00041780.csv",
)


@pytest.mark.skipif(
    not all(p.exists() for p in _CORE_RAW),
    reason="Core raw files not downloaded (run scripts/download_*.py)",
)
def test_deterministic_rebuild_hash(tmp_path: Path) -> None:
    """Rebuilding from data/raw produces an identical deterministic content SHA-256."""
    r1 = build_canonical_dataset(
        processed_dir=tmp_path / "p1",
        docs_dir=tmp_path / "d1",
    )
    r2 = build_canonical_dataset(
        processed_dir=tmp_path / "p2",
        docs_dir=tmp_path / "d2",
    )
    assert r1.content_sha256 == r2.content_sha256

    prod_qr = json.loads(
        (REPO_ROOT / "data" / "processed" / "quality_report.json").read_text(encoding="utf-8")
    )
    assert r1.content_sha256 == prod_qr["content_sha256"]


def test_corrupted_csv_missing_columns_and_wrong_units(tmp_path: Path) -> None:
    """Corrupted CSV, missing columns, wrong units, and bad calendars raise ValueError."""
    bad_csv = tmp_path / "corrupt.csv"
    bad_csv.write_text("not,a,nasa,power,file\n1,2,3,4,5\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Corrupted NASA POWER"):
        aggregate_nasa_power_weekly(bad_csv)

    missing_col_csv = tmp_path / "missing_col.csv"
    missing_col_csv.write_text("YEAR,DOY,T2M\n2020,1,25.0\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Missing NASA POWER columns"):
        aggregate_nasa_power_weekly(missing_col_csv)

    kelvin_csv = tmp_path / "kelvin.csv"
    kelvin_csv.write_text(
        "YEAR,DOY,T2M,PRECTOTCORR,RH2M\n2020,1,298.15,0.0,50.0\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="Unexpected T2M temperature units"):
        aggregate_nasa_power_weekly(kelvin_csv)

    # Non-Monday week_start and negative cases
    df = _make_synthetic_weekly_table()
    df_bad_day = df.copy()
    df_bad_day["week_start"] = df_bad_day["week_start"] + pd.Timedelta(days=1)
    with pytest.raises(ValueError, match="Mondays"):
        validate_weekly_frame(df_bad_day)

    df_neg = df.copy()
    df_neg.loc[0, "cases"] = -1.0
    with pytest.raises(ValueError, match="Negative case counts"):
        validate_weekly_frame(df_neg)


def test_real_canonical_data_plausibility() -> None:
    """Verify schema, physical plausibility, and quality report on real processed data."""
    proc = REPO_ROOT / "data" / "processed"
    df_csv = pd.read_csv(proc / "weekly_pakistan_national.csv")
    df_pq = pd.read_parquet(proc / "weekly_pakistan_national.parquet")

    assert list(df_csv.columns) == CANONICAL_COLUMNS
    assert list(df_pq.columns) == CANONICAL_COLUMNS
    assert len(df_csv) == 256
    assert len(df_pq) == 256

    assert df_csv["cases"].dropna().min() >= 0.0
    assert df_csv["avg_temp"].between(10.0, 40.0).all()
    assert (df_csv["rainfall"] >= 0.0).all()
    assert df_csv["humidity"].between(0.0, 100.0).all()

    qr = json.loads((proc / "quality_report.json").read_text(encoding="utf-8"))
    assert qr["weather_cross_check_noaa_ghcnd"]["temp_pearson_r"] > 0.9
    seasons = [s["year"] for s in qr["outbreak_seasons_detected"]]
    assert seasons == [2013, 2014, 2017]

    # Monthly-sum observation operator sanity check
    msum = monthly_sum_observation_operator(
        pd.date_range("2020-01-06", periods=4, freq="7D"),
        pd.Series([10.0, 20.0, 30.0, 40.0]),
    )
    assert float(msum["value"].iloc[0]) == pytest.approx(100.0)

    # Robust outlier flagger flags extreme spike without deleting
    flags = flag_robust_outliers(pd.Series([10.0, 11.0, 9.0, 10.5, 10.2, 500.0]))
    assert bool(flags[-1]) and not bool(flags[0])
