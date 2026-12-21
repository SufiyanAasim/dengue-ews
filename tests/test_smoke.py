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
    assert dengue_ews.__version__ == "1.0.0"
    for mod in (
        dengue_ews.numerics,
        dengue_ews.model,
        dengue_ews.data,
        dengue_ews.forecast,
        dengue_ews.db,
        dengue_ews.api,
    ):
        assert mod.__name__.startswith("dengue_ews.")
