# Processing log: provincial data

How the files in `data/processed/regional/` are made. Address, time of download, licence and
SHA-256 checksum of every raw file are in [MANIFEST.json](../raw/MANIFEST.json). Raw files are
never changed; they are not in git because of their size (about 590 MB).

| Step | Command | Result |
| :--- | :--- | :--- |
| 1. Bulletins | `python scripts/download_nih_idsr.py` | `data/raw/nih_idsr/*.pdf` |
| 2. Weather | `python scripts/download_regional_weather.py` | `data/raw/nasa_power_regional/*.csv` |
| 3. Extraction, cleaning, checks | `python -m dengue_ews.data.regional` | `data/processed/regional/*.csv`, `quality.json` |
| 4. Back-test | `python -m dengue_ews.cli evaluate-regional` | `evaluation.json` |
| 5. Reports | `python scripts/write_regional_reports.py` | Data quality and evaluation reports |
| All of the above | `python scripts/refresh_data.py` | |
| Load | `python -m dengue_ews.cli load-data` | PostgreSQL |
| Rarely needed | `python scripts/download_boundaries.py`, `python scripts/build_map.py` | `frontend/src/assets/pakistan-map.json` |
| Rarely needed | `python scripts/run_regional_host_vector.py` | `host_vector_check.json` |

## Cleaning rules

1. The week comes from the bulletin number and year, or from the printed dates. The first day is
   the Monday of that ISO week.
2. The province table is read by column position. A row is accepted only when its header runs
   from the first to the last province, or, where the header is not readable, when the numbers
   add up to the printed total.
3. `NR` (not reported) stays empty.
4. A zero from Punjab is treated as not reported. Every one of them follows an unreported or
   zero week, and one is followed directly by a week with 826 cases (29 April 2024).
5. If two bulletins cover the same week, the build stops, so the case has to be looked at.
6. District names are made uniform ("Kemari" and "Karachi Kemari" become Karachi Keamari).
7. Laboratory tables are never read as case counts.
8. No case count is interpolated, smoothed or capped. Large weeks, such as Balochistan in May
   2024, are kept because the printed total agrees.
9. A weather week needs at least six days with data.

## Automation

`.github/workflows/refresh-data.yml` runs the refresh every Monday and keeps the result as a
download. It does not change the repository. To publish a new week, run the refresh, look at the
difference, and commit it; the API loads the files when it starts.

Bulletins appear some weeks after the week they describe, so the forecast starts from the past.
The application shows the date and age of the newest bulletin.
