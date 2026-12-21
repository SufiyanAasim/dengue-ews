"""Turn the HDX boundary file into small SVG outlines for the risk map.

Writes frontend/src/assets/pakistan-map.json: provinces and the districts of Sindh and Khyber
Pakhtunkhwa as SVG paths. Outlines are simplified (Douglas-Peucker) and are for display only.
"""

from __future__ import annotations

import json
import math
import zipfile
from typing import Any

from dengue_ews.data.manifest import RAW_DIR, REPO_ROOT

SOURCE = RAW_DIR / "hdx_boundaries" / "pak_admin_boundaries.geojson.zip"
TARGET = REPO_ROOT / "frontend" / "src" / "assets" / "pakistan-map.json"
PROVINCES = {
    "Sindh": "sindh",
    "Khyber Pakhtunkhwa": "kp",
    "Balochistan": "balochistan",
    "Punjab": "punjab",
    "Islamabad": "islamabad",
    "Azad Kashmir": "ajk",
    "Gilgit Baltistan": "gb",
}
WEST, NORTH, SCALE = 60.8, 37.2, 40.0
SHRINK = math.cos(math.radians(30.0))
Point = tuple[float, float]


def simplify(points: list[Point], tolerance: float) -> list[Point]:
    """Douglas-Peucker line simplification (iterative)."""
    keep = {0, len(points) - 1}
    stack = [(0, len(points) - 1)]
    while stack:
        a, b = stack.pop()
        (x1, y1), (x2, y2) = points[a], points[b]
        dx, dy = x2 - x1, y2 - y1
        length = math.hypot(dx, dy)
        best, where = 0.0, -1
        for i in range(a + 1, b):
            px, py = points[i]
            d = (
                abs(dy * (px - x1) - dx * (py - y1)) / length
                if length
                else math.hypot(px - x1, py - y1)
            )
            if d > best:
                best, where = d, i
        if best > tolerance:
            keep.add(where)
            stack += [(a, where), (where, b)]
    return [points[i] for i in sorted(keep)]


def to_path(geometry: dict[str, Any], tolerance: float, smallest: float) -> tuple[str, Point]:
    """SVG path of the outer rings, and the centre of the largest one."""
    polygons = (
        [geometry["coordinates"]] if geometry["type"] == "Polygon" else geometry["coordinates"]
    )
    parts, centre, largest = [], (0.0, 0.0), -1.0
    for polygon in polygons:
        ring = [
            ((lon - WEST) * SCALE * SHRINK, (NORTH - lat) * SCALE)
            for lon, lat, *_ in polygon[0]
        ]
        area = cx = cy = 0.0
        for (x1, y1), (x2, y2) in zip(ring, ring[1:], strict=False):
            cross = x1 * y2 - x2 * y1
            area += cross / 2
            cx += (x1 + x2) * cross / 6
            cy += (y1 + y2) * cross / 6
        if abs(area) > largest and area:
            largest, centre = abs(area), (round(cx / area, 1), round(cy / area, 1))
        if abs(area) < smallest:
            continue
        line = simplify(ring, tolerance)
        if len(line) > 3:
            parts.append("M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in line[:-1]) + "Z")
    return "".join(parts), centre


def main() -> None:
    with zipfile.ZipFile(SOURCE) as zf:
        admin1 = json.loads(zf.read("pak_admin1.geojson"))["features"]
        admin3 = json.loads(zf.read("pak_admin3.geojson"))["features"]
    provinces = []
    for f in admin1:
        code = PROVINCES.get(f["properties"]["adm1_name"])
        if code is None:
            continue
        path, centre = to_path(f["geometry"], 0.8, 1.0)
        name = f["properties"]["adm1_name"]
        provinces.append({"code": code, "name": name, "path": path, "centre": centre})
    districts = []
    for f in admin3:
        code = PROVINCES.get(f["properties"]["adm1_name"])
        if code not in ("sindh", "kp"):
            continue
        path, centre = to_path(f["geometry"], 0.35, 0.05)
        name = f["properties"]["adm3_name"]
        districts.append({"region": code, "name": name, "path": path, "centre": centre})
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    TARGET.write_text(
        json.dumps(
            {
                "source": "OCHA HDX cod-ab-pak (CC BY-IGO), simplified",
                "width": round(17.0 * SCALE * SHRINK),
                "height": round(13.7 * SCALE),
                "provinces": provinces,
                "districts": districts,
            },
            separators=(",", ":"),
        )
        + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(TARGET, TARGET.stat().st_size, len(provinces), len(districts))


if __name__ == "__main__":
    main()
