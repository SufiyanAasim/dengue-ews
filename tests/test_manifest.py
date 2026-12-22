"""Tests verifying raw data provenance manifest integrity and D1 study_config."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from dengue_ews.data.manifest import (
    MANIFEST_PATH,
    RAW_DIR,
    REPO_ROOT,
    compute_sha256,
    load_manifest,
    strip_signature,
)

IGNORED_RAW_FILES = frozenset({"MANIFEST.json", ".gitkeep"})


def test_manifest_hashes_match_files_on_disk() -> None:
    """Every manifest entry must match its file's size and SHA-256 on disk."""
    assert MANIFEST_PATH.exists(), "data/raw/MANIFEST.json is missing"
    manifest = load_manifest(MANIFEST_PATH)
    entries = manifest["files"]
    assert len(entries) > 0, "MANIFEST.json has no recorded files"

    # Raw files are not version-controlled (licences/size); verify whichever are present.
    present = [e for e in entries if (REPO_ROOT / e["local_path"]).exists()]
    if not present:
        pytest.skip("No raw data files downloaded; run the scripts/download_*.py scripts")
    for entry in present:
        rel_path = entry["local_path"]
        file_path = REPO_ROOT / rel_path
        assert file_path.stat().st_size == entry["size_bytes"], (
            f"Size mismatch for {rel_path}"
        )
        assert compute_sha256(file_path) == entry["sha256"], (
            f"SHA-256 mismatch for {rel_path}"
        )


def test_no_raw_file_lacks_manifest_entry() -> None:
    """Every data file under data/raw/ must be registered in MANIFEST.json."""
    manifest = load_manifest(MANIFEST_PATH)
    recorded = {e["local_path"] for e in manifest["files"]}

    disk_files: set[str] = set()
    for p in RAW_DIR.rglob("*"):
        if p.is_file() and p.name not in IGNORED_RAW_FILES and not p.name.endswith(".part"):
            disk_files.add(p.relative_to(REPO_ROOT).as_posix())

    untracked = sorted(disk_files - recorded)
    assert not untracked, f"Raw files missing from MANIFEST.json: {untracked}"


def test_study_config_d1_selection_present() -> None:
    """Verify data/processed/study_config.json records the D1 selection."""
    cfg_path = Path(REPO_ROOT) / "data" / "processed" / "study_config.json"
    assert cfg_path.exists(), "data/processed/study_config.json is missing"
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    for key in (
        "d1_selected_option",
        "region",
        "temporal_resolution",
        "case_definition",
        "weather_proxy",
        "limitation_statement",
    ):
        assert key in cfg and cfg[key], f"Missing or empty study_config field: {key}"


def test_signed_download_links_are_stored_without_credentials() -> None:
    """Temporary credentials of a storage provider must not end up in the public manifest."""
    plain = "https://bucket.s3.amazonaws.com/file.zip"
    for query in ("AWSAccessKeyId=x&Signature=y", "X-Amz-Credential=x&X-Amz-Signature=y"):
        assert strip_signature(f"{plain}?{query}") == plain
    normal = "https://power.larc.nasa.gov/api?start=20100101&format=CSV"
    assert strip_signature(normal) == normal
    urls = [entry["url"].lower() for entry in load_manifest()["files"]]
    assert not [u for u in urls if "accesskeyid" in u or "x-amz-" in u]
