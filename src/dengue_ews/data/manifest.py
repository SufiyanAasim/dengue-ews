"""Idempotent raw data download and SHA-256 provenance manifest utilities."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlsplit, urlunsplit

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


def upsert_manifest_entries(
    entries: list[dict[str, Any]],
    manifest_path: Path = MANIFEST_PATH,
) -> None:
    """Insert or update manifest entries keyed by local_path."""
    manifest = load_manifest(manifest_path)
    new_paths = {e["local_path"] for e in entries}
    kept = [e for e in manifest["files"] if e.get("local_path") not in new_paths]
    manifest["files"] = kept + entries
    save_manifest(manifest, manifest_path)


def strip_signature(url: str) -> str:
    """Drop the query of a signed storage link: it holds temporary credentials of the publisher."""
    parts = urlsplit(url)
    names = {name.lower() for name, _ in parse_qsl(parts.query, keep_blank_values=True)}
    signed = any(n.startswith("x-amz-") or n in {"awsaccesskeyid", "signature"} for n in names)
    return urlunsplit(parts._replace(query="")) if signed else url


def download_file(
    url: str,
    dest_path: Path,
    *,
    source: str,
    licence: str,
    timeout: int = 60,
    recorded: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Fetch a raw file if needed and return its manifest entry.

    ``recorded`` is the file's current manifest entry, if any: a file whose checksum still
    matches is not downloaded again. The manifest itself is neither read nor written here, so
    this can run in several threads.
    """
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    rel_path = dest_path.relative_to(REPO_ROOT).as_posix()
    present = dest_path.exists() and dest_path.stat().st_size > 0
    final_url, status = url, 200
    if present:
        sha = compute_sha256(dest_path)
        if recorded is not None and sha == recorded.get("sha256"):
            return recorded
    if not present or recorded is not None:
        headers = {"User-Agent": "python-requests (research data download)"}
        resp = requests.get(url, headers=headers, timeout=timeout, stream=True)
        resp.raise_for_status()
        final_url, status = strip_signature(resp.url), resp.status_code
        tmp_path = dest_path.with_suffix(dest_path.suffix + ".part")
        with tmp_path.open("wb") as fh:
            for chunk in resp.iter_content(chunk_size=1024 * 256):
                if chunk:
                    fh.write(chunk)
        tmp_path.replace(dest_path)
    return {
        "source": source,
        "local_path": rel_path,
        "url": final_url,
        "retrieved_at": datetime.now(UTC).isoformat(),
        "http_status": status,
        "licence": licence,
        "sha256": compute_sha256(dest_path),
        "size_bytes": dest_path.stat().st_size,
    }


def download_idempotent(
    url: str,
    dest_path: Path,
    *,
    source: str,
    licence: str,
    timeout: int = 60,
    manifest_path: Path = MANIFEST_PATH,
) -> dict[str, Any]:
    """Download a raw file if needed and record it in the manifest."""
    rel_path = dest_path.relative_to(REPO_ROOT).as_posix()
    files = load_manifest(manifest_path)["files"]
    recorded = next((e for e in files if e.get("local_path") == rel_path), None)
    entry = download_file(
        url, dest_path, source=source, licence=licence, timeout=timeout, recorded=recorded
    )
    upsert_manifest_entries([entry], manifest_path)
    return entry
