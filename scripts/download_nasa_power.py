"""Idempotent downloader for NASA POWER daily meteorology for Karachi (24.86 N, 67.01 E)."""

from __future__ import annotations

from dengue_ews.data.manifest import RAW_DIR, download_idempotent

NASA_POWER_URL = (
    "https://power.larc.nasa.gov/api/temporal/daily/point"
    "?parameters=T2M,PRECTOTCORR,RH2M"
    "&community=AG"
    "&longitude=67.01"
    "&latitude=24.86"
    "&start=19810101"
    "&end=20261209"
    "&format=CSV"
)
NASA_POWER_LICENCE = "Public Domain / NASA Earth Science Data (CC0 / Open Data)"


def main() -> None:
    dest = RAW_DIR / "nasa_power" / "karachi_daily_1981_2026.csv"
    entry = download_idempotent(
        NASA_POWER_URL,
        dest,
        source="nasa_power",
        licence=NASA_POWER_LICENCE,
        timeout=120,
    )
    print(
        f"[nasa_power] {dest.name} -> {entry['size_bytes']} bytes "
        f"(sha256={entry['sha256'][:12]}...)"
    )


if __name__ == "__main__":
    main()
