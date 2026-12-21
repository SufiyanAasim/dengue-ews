"""Bring the regional data, back-test and warnings up to date with one command.

1. new NIH weekly bulletins, 2. NASA POWER weather, 3. extraction, cleaning and checks,
4. back-test of forecasts and warnings, 5. the two reports. Stops at the first step that fails,
so the tracked files are never replaced by a partial result of a later step.

Needs the data extra (pip install -e ".[data]"). Load the result into the database with
``python -m dengue_ews.cli load-data``.
"""

from __future__ import annotations

import json
import subprocess
import sys

from dengue_ews.data.manifest import REPO_ROOT

QUALITY = REPO_ROOT / "data" / "processed" / "regional" / "quality.json"
STEPS = (
    ("NIH bulletins", ["scripts/download_nih_idsr.py"]),
    ("Weather", ["scripts/download_regional_weather.py"]),
    ("Extraction and checks", ["-m", "dengue_ews.data.regional"]),
    ("Back-test", ["-m", "dengue_ews.cli", "evaluate-regional"]),
    ("Reports", ["scripts/write_regional_reports.py"]),
)


def _last_week() -> str | None:
    if not QUALITY.exists():
        return None
    return str(json.loads(QUALITY.read_text(encoding="utf-8"))["last_week"])


def main() -> int:
    before = _last_week()
    for name, args in STEPS:
        print(f"== {name}", flush=True)
        done = subprocess.run([sys.executable, *args], cwd=REPO_ROOT, stdout=subprocess.DEVNULL)
        if done.returncode != 0:
            print(f"{name} failed; later steps were not run.", file=sys.stderr)
            return done.returncode
    after = _last_week()
    note = "no new bulletin" if after == before else f"was {before}"
    print(f"Latest week: {after} ({note})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
