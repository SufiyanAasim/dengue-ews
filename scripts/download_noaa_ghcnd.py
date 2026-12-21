"""Idempotent downloader for NOAA GHCN-Daily station PKM00041780 (Karachi Jinnah Intl)."""

from __future__ import annotations

from dengue_ews.data.manifest import RAW_DIR, download_idempotent

NOAA_GHCND_URL = (
    "https://www.ncei.noaa.gov/data/global-historical-climatology-network-daily/access/PKM00041780.csv"
)
NOAA_LICENCE = "Public Domain (U.S. Government Work / NOAA NCEI)"


def main() -> None:
    dest = RAW_DIR / "noaa_ghcnd" / "PKM00041780.csv"
    entry = download_idempotent(
        NOAA_GHCND_URL,
        dest,
        source="noaa_ghcnd",
        licence=NOAA_LICENCE,
        timeout=120,
    )
    print(
        f"[noaa_ghcnd] {dest.name} -> {entry['size_bytes']} bytes "
        f"(sha256={entry['sha256'][:12]}...)"
    )


if __name__ == "__main__":
    main()
