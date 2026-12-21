"""Idempotent downloader for NIH Pakistan IDSR Weekly Public Health Bulletin PDFs."""

from __future__ import annotations

import re
from pathlib import Path

import requests

from dengue_ews.data.manifest import RAW_DIR, download_idempotent

NIH_WEEKLY_BULLETIN_URL = "https://www.nih.org.pk/phb/weekly-bulletin"
NIH_LICENCE = "Public Health Surveillance Report (National Institute of Health, Pakistan)"


def discover_bulletin_pdfs() -> list[str]:
    """Scrape direct PDF links from the NIH weekly bulletin page."""
    headers = {"User-Agent": "dengue-ews-karachi/0.1 (Bahria University NA Project)"}
    resp = requests.get(NIH_WEEKLY_BULLETIN_URL, headers=headers, timeout=30)
    resp.raise_for_status()
    pdfs = sorted(set(re.findall(r'https?://[^\s"\'<>]+\.pdf', resp.text, re.I)))
    return [p for p in pdfs if "idsr" in p.lower() or "weekly" in p.lower()]


def main() -> None:
    dest_dir = RAW_DIR / "nih_idsr"
    pdf_urls = discover_bulletin_pdfs()
    print(f"[nih_idsr] Discovered {len(pdf_urls)} bulletin PDFs on {NIH_WEEKLY_BULLETIN_URL}")
    for url in pdf_urls:
        filename = Path(url).name
        dest = dest_dir / filename
        entry = download_idempotent(
            url,
            dest,
            source="nih_idsr",
            licence=NIH_LICENCE,
            timeout=60,
        )
        print(f"  {filename} -> {entry['size_bytes']} bytes (sha256={entry['sha256'][:12]}...)")


if __name__ == "__main__":
    main()
