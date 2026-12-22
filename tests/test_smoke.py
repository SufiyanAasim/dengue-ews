"""Smoke tests verifying package skeleton and core imports."""

from __future__ import annotations

import dengue_ews
import dengue_ews.api
import dengue_ews.data
import dengue_ews.db
import dengue_ews.forecast
import dengue_ews.model
import dengue_ews.numerics


def test_package_version_and_subpackages() -> None:
    """Verify top-level package version and all subpackage imports succeed."""
    assert dengue_ews.__version__ == "4.0.0"
    for mod in (
        dengue_ews.numerics,
        dengue_ews.model,
        dengue_ews.data,
        dengue_ews.forecast,
        dengue_ews.db,
        dengue_ews.api,
    ):
        assert mod.__name__.startswith("dengue_ews.")


def test_root_redirects_to_api_docs() -> None:
    """GET / has no page of its own and redirects to the interactive docs."""
    from fastapi.testclient import TestClient

    from dengue_ews.api.app import create_app

    with TestClient(create_app(), follow_redirects=False) as client:
        r = client.get("/")
    assert r.status_code == 307
    assert r.headers["location"] == "/docs"
