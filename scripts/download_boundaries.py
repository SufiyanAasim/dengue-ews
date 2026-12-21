"""Download the Pakistan administrative boundaries published by OCHA/WFP on HDX."""

from __future__ import annotations

import requests

from dengue_ews.data.manifest import RAW_DIR, download_idempotent

PACKAGE_URL = "https://data.humdata.org/api/3/action/package_show?id=cod-ab-pak"
LICENCE = "CC BY-IGO (OCHA HDX, cod-ab-pak; source WFP Pakistan)"


def main() -> None:
    meta = requests.get(PACKAGE_URL, timeout=60)
    meta.raise_for_status()
    resource = next(r for r in meta.json()["result"]["resources"] if r["format"] == "GeoJSON")
    entry = download_idempotent(
        resource["download_url"],
        RAW_DIR / "hdx_boundaries" / "pak_admin_boundaries.geojson.zip",
        source="hdx_boundaries",
        licence=LICENCE,
        timeout=180,
    )
    print(entry["local_path"], entry["size_bytes"])


if __name__ == "__main__":
    main()
