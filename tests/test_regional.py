"""Regional data set, forecast engine and warning rules."""

from __future__ import annotations

import json
from datetime import date

import numpy as np
import pandas as pd
import pytest

from dengue_ews.data.nih_weekly import read_lab_sindh, read_province_row
from dengue_ews.data.regional import OUT_DIR, SERIES_START, build_cases, week_start
from dengue_ews.data.regions import REGIONS
from dengue_ews.forecast import regional as rf
from dengue_ews.forecast import regional_candidates as rc
from dengue_ews.forecast.regional_backtest import evaluate_warnings, load_series
from dengue_ews.numerics.linear import gaussian_elimination

START = date(2023, 5, 29)


def _seasonal_series(n: int = 170) -> np.ndarray:
    weeks = np.arange(n)
    return np.round(np.exp(3.5 + 1.8 * np.sin(2 * np.pi * (weeks - 8) / 52.18)))


# --- numerics -------------------------------------------------------------------------------


def test_gaussian_elimination_matches_numpy_and_needs_pivoting() -> None:
    a = np.array([[0.0, 2.0, 1.0], [1.0, -2.0, -3.0], [-1.0, 1.0, 2.0]])
    b = np.array([-8.0, 0.0, 3.0])
    np.testing.assert_allclose(gaussian_elimination(a, b), np.linalg.solve(a, b), atol=1e-12)
    rng = np.random.default_rng(1)
    m, v = rng.normal(size=(12, 12)), rng.normal(size=12)
    np.testing.assert_allclose(gaussian_elimination(m, v), np.linalg.solve(m, v), rtol=1e-8)


@pytest.mark.parametrize(
    ("a", "b"),
    [
        ([[1.0, 2.0], [2.0, 4.0]], [1.0, 2.0]),
        ([[1.0, 2.0]], [1.0]),
        ([[np.nan, 0.0], [0.0, 1.0]], [1.0, 1.0]),
    ],
)
def test_gaussian_elimination_rejects_bad_systems(a: list, b: list) -> None:
    with pytest.raises(ValueError):
        gaussian_elimination(a, b)


# --- reading bulletins ----------------------------------------------------------------------

HEADER = ["Diseases", "AJK", "Balochistan", "GB", "ICT", "KP", "Punjab", "Sindh", "Total"]


def test_province_row_keeps_not_reported_apart_from_zero() -> None:
    counts = ["136", "12", "24", "0", "801", "NR", "571", "1,544"]
    row = read_province_row([*HEADER, "Dengue", *counts])
    assert row is not None
    provinces, total = row
    assert (provinces["Punjab"], provinces["Islamabad"], total) == (None, 0, 1544)


def test_province_row_reads_merged_header_cells() -> None:
    lines = ["Diseases", "AJK", "Balochistan GB", "ICT", "KP", "Punjab", "Sindh", "Total"]
    row = read_province_row([*lines, "Dengue", "1", "23", "0", "0", "23", "NR", "72", "119"])
    assert row is not None and row[0]["Sindh"] == 72 and row[0]["Balochistan"] == 23


def test_province_row_is_not_read_from_the_laboratory_table() -> None:
    lab = ["Diseases", "Sindh", "Balochistan", "KPK", "ISL", "GB", "Punjab", "AJK", "Total",
           "Test", "Total", "Pos", "Dengue", "1,853", "136", "3", "0", "2", "0", "-", "-"]
    assert read_province_row(lab) is None
    assert read_lab_sindh(lab) == (1853, 136)


def test_row_without_header_needs_a_matching_total() -> None:
    assert read_province_row(["Dengue", "0", "0", "2", "0", "22", "NR", "59", "83"]) is not None
    assert read_province_row(["Dengue", "0", "0", "2", "0", "22", "NR", "59", "84"]) is None


def test_punjab_zero_is_not_a_count() -> None:
    from dengue_ews.data.nih_weekly import Bulletin

    b = Bulletin(file="x.pdf", year=2025, epi_week=48)
    b.provinces, b.province_total = {"Punjab": 0, "Sindh": 0}, 0
    cases = build_cases([b]).set_index("region")["cases"]
    assert pd.isna(cases["punjab"]) and cases["sindh"] == 0


# --- tracked data ---------------------------------------------------------------------------


def test_tracked_series_is_complete_and_consistent() -> None:
    cases = pd.read_csv(OUT_DIR / "cases.csv")
    quality = json.loads((OUT_DIR / "quality.json").read_text(encoding="utf-8"))
    assert not cases.duplicated(["region", "week_start"]).any()
    assert (pd.to_datetime(cases["week_start"]).dt.weekday == 0).all()
    assert (cases["cases"].dropna() >= 0).all()
    for code, spec in REGIONS.items():
        _, y = load_series(code)
        assert int(np.isfinite(y).sum()) == quality["regions"][code]["weeks_reported"]
        if spec.forecast:
            assert np.all(np.isfinite(y)), f"{code} has a gap"
    known = cases.set_index(["region", "week_start"])["cases"]
    # Read by eye in the bulletins of weeks 41/2025 and 47/2026
    assert known["sindh", week_start(2025, 41)] == 571
    assert known["kp", week_start(2025, 41)] == 801
    assert known["sindh", week_start(2026, 47)] == 238


def test_evaluation_belongs_to_the_tracked_series() -> None:
    evaluation = json.loads((OUT_DIR / "evaluation.json").read_text(encoding="utf-8"))
    cases = pd.read_csv(OUT_DIR / "cases.csv")
    assert evaluation["series_start"] == SERIES_START
    assert evaluation["last_week"] == cases["week_start"].max()
    scores = evaluation["validation_mean_log_skill"]
    assert max(scores, key=scores.get) == evaluation["selected"]


def test_tested_changes_follow_the_rules_set_beforehand() -> None:
    tried = json.loads((OUT_DIR / "evaluation.json").read_text(encoding="utf-8"))["candidates"]
    assert rc.choose_model(tried["scores"]) == tried["chosen_model"] == "seasonal_growth"
    assert rc.choose_alert(tried["alert"]) == tried["chosen_alert"] == rf.ALERT_CHANCE


def test_candidates_use_only_errors_known_at_the_origin() -> None:
    _, cases = load_series("kp")
    rng = np.random.default_rng(1)
    paths, naive = rng.uniform(0, 6, size=(2, len(cases), rf.MAX_HORIZON))
    changed = cases.copy()
    changed[121:] = 9999.0
    a, b = (rc.candidate_paths(c, paths, naive) for c in (cases, changed))
    for name in rc.LABELS:
        np.testing.assert_array_equal(a[name][:121], b[name][:121], err_msg=name)


def test_model_choice_needs_a_gain_in_two_provinces_and_no_larger_error() -> None:
    def row(log: float, mae: float, by: tuple[float, ...]) -> dict:
        regions = dict(zip("abc", by, strict=True))
        return {"validation": {"log_skill": log, "mae_skill": mae, "by_region": regions}}

    now = row(0.20, 0.10, (0.2, 0.2, 0.2))
    good = row(0.22, 0.10, (0.3, 0.3, 0.06))
    for other, expected in (
        (good, "x"),
        (row(0.205, 0.10, (0.3, 0.3, 0.0)), "seasonal_growth"),
        (row(0.22, 0.10, (0.5, 0.1, 0.06)), "seasonal_growth"),
        (row(0.22, 0.09, (0.3, 0.3, 0.06)), "seasonal_growth"),
    ):
        assert rc.choose_model({"seasonal_growth": now, "x": other}) == expected


# --- forecast -------------------------------------------------------------------------------


def test_forecast_does_not_use_later_weeks() -> None:
    _, cases = load_series("kp")
    changed = cases.copy()
    changed[121:] = 9999.0
    np.testing.assert_array_equal(
        rf.forecast_path(cases, START, 120), rf.forecast_path(changed, START, 120)
    )
    weather = np.random.default_rng(0).normal(size=(len(cases), 3))
    later = weather.copy()
    later[121:] = 50.0
    np.testing.assert_array_equal(
        rf.forecast_path(cases, START, 120, weather), rf.forecast_path(cases, START, 120, later)
    )


def test_outlook_of_a_past_week_uses_only_errors_known_then() -> None:
    _, cases = load_series("sindh")
    errors = np.random.default_rng(0).normal(size=(len(cases), rf.MAX_HORIZON))
    later = errors.copy()
    for h in range(1, rf.MAX_HORIZON + 1):
        later[120 + 1 - h :, h - 1] = 99.0  # targets after the origin
    a = rf.make_outlook(cases, START, 120, errors)
    b = rf.make_outlook(cases, START, 120, later)
    assert a.lower == b.lower and a.upper == b.upper


def test_forecast_learns_a_regular_season() -> None:
    y = _seasonal_series()
    predicted = np.expm1(rf.forecast_path(y[:150], START, 149))
    np.testing.assert_allclose(predicted, y[150:162], rtol=0.25, atol=2.0)


def test_forecast_refuses_an_origin_after_a_gap() -> None:
    y = _seasonal_series()
    y[147] = np.nan
    with pytest.raises(ValueError, match="last nine weeks"):
        rf.forecast_path(y, START, 149)
    with pytest.raises(ValueError, match="Too few"):
        rf.forecast_path(y, START, 20)


def test_no_interval_without_enough_past_errors() -> None:
    errors = np.full((60, rf.MAX_HORIZON), np.nan)
    errors[: rf.MIN_ERRORS - 1] = 0.1
    assert rf.error_range(errors, 59, 1) is None
    errors[rf.MIN_ERRORS - 1] = 0.1
    assert rf.error_range(errors, 59, 1) == pytest.approx((0.1, 0.1))


# --- levels and warnings ---------------------------------------------------------------------


def test_levels_follow_the_documented_percentiles() -> None:
    cases = np.arange(0.0, 101.0)
    limits = rf.level_limits(cases, 100)
    assert limits == pytest.approx({"Elevated": 75.0, "High": 90.0, "Critical": 97.5})
    assert [rf.level_of(v, limits) for v in (0, 74, 75, 90, 98)] == [
        "Normal", "Normal", "Elevated", "High", "Critical",
    ]
    assert rf.level_of(0.0, {"Elevated": 0.0, "High": 0.0, "Critical": 0.0}) == "Normal"


def test_warning_and_watch_rules() -> None:
    y = _seasonal_series()
    none = np.zeros((len(y), rf.MAX_HORIZON))
    wide = none.copy()
    wide[:, :] = np.tile([-2.0, 2.0], len(y) // 2 + 1)[: len(y), None]
    peak = int(np.argmax(y[104:156])) + 104
    trough = int(np.argmin(y[104:156])) + 104
    assert rf.make_outlook(y, START, peak - 2, none).warning == "warning"
    assert rf.make_outlook(y, START, trough, none).warning == "none"
    rising = [t for t in range(110, 150) if rf.make_outlook(y, START, t, wide).warning == "watch"]
    assert rising, "a wide error range must be able to raise a watch"


def test_chance_uses_whole_past_errors_and_only_known_ones() -> None:
    path = np.log1p(np.full(rf.MAX_HORIZON, 50.0))
    errors = np.zeros((60, rf.MAX_HORIZON))
    errors[:28, 2] = 1.0  # half of the 56 forecasts whose four weeks had passed by week 59
    assert rf.high_chance(path, errors, 59, 100.0) == pytest.approx(0.5)
    errors[56:] = 9.0  # their four weeks had not passed
    assert rf.high_chance(path, errors, 59, 100.0) == pytest.approx(0.5)
    assert rf.high_chance(path, errors, 20, 100.0) is None


def test_alert_stands_between_watch_and_warning() -> None:
    y = _seasonal_series()
    t = next(t for t in range(110, 150)
             if rf.make_outlook(y, START, t, np.zeros((len(y), 12))).warning == "none")
    limit = rf.level_limits(y, t)["High"]
    gap = np.log1p(limit) - rf.forecast_path(y, START, t)[:4].max() + 0.05
    for share, expected in ((0.2, "watch"), (0.6, "alert")):
        errors = np.zeros((len(y), rf.MAX_HORIZON))
        errors[: int(share * (t - 3)) + 1] = gap
        assert rf.make_outlook(y, START, t, errors).warning == expected


def test_last_season_needs_twelve_reported_weeks() -> None:
    y = np.arange(200.0)
    y[150:] = np.nan
    lag, seen = rf.last_season(y, 199)
    assert lag == 104 and seen[0] == 96.0
    y[100] = np.nan
    assert rf.last_season(y, 199)[0] == 156
    assert rf.last_season(np.full(200, np.nan), 199) is None


def test_small_counts_need_a_minimum_for_a_level() -> None:
    few = np.zeros(100)
    few[::20] = 3.0
    assert rf.level_limits(few, 99) == {"Elevated": 5.0, "High": 10.0, "Critical": 20.0}


def test_warning_record_counts_add_up() -> None:
    _, cases = load_series("kp")
    errors = np.random.default_rng(0).normal(scale=0.3, size=(len(cases), rf.MAX_HORIZON))
    summary, history = evaluate_warnings(cases, START, errors)
    w = summary["warning"]
    total = w["hits"] + w["false_alarms"] + w["misses"] + w["correct_quiet"]
    assert total == summary["weeks_checked"] == sum(h["high_reached"] is not None for h in history)


def test_summarise_measures() -> None:
    s = rf.summarise(np.array([10.0, 20.0]), np.array([13.0, 16.0]))
    assert s["mae"] == 3.5 and s["bias"] == -0.5
    assert s["rmse"] == pytest.approx(np.sqrt(12.5))
    assert rf.summarise(np.array([]), np.array([])) == {"n": 0}
