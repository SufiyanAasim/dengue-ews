"""Download daily NASA POWER weather for the points that stand for each region.

The file name carries the last day requested, so every refresh keeps the earlier download
unchanged. NASA POWER is a few days behind today; missing days come back as -999.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

from dengue_ews.data.manifest import (
    RAW_DIR,
    download_file,
    load_manifest,
    upsert_manifest_entries,
)
from dengue_ews.data.regions import WEATHER_POINTS, WeatherPoint

START = "20100101"
VARIABLES = "T2M,T2M_MIN,T2M_MAX,PRECTOTCORR,RH2M,WS2M"
LICENCE = "Public Domain / NASA Earth Science Data (CC0 / Open Data)"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--end", default=(datetime.now(UTC) - timedelta(days=1)).strftime("%Y%m%d"))
    end = parser.parse_args().end
    recorded = {e["local_path"]: e for e in load_manifest()["files"]}

    def fetch(point: WeatherPoint) -> dict[str, object]:
        name = f"{point.code}_daily_{START}_{end}.csv"
        url = (
            "https://power.larc.nasa.gov/api/temporal/daily/point"
            f"?parameters={VARIABLES}&community=AG&longitude={point.lon}&latitude={point.lat}"
            f"&start={START}&end={end}&format=CSV"
        )
        return download_file(
            url,
            RAW_DIR / "nasa_power_regional" / name,
            source="nasa_power_regional",
            licence=LICENCE,
            timeout=180,
            recorded=recorded.get(f"data/raw/nasa_power_regional/{name}"),
        )

    with ThreadPoolExecutor(3) as pool:
        entries = list(pool.map(fetch, WEATHER_POINTS.values()))
    upsert_manifest_entries(entries)
    for e in entries:
        print(e["local_path"], e["size_bytes"])


if __name__ == "__main__":
    main()
