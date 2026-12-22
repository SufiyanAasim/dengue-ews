"""/api/v1/regional endpoints and the regional loader, on a real PostgreSQL database."""

from __future__ import annotations

import os

import pytest
import requests
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.orm import sessionmaker

from dengue_ews.api.app import create_app
from dengue_ews.api.routes import get_db
from dengue_ews.config import get_settings
from dengue_ews.data import weather_live
from dengue_ews.db.loaders import load_processed_weekly_data
from dengue_ews.db.models import DengueCase
from dengue_ews.db.regional import load_regional_data

BASE = "/api/v1/regional"


@pytest.fixture(scope="module")
def factory():
    url = os.environ.get("TEST_DATABASE_URL") or get_settings().database_url
    engine = create_engine(url, future=True)
    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", url)
    command.upgrade(cfg, "head")
    with engine.begin() as conn:
        conn.execute(text("TRUNCATE TABLE regions, data_sources RESTART IDENTITY CASCADE"))
    make = sessionmaker(bind=engine, expire_on_commit=False)
    with make() as s:
        load_processed_weekly_data(s)
        load_regional_data(s)
        s.commit()
    yield make
    engine.dispose()


@pytest.fixture(scope="module")
def client(factory):
    app = create_app(rate_limit_per_minute=10_000)

    def _db():
        with factory() as s:
            yield s

    app.dependency_overrides[get_db] = _db
    with TestClient(app) as c:
        yield c


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """Weather requests fail unless a test provides an answer."""
    weather_live._cache.clear()

    def refuse(*_args, **_kwargs):
        raise requests.ConnectionError("no network in tests")

    monkeypatch.setattr(weather_live.requests, "get", refuse)


def test_loading_twice_changes_nothing(factory) -> None:
    with factory() as s:
        before = s.scalar(select(func.count()).select_from(DengueCase))
        load_regional_data(s)
        s.commit()
        assert s.scalar(select(func.count()).select_from(DengueCase)) == before


def test_national_endpoints_stay_national(client) -> None:
    national = client.get("/api/v1/data/cases").json()
    assert len({r["week_start"] for r in national}) == len(national)
    assert client.get("/api/v1/regions").json()[0]["code"] == "pakistan_national"
    kp = client.get("/api/v1/data/cases?region=kp").json()
    assert kp and {r["source_id"] for r in kp} == {"nih_idsr"}


def test_outlook(client) -> None:
    body = client.get(f"{BASE}/outlook").json()
    assert [r["region"] for r in body["regions"]] == ["sindh", "kp", "balochistan", "islamabad"]
    assert [r["basis"] for r in body["regions"]] == ["model", "model", "model", "trial"]
    (punjab,) = body["reference"]
    season = punjab["last_season"]
    assert punjab["region"] == "punjab" and punjab["last_reported_week"] == "2025-03-31"
    assert season["years_back"] == 2 and len(season["weeks"]) == 12
    # The counts printed in the bulletins of that season, not estimates
    reported = client.get("/api/v1/data/cases?region=punjab").json()
    by_week = {r["week_start"]: r["reported_cases"] for r in reported}
    assert all(by_week[w["reported_in"]] == w["cases"] for w in season["weeks"])
    for r in body["regions"]:
        assert len(r["forecast"]) == 12
        assert r["warning"] in {"none", "watch", "alert", "warning"}
        assert 0 <= r["high_chance"] <= 1
        for p in r["forecast"]:
            assert p["lower"] <= p["cases"] <= p["upper"]
            assert p["reported"] is None


def test_forecast_from_a_past_week_shows_what_happened(client) -> None:
    r = client.post(f"{BASE}/forecast", json={"region": "kp", "origin": "2026-08-31"}).json()
    assert r["origin"] == "2026-08-31" and r["current_cases"] == 260
    assert r["forecast"][2]["reported"] == 1150
    assert r["recent"][-1] == {"week_start": "2026-08-31", "cases": 260.0}
    short = client.post(f"{BASE}/forecast", json={"region": "sindh", "horizon_weeks": 4}).json()
    assert len(short["forecast"]) == 4


@pytest.mark.parametrize(
    ("body", "code"),
    [
        ({"region": "atlantis"}, 404),
        ({"region": "punjab"}, 422),
        ({"region": "kp", "origin": "2026-09-01"}, 422),
        ({"region": "kp", "origin": "2020-01-06"}, 422),
        ({"region": "kp", "horizon_weeks": 13}, 422),
    ],
)
def test_forecast_rejects_bad_requests(client, body, code) -> None:
    assert client.post(f"{BASE}/forecast", json=body).status_code == code


def test_series_keeps_unreported_weeks_empty(client) -> None:
    body = client.get(f"{BASE}/series?region=punjab").json()
    assert len(body["weeks"]) == len(body["cases"]) == len(body["temperature"])
    assert body["cases"].count(None) > 100


def test_evaluation_and_quality(client) -> None:
    body = client.get(f"{BASE}/evaluation?region=sindh").json()
    assert body["selected"] == "seasonal_growth" and "paths" not in body
    assert body["candidates"]["chosen_model"] == "seasonal_growth"
    assert client.get(f"{BASE}/evaluation?region=islamabad").json()["host_vector"] is None
    assert set(body["all"]) == {"1-4", "5-8", "9-12"}
    assert client.get(f"{BASE}/quality").json()["bulletins_read"] >= 209


def test_districts(client) -> None:
    body = client.get(f"{BASE}/districts?region=sindh&week=2025-10-27").json()
    assert body["karachi"]["cases"] == 182
    assert client.get(f"{BASE}/districts?region=sindh&week=2025-06-02").status_code == 404
    assert client.get(f"{BASE}/districts?region=punjab").json()["weeks"] == []


def test_environment_without_and_with_a_weather_service(client, monkeypatch) -> None:
    body = client.get(f"{BASE}/environment?region=kp").json()
    assert body["forecast"]["available"] is False and body["forecast"]["days"] == []
    assert len(body["observed"]) == 52 and 25 < body["best_temperature"] < 33

    class Answer:
        def raise_for_status(self) -> None: ...

        def json(self):
            day = {"time": ["2026-12-22", "2026-12-23"]}
            return {"daily": day | {f: [30.0, None] for f in weather_live.FIELDS}}

    weather_live._cache.clear()
    monkeypatch.setattr(weather_live.requests, "get", lambda *a, **k: Answer())
    live = client.get(f"{BASE}/environment?region=kp").json()["forecast"]
    assert live["available"] and len(live["days"]) == 1  # days without a value are left out
    assert live["days"][0]["suitability"] > 90
