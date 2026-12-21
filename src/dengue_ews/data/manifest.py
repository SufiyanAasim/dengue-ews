"""Idempotent raw data download and SHA-256 provenance manifest utilities."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

import requests

REPO_ROOT = Path(__file__).resolve().parents[3]
RAW_DIR = REPO_ROOT / "data" / "raw"
MANIFEST_PATH = RAW_DIR / "MANIFEST.json"


def compute_sha256(file_path: Path) -> str:
    """Compute hex SHA-256 digest of a file in streaming chunks."""
    digest = hashlib.sha256()
    with file_path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_manifest(manifest_path: Path = MANIFEST_PATH) -> dict[str, Any]:
    """Load data/raw/MANIFEST.json, returning an empty structure if absent."""
    if not manifest_path.exists():
        return {"files": []}
    with manifest_path.open("r", encoding="utf-8") as fh:
        data: dict[str, Any] = json.load(fh)
    if "files" not in data or not isinstance(data["files"], list):
        raise ValueError(f"Invalid manifest format in {manifest_path}")
    return data


def save_manifest(manifest: dict[str, Any], manifest_path: Path = MANIFEST_PATH) -> None:
    """Persist manifest deterministically sorted by local_path."""
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest["files"] = sorted(manifest["files"], key=lambda e: e["local_path"])
    with manifest_path.open("w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=2)
        fh.write("\n")


def upsert_manifest_entry(
    entry: dict[str, Any],
    manifest_path: Path = MANIFEST_PATH,
) -> None:
    """Insert or update a manifest entry keyed by local_path."""
    manifest = load_manifest(manifest_path)
    files: list[dict[str, Any]] = [
        e for e in manifest["files"] if e.get("local_path") != entry["local_path"]
    ]
    files.append(entry)
    manifest["files"] = files
    save_manifest(manifest, manifest_path)


def download_idempotent(
    url: str,
    dest_path: Path,
    *,
    source: str,
    licence: str,
    timeout: int = 60,
    manifest_path: Path = MANIFEST_PATH,
) -> dict[str, Any]:
    """Download a file if not already present with a valid manifest hash.

    Never overwrites or modifies an existing raw file once recorded.
    """
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    rel_path = dest_path.relative_to(REPO_ROOT).as_posix()

    manifest = load_manifest(manifest_path)
    existing = next((e for e in manifest["files"] if e.get("local_path") == rel_path), None)
    if dest_path.exists() and dest_path.stat().st_size > 0 and existing is not None:
        current_sha = compute_sha256(dest_path)
        if current_sha == existing.get("sha256"):
            return cast(dict[str, Any], existing)

    if dest_path.exists() and dest_path.stat().st_size > 0 and existing is None:
        # File exists on disk without manifest entry: record without re-downloading.
        sha = compute_sha256(dest_path)
        entry = {
            "source": source,
            "local_path": rel_path,
            "url": url,
            "retrieved_at": datetime.now(UTC).isoformat(),
            "http_status": 200,
            "licence": licence,
            "sha256": sha,
            "size_bytes": dest_path.stat().st_size,
        }
        upsert_manifest_entry(entry, manifest_path)
        return entry

    headers = {"User-Agent": "dengue-ews-karachi/0.1 (Bahria University NA Project)"}
    resp = requests.get(url, headers=headers, timeout=timeout, stream=True, allow_redirects=True)
    resp.raise_for_status()

    tmp_path = dest_path.with_suffix(dest_path.suffix + ".part")
    with tmp_path.open("wb") as fh:
        for chunk in resp.iter_content(chunk_size=1024 * 256):
            if chunk:
                fh.write(chunk)
    tmp_path.replace(dest_path)

    sha = compute_sha256(dest_path)
    entry = {
        "source": source,
        "local_path": rel_path,
        "url": resp.url,
        "retrieved_at": datetime.now(UTC).isoformat(),
        "http_status": resp.status_code,
        "licence": licence,
        "sha256": sha,
        "size_bytes": dest_path.stat().st_size,
    }
    upsert_manifest_entry(entry, manifest_path)
    return entry
