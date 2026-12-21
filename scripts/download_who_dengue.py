"""Idempotent downloader for WHO Global Dengue Observatory report metadata."""

from __future__ import annotations

from dengue_ews.data.manifest import RAW_DIR, download_idempotent

WHO_CRAWLER_REPORT_DATE_URL = (
    "https://raw.githubusercontent.com/DengueGlobalObservatory/WHOGlobal-crawler/main/data/report_date.csv"
)
WHO_LICENCE = "Public WHO Surveillance Metadata (mirrored via DengueGlobalObservatory)"


def main() -> None:
    dest = RAW_DIR / "who_dengue" / "report_date.csv"
    entry = download_idempotent(
        WHO_CRAWLER_REPORT_DATE_URL,
        dest,
        source="who_dengue",
        licence=WHO_LICENCE,
        timeout=60,
    )
    print(
        f"[who_dengue] {dest.name} -> {entry['size_bytes']} bytes "
        f"(sha256={entry['sha256'][:12]}...)"
    )


if __name__ == "__main__":
    main()
