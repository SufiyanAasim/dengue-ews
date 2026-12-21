"""PostgreSQL 18, Alembic, persistence, and FastAPI /api/v1 contract tests."""

from __future__ import annotations

import ast
import os
from datetime import date
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from dengue_ews.api.app import create_app
from dengue_ews.api.routes import get_db
from dengue_ews.config import get_settings
from dengue_ews.db.loaders import fetch_weekly_dataframe, load_processed_weekly_data
from dengue_ews.db.models import (
    CalibrationTrace,
    DengueCase,
    ErrorMetric,
    ForecastRow,
    ModelRun,
    Region,
    WeatherData,
)
from dengue_ews.db.persist import persist_backtest_summary, persist_forecast_run
from dengue_ews.forecast.backtest import DEFAULT_BACKTEST_DIR
from dengue_ews.forecast.forecaster import forecast
from dengue_ews.model.analysis import analyze_thresholds
from dengue_ews.model.traits import load_model_parameters
from dengue_ews.numerics.integration import simpson_composite
from dengue_ews.numerics.optimize import golden_section_search
from dengue_ews.numerics.roots import bisection, newton_raphson


def _get_test_db_url() -> str:
    url = os.environ.get("TEST_DATABASE_URL") or get_settings().database_url
    if not url.startswith("postgresql"):
        pytest.fail("Tests must run against a real PostgreSQL database, not SQLite")
    return url


@pytest.fixture(scope="module")
def pg_engine():
    """Verify PostgreSQL connectivity and run Alembic upgrade head."""
    url = _get_test_db_url()
    engine = create_engine(url, pool_pre_ping=True, future=True)
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))

    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", url)
    command.upgrade(cfg, "head")
    yield engine
    engine.dispose()


def _clean_db(engine) -> None:
    with engine.begin() as conn:
        conn.execute(
            text(
                "TRUNCATE TABLE error_metrics, burden_results, forecasts, peak_results, "
                "threshold_results, calibration_trace, model_runs, weather_data, "
                "dengue_cases, regions, data_sources RESTART IDENTITY CASCADE"
            )
        )


def test_alembic_migration_up_and_down() -> None:
    """Verify Alembic migration upgrades cleanly, downgrades to base, and re-upgrades."""
    url = _get_test_db_url()
    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", url)

    command.downgrade(cfg, "base")
    eng = create_engine(url, future=True)
    assert inspect(eng).get_table_names() == ["alembic_version"]

    command.upgrade(cfg, "head")
    tables = set(inspect(eng).get_table_names())
    expected = {
        "data_sources",
        "regions",
        "dengue_cases",
        "weather_data",
        "model_runs",
        "calibration_trace",
        "threshold_results",
        "peak_results",
        "forecasts",
        "burden_results",
        "error_metrics",
    }
    assert expected.issubset(tables)
    eng.dispose()


def test_constraints_reject_bad_rows(pg_engine) -> None:
    """PostgreSQL CHECK and UNIQUE constraints must reject invalid observations and metrics."""
    _clean_db(pg_engine)
    factory = sessionmaker(bind=pg_engine, autoflush=False, expire_on_commit=False)

    with factory() as s:
        load_processed_weekly_data(s)
        s.commit()

    with factory() as s:
        reg = s.execute(select(Region).limit(1)).scalar_one()
        # Negative reported_cases -> IntegrityError
        s.add(
            DengueCase(
                region_id=reg.id,
                week_start=date(2099, 1, 5),
                reported_cases=-5.0,
                is_interpolated=False,
                case_definition="Confirmed",
                source_id="opendengue_v1_4",
            )
        )
        with pytest.raises(IntegrityError):
            s.commit()
        s.rollback()

        # Humidity > 100 -> IntegrityError
        s.add(
            WeatherData(
                region_id=reg.id,
                week_start=date(2099, 1, 5),
                avg_temp=28.0,
                rainfall=10.0,
                humidity=120.0,
                is_interpolated=False,
                source_id="nasa_power_karachi",
            )
        )
        with pytest.raises(IntegrityError):
            s.commit()
        s.rollback()

        # Horizon > 12 -> IntegrityError
        run = ModelRun(
            run_id="bad_metric_run",
            region_id=reg.id,
            run_type="backtest",
            status="completed",
            method="test",
            step_h=0.25,
            code_version="0.1.0",
            params={},
        )
        run.error_metrics.append(
            ErrorMetric(
                horizon_weeks=13,
                mae=1.0,
                rmse=1.0,
                relative_error=None,
                method="climatology",
            )
        )
        s.add(run)
        with pytest.raises(IntegrityError):
            s.commit()
        s.rollback()


def test_real_run_round_trip_reload_idempotent_and_cascade_delete(pg_engine) -> None:
    """Verify idempotent data reload, atomic run persistence, provenance, and cascade delete."""
    _clean_db(pg_engine)
    factory = sessionmaker(bind=pg_engine, autoflush=False, expire_on_commit=False)

    with factory() as s:
        stats1 = load_processed_weekly_data(s)
        s.commit()
        stats2 = load_processed_weekly_data(s)
        s.commit()
        assert stats1["cases_upserted"] == stats2["cases_upserted"]
        total_cases = s.execute(select(DengueCase)).scalars().all()
        assert len(total_cases) == stats1["cases_upserted"]

        reg = s.execute(select(Region).limit(1)).scalar_one()
        df = fetch_weekly_dataframe(s, region_code=reg.code)
        fc = forecast(df, origin="2013-09-02", horizon_weeks=4, weather_mode="climatology")
        persist_forecast_run(s, run_id="rt_test_run", region_id=reg.id, fc=fc)
        s.commit()

        loaded_run = s.execute(
            select(ModelRun).where(ModelRun.run_id == "rt_test_run")
        ).scalar_one()
        assert loaded_run.beta0 == pytest.approx(fc.calibration.beta0)
        assert len(loaded_run.forecasts) == 4
        assert len(loaded_run.calibration_traces) == len(fc.calibration.trace)

        # Trace back to data sources via region -> dengue_cases -> source_id
        case_sources = {c.source_id for c in total_cases}
        assert "opendengue_v1_4" in case_sources

        # Cascade delete removes child rows
        s.delete(loaded_run)
        s.commit()
        rem_fc = s.execute(
            select(ForecastRow).where(ForecastRow.run_id == "rt_test_run")
        ).scalars().all()
        rem_tr = s.execute(
            select(CalibrationTrace).where(CalibrationTrace.run_id == "rt_test_run")
        ).scalars().all()
        assert rem_fc == []
        assert rem_tr == []


def test_api_empty_database_behaviour(pg_engine) -> None:
    """Empty database returns 200 on /health and clean 404/409 problem+json on data endpoints."""
    _clean_db(pg_engine)
    factory = sessionmaker(bind=pg_engine, autoflush=False, expire_on_commit=False)
    app = create_app()

    def override_db():
        s = factory()
        try:
            yield s
            s.commit()
        finally:
            s.close()

    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)

    r_health = client.get("/api/v1/health")
    assert r_health.status_code == 200
    assert r_health.json()["database"] == "connected"

    r_fc = client.get("/api/v1/forecast/latest")
    assert r_fc.status_code == 404
    assert r_fc.headers["content-type"].startswith("application/problem+json")

    r_sim = client.post("/api/v1/simulate", json={"method": "rk4", "step_h": 0.25})
    assert r_sim.status_code == 409

    r_risk = client.get("/api/v1/risk/current")
    assert r_risk.status_code == 404


def test_api_contract_and_validation(pg_engine) -> None:
    """Contract tests comparing API outputs to direct engine calls + 422 validation."""
    _clean_db(pg_engine)
    factory = sessionmaker(bind=pg_engine, autoflush=False, expire_on_commit=False)

    with factory() as s:
        load_processed_weekly_data(s)
        s.commit()
        reg = s.execute(select(Region).limit(1)).scalar_one()
        df = fetch_weekly_dataframe(s, region_code=reg.code)
        fc = forecast(df, origin="2014-09-01", horizon_weeks=8, weather_mode="climatology")
        persist_forecast_run(s, run_id="api_fc_run", region_id=reg.id, fc=fc)
        cache_files = sorted(DEFAULT_BACKTEST_DIR.glob("backtest_*.json"))
        if cache_files:
            import json

            bt_payload = json.loads(cache_files[0].read_text(encoding="utf-8"))
            persist_backtest_summary(
                s, run_id="api_bt_run", region_id=reg.id, backtest_payload=bt_payload
            )
        s.commit()

    app = create_app()

    def override_db():
        s = factory()
        try:
            yield s
            s.commit()
        finally:
            s.close()

    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)

    assert client.get("/api/v1/regions").status_code == 200
    assert len(client.get("/api/v1/data/cases").json()) > 100
    assert len(client.get("/api/v1/data/weather").json()) > 100
    assert client.get("/api/v1/data/quality").status_code == 200
    assert client.get("/api/v1/solver-study").status_code == 200

    # Calibration endpoints
    cal_r = client.get("/api/v1/calibration/api_fc_run")
    assert cal_r.status_code == 200
    assert cal_r.json()["beta0"] == pytest.approx(fc.calibration.beta0)
    tr_r = client.get("/api/v1/calibration/api_fc_run/trace")
    assert tr_r.status_code == 200
    assert len(tr_r.json()) == len(fc.calibration.trace)

    # Forecast latest & live POST /forecast
    lat_r = client.get("/api/v1/forecast/latest")
    assert lat_r.status_code == 200
    assert len(lat_r.json()["forecasts"]) == 8

    live_fc = client.post(
        "/api/v1/forecast",
        json={"origin": "2014-09-01", "horizon_weeks": 8, "weather_mode": "climatology"},
    )
    assert live_fc.status_code == 200
    assert live_fc.json()["predicted_cases"] == pytest.approx(fc.predicted_cases.tolist())

    # Simulate, Peak, Burden, Scenario, Thresholds
    assert client.post("/api/v1/simulate", json={"origin": "2013-06-03"}).status_code == 200
    assert client.post("/api/v1/peak", json={"origin": "2013-06-03"}).status_code == 200
    assert client.post("/api/v1/burden", json={"origin": "2013-06-03"}).status_code == 200
    assert client.post("/api/v1/scenario", json={"origin": "2013-06-03"}).status_code == 200

    th_r = client.post("/api/v1/thresholds", json={"beta0": 0.9})
    assert th_r.status_code == 200
    direct_th = analyze_thresholds(
        load_model_parameters().__class__(
            **{**load_model_parameters().__dict__, "beta0": 0.9}
        )
    )
    assert th_r.json()["t_low_c"] == pytest.approx(direct_th.t_low_c)

    # Risk & Backtest
    assert client.get("/api/v1/risk/current").status_code == 200
    assert client.get("/api/v1/backtest/summary").status_code == 200

    # Methods endpoints match direct engines
    gs_r = client.post("/api/v1/methods/golden-section", json={"a": 0.0, "b": 6.0})
    assert gs_r.status_code == 200
    assert gs_r.json()["x_opt"] == pytest.approx(
        golden_section_search(lambda x: (x - 3.0) ** 2 + 1.0, 0.0, 6.0, tol=1e-5).x_opt
    )

    bi_r = client.post("/api/v1/methods/bisection", json={"a": 1.0, "b": 2.0})
    assert bi_r.status_code == 200
    assert bi_r.json()["root"] == pytest.approx(
        bisection(lambda x: x**3 - x - 2.0, 1.0, 2.0, tol=1e-6).root
    )

    nw_r = client.post("/api/v1/methods/newton", json={"x0": 1.5})
    assert nw_r.status_code == 200
    assert nw_r.json()["root"] == pytest.approx(
        newton_raphson(lambda x: x**3 - x - 2.0, lambda x: 3.0 * x**2 - 1.0, 1.5, tol=1e-8).root
    )

    ip_r = client.post(
        "/api/v1/methods/interpolation",
        json={"x": [0.0, 1.0, 2.0], "y": [0.0, 2.0, 4.0], "xq": [0.5, 1.5]},
    )
    assert ip_r.status_code == 200
    assert ip_r.json()["values"] == pytest.approx([1.0, 3.0])

    ig_r = client.post(
        "/api/v1/methods/integration",
        json={"x": [0.0, 1.0, 2.0], "y": [0.0, 1.0, 4.0], "rule": "simpson_composite"},
    )
    assert ig_r.status_code == 200
    assert ig_r.json()["value"] == pytest.approx(
        simpson_composite([0.0, 1.0, 2.0], [0.0, 1.0, 4.0]).value
    )

    # Peak bisection: the incidence peak can sit on a weekly-forcing knot (no smooth sign
    # change); the continuous prevalence peak is then still bisected and checked vs brentq.
    pk_r = client.post(
        "/api/v1/methods/peak-bisection",
        json={"origin": "2013-08-26", "horizon_weeks": 20, "tol": 1e-6},
    )
    assert pk_r.status_code == 200
    pk = pk_r.json()
    assert pk["status"] == "peak_found"
    assert isinstance(pk["peak_at_knot"], bool)
    assert pk["peak_at_knot"] == (len(pk["trace"]) == 0)
    prev = pk["prevalence"]
    assert prev["status"] == "peak_found"
    assert len(prev["trace"]) > 0
    assert prev["abs_diff_vs_scipy"] < 1e-4
    assert abs(prev["peak_week"] - pk["peak_week"]) < 1.0

    # 422 validation checks
    assert client.post("/api/v1/simulate", json={"step_h": 0.3}).status_code == 422
    assert client.post("/api/v1/forecast", json={"horizon_weeks": 2}).status_code == 422
    assert client.post("/api/v1/burden", json={"capacity_per_week": -10.0}).status_code == 422
    assert client.post("/api/v1/scenario", json={"temp_delta_c": 50.0}).status_code == 422


def test_api_contains_no_hardcoded_numeric_data_arrays() -> None:
    """AST guard: api/ must not contain hardcoded numeric data arrays (length >= 4)."""
    api_dir = Path("src/dengue_ews/api")
    for py_file in api_dir.glob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.List | ast.Tuple) and len(node.elts) >= 4:
                all_num = all(
                    isinstance(el, ast.Constant) and isinstance(el.value, int | float)
                    for el in node.elts
                )
                assert not all_num, f"Hardcoded numeric array found in {py_file}"
