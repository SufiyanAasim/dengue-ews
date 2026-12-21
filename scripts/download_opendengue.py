"""Idempotent downloader for OpenDengue (Figshare V1.4 / Version 6)."""

from __future__ import annotations

import requests

from dengue_ews.data.manifest import RAW_DIR, download_idempotent

FIGSHARE_ARTICLE_API = "https://api.figshare.com/v2/articles/24259573"
OPENDENGUE_LICENCE = "CC-BY-4.0 (OpenDengue / Figshare DOI: 10.6084/m9.figshare.24259573)"


def main() -> None:
    resp = requests.get(FIGSHARE_ARTICLE_API, timeout=30)
    resp.raise_for_status()
    article = resp.json()
    dest_dir = RAW_DIR / "opendengue"

    for file_info in article.get("files", []):
        name = file_info["name"]
        url = file_info["download_url"]
        dest = dest_dir / name
        entry = download_idempotent(
            url,
            dest,
            source="opendengue_figshare",
            licence=OPENDENGUE_LICENCE,
            timeout=180,
        )
        print(
            f"[opendengue] {name} -> {entry['size_bytes']} bytes "
            f"(sha256={entry['sha256'][:12]}...)"
        )


if __name__ == "__main__":
    main()
