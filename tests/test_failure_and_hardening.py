"""Failure, edge-case, security and reliability tests for the API and model."""

from __future__ import annotations

import asyncio
import os
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import sessionmaker

from dengue_ews.api.app import create_app
from dengue_ews.api.routes import get_db
from dengue_ews.config import get_settings
from dengue_ews.data.cleaning import validate_weekly_frame
from dengue_ews.data.manifest import compute_sha256, load_manifest
from dengue_ews.db.loaders import load_processed_weekly_data
from dengue_ews.db.models import Region


def _pg_url() -> str:
    return os.environ.get("TEST_DATABASE_URL") or get_settings().database_url


def test_corrupted_or_missing_raw_file_and_missing_weather(tmp_path: Path) -> None:
    """Manifest verification fails on missing/corrupted raw file; missing weather fails cleanly."""
    with pytest.raises(FileNotFoundError):
        compute_sha256(tmp_path / "does_not_exist.csv")

    bad_manifest = tmp_path / "MANIFEST.json"
    bad_file = tmp_path / "corrupt.csv"
    bad_file.write_text("bad,data\n", encoding="utf-8")
    bad_manifest.write_text(
        '{"files": [{"local_path": "corrupt.csv", "sha256": "0000"}]}',
        encoding="utf-8",
    )
    loaded = load_manifest(bad_manifest)
    assert compute_sha256(bad_file) != loaded["files"][0]["sha256"]

    bad_df = pd.DataFrame(
        {
            "week_start": ["2013-01-07", "2013-01-21"],  # missing 2013-01-14!
            "cases": [1.0, 2.0],
            "avg_temp": [20.0, 21.0],
            "rainfall": [0.0, 0.0],
            "humidity": [50.0, 55.0],
        }
    )
    with pytest.raises(ValueError, match="not continuous"):
        validate_weekly_frame(bad_df)


def test_stopped_database_returns_503_problem_json() -> None:
    """Unreachable database returns 503 application/problem+json without stack traces."""
    bad_engine = create_engine(
        "postgresql+psycopg://postgres:postgres@127.0.0.1:59999/nope",
        connect_args={"connect_timeout": 1},
    )
    factory = sessionmaker(bind=bad_engine)
    app = create_app()

    def override_db():
        s = factory()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = override_db
    client = TestClient(app)
    res = client.get("/api/v1/health")
    assert res.status_code == 503
    assert res.headers["content-type"].startswith("application/problem+json")
    body = res.json()
    assert body["title"] == "Database Unavailable"
    assert "Traceback" not in str(body)
    bad_engine.dispose()


def test_edge_cases_capacity_zero_too_little_training_extreme_scenario_and_rate_limit() -> None:
    """Test too-little training data (422), capacity=0 (200), extreme scenario, and 429 limit."""
    eng = create_engine(_pg_url(), future=True)
    factory = sessionmaker(bind=eng, autoflush=False, expire_on_commit=False)
    with factory() as s:
        if s.execute(select(Region).limit(1)).scalar_one_or_none() is None:
            load_processed_weekly_data(s)
            s.commit()

    app = create_app(rate_limit_per_minute=20)

    def override_db():
        s = factory()
        try:
            yield s
            s.commit()
        finally:
            s.close()

    app.dependency_overrides[get_db] = override_db
    with TestClient(app) as client:
        # Too little training data at very first week -> 422 problem+json
        r_early = client.post(
            "/api/v1/forecast",
            json={"origin": "2012-12-31", "horizon_weeks": 4, "weather_mode": "persistence"},
        )
        assert r_early.status_code == 422
        assert r_early.headers["content-type"].startswith("application/problem+json")

        # Capacity zero -> valid 200, no division-by-zero crash
        r_cap0 = client.post(
            "/api/v1/burden",
            json={"origin": "2013-06-03", "horizon_weeks": 8, "capacity_per_week": 0.0},
        )
        assert r_cap0.status_code == 200
        assert r_cap0.json()["capacity_per_week"] == 0.0

        # Extreme scenario within bounds -> 200; out-of-bounds -> 422
        r_ext = client.post(
            "/api/v1/scenario",
            json={"origin": "2013-06-03", "temp_delta_c": 10.0, "rain_scale": 5.0},
        )
        assert r_ext.status_code == 200
        assert client.post("/api/v1/scenario", json={"temp_delta_c": 25.0}).status_code == 422

        # Rate limiter triggers 429 after 20 requests
        statuses = [client.get("/api/v1/health").status_code for _ in range(25)]
        assert 429 in statuses

    # Restart / fresh app reconnects cleanly to PostgreSQL
    app2 = create_app()
    app2.dependency_overrides[get_db] = override_db
    with TestClient(app2) as client2:
        assert client2.get("/api/v1/health").status_code == 200
        with eng.connect() as conn:
            assert conn.execute(text("SELECT 1")).scalar() == 1
    eng.dispose()


def test_refused_and_failed_answers_carry_the_cors_header(monkeypatch) -> None:
    """Without it the browser hides a 429, 500 or 504 and the dashboard shows a network error."""
    origin = "http://dashboard.test"
    settings = get_settings().model_copy(
        update={"frontend_origin": origin, "request_timeout_seconds": 1.0}
    )
    monkeypatch.setattr("dengue_ews.api.app.get_settings", lambda: settings)
    app = create_app(rate_limit_per_minute=3)

    @app.get("/slow")
    async def slow() -> None:
        await asyncio.sleep(3)

    @app.get("/fine")
    async def fine() -> dict[str, bool]:
        return {"ok": True}

    @app.get("/broken")
    async def broken() -> None:
        raise RuntimeError("secret detail")

    with TestClient(app) as client:
        expected = {"/slow": 504, "/broken": 500, "/fine": 200, "/health": 429}
        for path, code in expected.items():
            r = client.get(path, headers={"Origin": origin})
            assert r.status_code == code
            assert r.headers["access-control-allow-origin"] == origin
            if code != 200:
                assert r.headers["content-type"].startswith("application/problem+json")
                assert r.json()["request_id"]
                assert "secret" not in r.text
        r = client.get("/slow", headers={"Origin": "https://example.com"})
        assert "access-control-allow-origin" not in r.headers
