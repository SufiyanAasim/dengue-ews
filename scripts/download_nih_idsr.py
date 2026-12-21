"""Download every NIH Pakistan IDSR weekly bulletin listed on the public bulletin page.

Safe to repeat: files already recorded in data/raw/MANIFEST.json are not downloaded again, so
running it later only fetches new weeks. The list itself (week, year, address) is written to
data/interim/nih_idsr_index.csv because the week in a file name is sometimes missing.
"""

from __future__ import annotations

import csv
import html
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote, unquote, urljoin, urlsplit

import requests

from dengue_ews.data.manifest import (
    RAW_DIR,
    REPO_ROOT,
    download_file,
    load_manifest,
    upsert_manifest_entries,
)

NIH_WEEKLY_BULLETIN_URL = "https://www.nih.org.pk/phb/weekly-bulletin"
NIH_LICENCE = "Public Health Surveillance Report (National Institute of Health, Pakistan)"
INDEX_PATH = REPO_ROOT / "data" / "interim" / "nih_idsr_index.csv"
WORKERS = 4  # keep the load on the NIH server low

LINK_RE = re.compile(r"<a\s[^>]*?href=(['\"])(.*?)\1[^>]*>(.*?)</a>", re.I | re.S)


def local_name(url: str) -> str:
    """File name for a bulletin address: original name with spaces replaced."""
    name = unquote(Path(urlsplit(url).path).name).strip()
    return re.sub(r"\s+", "_", name)


def parse_bulletin_index(page: str) -> list[dict[str, str]]:
    """Return week, year, address and file name for each bulletin linked on the page."""
    rows: list[dict[str, str]] = []
    seen: set[str] = set()
    for _, href, label in LINK_RE.findall(page):
        href = re.sub(r"\s*\?.*$", "", html.unescape(href), flags=re.S).strip()
        if not href.lower().endswith(".pdf"):
            continue
        text = re.sub(r"<[^>]+>|\s+", " ", html.unescape(label)).strip()
        m = re.search(r"week\s*[-#]?\s*(\d{1,2})\b.*?(20\d\d)", text, re.I)
        if m is None:
            continue
        url = urljoin(NIH_WEEKLY_BULLETIN_URL, quote(href, safe="/:()%"))
        if url in seen:
            continue
        seen.add(url)
        rows.append(
            {"year": m[2], "epi_week": str(int(m[1])), "file": local_name(url), "url": url,
             "label": text}
        )
    return rows


def main() -> None:
    resp = requests.get(NIH_WEEKLY_BULLETIN_URL, timeout=60)
    resp.raise_for_status()
    rows = parse_bulletin_index(resp.text)
    if not rows:
        raise SystemExit("No bulletins found: the NIH page layout may have changed.")
    INDEX_PATH.parent.mkdir(parents=True, exist_ok=True)
    with INDEX_PATH.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

    dest_dir = RAW_DIR / "nih_idsr"
    recorded = {e["local_path"]: e for e in load_manifest()["files"]}

    def fetch(row: dict[str, str]) -> tuple[str, dict[str, object] | None, str]:
        try:
            entry = download_file(
                row["url"],
                dest_dir / row["file"],
                source="nih_idsr",
                licence=NIH_LICENCE,
                recorded=recorded.get(f"data/raw/nih_idsr/{row['file']}"),
            )
            return row["file"], entry, ""
        except requests.RequestException as exc:
            return row["file"], None, str(exc)

    entries: list[dict[str, object]] = []
    failed: list[str] = []
    with ThreadPoolExecutor(WORKERS) as pool:
        for name, entry, error in pool.map(fetch, rows):
            if entry is None:
                failed.append(f"{name}: {error}")
            else:
                entries.append(entry)
    upsert_manifest_entries(entries)
    print(f"{len(entries)} of {len(rows)} bulletins present")
    for line in failed:
        print("  failed", line)


if __name__ == "__main__":
    main()
