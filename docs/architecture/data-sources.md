# Data Sources Investigation & Provenance Inventory

> The provincial data used by the main pages (209 NIH bulletins from 2021 to 2026, weather for six
> cities, census, boundaries) is described in the [data research report](data-research.md) and listed in
> [dataset_inventory.csv](../../data/metadata/dataset_inventory.csv). This page covers the sources that
> were examined for the national study of 2013–2017.

All sources below were investigated, and obtainable datasets were downloaded via idempotent scripts in `scripts/download_*.py` with SHA-256 checksums recorded in [MANIFEST.json](../../data/raw/MANIFEST.json).

---

## 1. OpenDengue (Figshare & GitHub Master Repository)
- **Provides:** Harmonized historical dengue case counts compiled from Ministries of Health, WHO, and public surveillance bulletins.
- **Geography:** Global, filtered to `adm_0_name == "PAKISTAN"` (Admin0 National, Admin1 Provincial including `SINDH`, Admin2 District including `KARACHI EAST`, `KARACHI MALIR`, `KARWEST`).
- **Date Range & Temporal Resolution:**
  - `Admin0 Week`: `2012-12-30` to `2017-11-25` (106 weekly rows; 2015–2016 missing).
  - `Admin0 Month`: `2023-06-01` to `2026-10-31` (41 monthly rows).
  - `Admin0 Year`: `1994`–`2023` (30 annual rows across mixed case definitions).
  - `Admin1 Month` (`SINDH`): `2019-01-01` to `2019-12-31` (12 rows, 2,937 total).
  - `Admin1 Week` (`SINDH`): `2020-07-12` to `2021-08-21` (28 rows, 2,608 total).
  - `Admin2 Week` (`SINDH` districts): `2021-08-01` to `2022-04-23` (e.g., `KARACHI EAST` 29 rows / 106 cases; `KARACHI MALIR` 29 rows / 178 cases; `KARWEST` 2 rows / 0 cases).
- **Variables:** `adm_0_name`, `adm_1_name`, `adm_2_name`, `calendar_start_date`, `calendar_end_date`, `Year`, `dengue_total`, `case_definition_standardised`, `S_res`, `T_res`, `UUID`.
- **Access Method & Format:** Figshare API (`https://api.figshare.com/v2/articles/24259573`, DOI `10.6084/m9.figshare.24259573`, Version 6 / Release `V1.4`) and GitHub (`OpenDengue/master-repo/data/releases/V1.4`); zipped CSVs + JSON metadata.
- **Licence:** CC-BY-4.0.
- **Reliability & Limitations:** Peer-reviewed (*Scientific Data*, 2024); explicit `case_definition_standardised` (`Confirmed`, `Suspected`, `Suspected and confirmed`, `Total`). Sub-national weekly data for Pakistan only covers 2020–2022 (< 3 seasons), and `Admin0 Week` has a 136-week gap across 2015–2016.
- **VERIFIED:** Downloaded `National_extract_V1_4.zip`, `Spatial_extract_V1_4.zip`, `Temporal_extract_V1_4.zip`, `metadata_main.json`, and `metadata_source.json` via `scripts/download_opendengue.py`. Filtered Pakistan rows (`64` National, `908` Spatial, `950` Temporal) and verified exact counts and date ranges.

---

## 2. Pakistan NIH Weekly IDSR Bulletins & FELTP Reports (`nih.org.pk`)
- **Provides:** Integrated Disease Surveillance & Response (IDSR) Weekly Public Health Bulletins published by the Field Epidemiology & Disease Surveillance Division (FEDSD), NIH Pakistan.
- **Geography:** National (province-level table on Page 1: `AJK`, `Balochistan`, `GB`, `ICT`, `KP`, `Punjab`, `Sindh`, `TDS-KP`) and Sindh district-level table on Page 2 (`Ghotki`, `Hyderabad`, `Kamber`, `Karachi East`, `Karachi Malir`, `Karachi West`, `Larkana`, `Naushahro Feroze`, `Shikarpur`, `Tharparkar`, `Thatta`, `Umerkot`).
- **Date Range & Temporal Resolution:** Weekly (`Epi-Week-21` 2021 to `Epi-Week-16` 2022 across the 26 publicly linked PDFs on `https://www.nih.org.pk/phb/weekly-bulletin`).
- **Variables:** Weekly suspected/reported disease counts (`Dengue`, `AD`, `ILI`, `Malaria`, etc.).
- **Access Method & Format:** Direct PDF downloads from `https://www.nih.org.pk/phb/weekly-bulletin` (`phb.nih.org.pk` itself redirects to `/login`).
- **Licence:** Public Health Surveillance Report (NIH Pakistan).
- **Reliability & Limitations:** Official primary source. The first search found only the 26 PDFs linked on that page (mid-2021 to April 2022); the later bulletins were found in December 2026 and are now used ([data-research.md](data-research.md)). In these 26 files, several Karachi districts (`South`, `Central`, `Korangi`) are absent or not reporting in IDSR; Dengue row is omitted in weeks below reporting threshold. Case definition is `Suspected/Reported (IDSR)`.
- **VERIFIED:** Downloaded all 26 available PDFs via `scripts/download_nih_idsr.py`. Extracted `243` rows (`151` Sindh district rows across `16` unique weeks; `34` Karachi district rows totaling `168` cases) via `scripts/extract_nih_idsr.py` with `0` failures, and spot-checked 10 rendered Page 2 images (Section 8 below).

---

## 3. WHO Dengue Surveillance (Global & EMRO)
- **Provides:** Global Dengue Surveillance Dashboard (R Shiny app) and WHO EMRO situation reports.
- **Geography:** National (`Pakistan`).
- **Date Range & Temporal Resolution:** Monthly / periodic situation reports (2019, 2021, 2022, 2023–2024 national totals).
- **Variables:** Suspected and confirmed cases, severe cases, deaths.
- **Access Method & Format:** Interactive Shiny dashboard (`https://worldhealthorg.shinyapps.io/dengue_global/`) and `DengueGlobalObservatory/WHOGlobal-crawler` (`report_date.csv` metadata on GitHub).
- **Licence:** Public WHO Surveillance Metadata.
- **Reliability & Limitations:** Official aggregate reporting, but the Shiny dashboard does not expose a direct bulk CSV endpoint for historical Pakistan weekly series, and `report_date.csv` contains only system/report timestamps. Annual/situational totals are recorded in `data/reference/news_figures.csv` for sanity checks only.
- **VERIFIED:** Downloaded `report_date.csv` (`24,157` bytes) via `scripts/download_who_dengue.py` and verified it contains no Pakistan case time series (`0` Pakistan rows).

---

## 4. Sindh Health Department Releases
- **Provides:** Periodic division-wise and hospital-admission dengue bulletins (Karachi, Hyderabad, etc.) reported via provincial press releases.
- **Geography:** Sindh Province & Karachi Division.
- **Date Range & Temporal Resolution:** Ad-hoc daily/monthly press summaries during peak seasons.
- **Variables:** Reported/confirmed cases, hospital admissions, deaths.
- **Access Method & Format:** No public machine-readable API, CSV archive, or open portal was found; figures appear only in news articles.
- **Licence:** Government press releases (no structured dataset).
- **Reliability & Limitations:** Not suitable as a continuous time-series source due to lack of machine-readable historical archives and inconsistent denominator/reporting dates.
- **VERIFIED:** Investigated via web search; no downloadable structured dataset exists.

---

## 5. Published Pakistan Dengue Studies & Curated Repositories
- **Provides:** `fdzul/denguedatasets-py` (`dengue_pakistan.csv`, mirrored from Kaggle `pakistan-dengue-surveillance-data-2016-2020`).
- **Geography:** Pakistan provinces (`AJK`, `Balochistan`, `GB`, `ICT`, `KPK`, `Punjab`, `Sindh`).
- **Date Range & Temporal Resolution:** Monthly, 2016–2020 (420 rows).
- **Variables:** `Month`, `Year`, `Region`, `Dengue_Cases`, `Dengue_Deaths`.
- **Access Method & Format:** GitHub raw CSV.
- **Licence:** CC0 / Kaggle mirror (unverified provenance).
- **Reliability & Limitations — REJECTED:** Inspection revealed **100.0% of case counts (420/420) are exact multiples of 5** and **86.4% are exact multiples of 10**, and the 2019 Sindh sum (`23,950`) conflicts sharply with OpenDengue's actual 2019 Sindh total (`2,937`). Per Standing Rule (c), this dataset is classified as synthetic/unverified and **excluded from all modelling**.
- **VERIFIED:** Downloaded via `scripts/download_dengue_pakistan_ref.py` (`10,002` bytes) and audited programmatically.

---

## 6. NASA POWER Daily Point API (Karachi: `24.86 N, 67.01 E`)
- **Provides:** Reanalysis/satellite-derived daily surface meteorology.
- **Geography:** Point `24.86 N, 67.01 E` (Karachi).
- **Date Range & Temporal Resolution:** Daily, `1981-01-01` to `2026-12-09` (`16,779` days; `16,777` valid days, only 2 trailing days `-999.0`).
- **Variables:** `T2M` (2m air temperature, °C, `12.61`–`35.13`), `PRECTOTCORR` (bias-corrected precipitation, mm/day, `0.0`–`112.86`), `RH2M` (2m relative humidity, %, `19.84`–`91.09`).
- **Access Method & Format:** REST Point API (`power.larc.nasa.gov/api/temporal/daily/point`), CSV.
- **Licence:** Public Domain / NASA Open Data.
- **Reliability & Limitations:** Continuous 45-year daily record with zero mid-series gaps; gridded reanalysis (`~0.5°`) may smooth extreme localized convective rainfall events.
- **VERIFIED:** Downloaded `karachi_daily_1981_2026.csv` (`432,749` bytes, re-downloaded 2026-12-20) via `scripts/download_nasa_power.py` and verified column ranges.

---

## 7. NOAA GHCN-Daily Station Data (`PKM00041780` — Jinnah International Airport, Karachi)
- **Provides:** Ground-station meteorological observations for cross-checking NASA POWER.
- **Geography:** Station `PKM00041780` (`JINNAH INTERNATIONAL, PK`, WMO `41780`, ICAO `OPKC`).
- **Date Range & Temporal Resolution:** Daily, `1942-05-06` to `2025-08-24` (`19,842` rows).
- **Variables:** `TAVG` (`19,842` non-null), `TMAX` (`13,045` non-null), `TMIN` (`11,030` non-null), `PRCP` (`15,227` non-null).
- **Access Method & Format:** NCEI HTTPS CSV (`ncei.noaa.gov/data/global-historical-climatology-network-daily/access/PKM00041780.csv`).
- **Licence:** Public Domain (U.S. Government / NOAA NCEI).
- **Reliability & Limitations:** Authoritative ground-truth station, but contains multi-year historical gaps in `PRCP`/`TMAX`/`TMIN`; used as a cross-check rather than primary continuous forcing.
- **VERIFIED:** Downloaded `PKM00041780.csv` (`2,462,429` bytes) via `scripts/download_noaa_ghcnd.py` and verified row/column counts.

---

## 8. NIH IDSR PDF Table Extractor — 10-Page Visual Spot-Check
Ten Page-2 Sindh district tables were rendered at 150 DPI and visually compared against `data/interim/nih_idsr_dengue.csv`:

| PDF File (Page 2) | Epi-Week | Visual Inspection of Rendered Page 2 | Extractor Output (`nih_idsr_dengue.csv`) | Match |
| :--- | :--- | :--- | :--- | :--- |
| `IDSR-Weekly-Report-11-2022.pdf` | W11-2022 | Dengue row: Kar-East `15`, Kar-Malir `2`, Tharparkar `29`, others `0` | `Karachi East=15, Karachi Malir=2, Tharparkar=29`, all others `0` | Exact |
| `IDSR-Weekly-Report-13-2022-1.pdf` | W13-2022 | Dengue row: Kar. East `14`, Tharparkar `4`, others `0` (borderless table) | `Karachi East=14, Tharparkar=4`, all others `0` (via word-coord fallback) | Exact |
| `IDSR-Weekly-Report-14-2022.pdf` | W14-2022 | Dengue row: Kar-East `12`, Tharparkar `14`, others `0` | `Karachi East=12, Tharparkar=14`, all others `0` | Exact |
| `IDSR-Weekly-Report-15-2022.pdf` | W15-2022 | Dengue row: Kar-East `13`, Kar-Malir `1`, Tharparkar `13`, others `0` | `Karachi East=13, Karachi Malir=1, Tharparkar=13`, all others `0` | Exact |
| `IDSR-Weekly-Report-16-2022.pdf` | W16-2022 | Dengue row: Kar-East `8`, Kar-Malir `2`, Tharparkar `38`, others `0` | `Karachi East=8, Karachi Malir=2, Tharparkar=38`, all others `0` | Exact |
| `IDSR-Weekly-Report-2-2022.pdf` | W2-2022 | Dengue row: Hyderabad `1`, Kar-East `3`, Kar-Malir `6`, Tharparkar `51` | `Hyderabad=1, Karachi East=3, Karachi Malir=6, Tharparkar=51` | Exact |
| `IDSR-Weekly-Report-21-June-2021.pdf` | W21-2021 | Table 2 lists top 11 diseases; no Dengue row | No Dengue row (logged as below threshold) | Exact |
| `IDSR-Weekly-Report-23_3.pdf` | W23-2021 | Table 2 lists top 11 diseases; no Dengue row | No Dengue row (logged as below threshold) | Exact |
| `IDSR-Weekly-Report-25-2021.pdf` | W25-2021 | Table 2 lists top 12 diseases; no Dengue row | No Dengue row (logged as below threshold) | Exact |
| `IDSR-Weekly-Report-27-2021.pdf` | W27-2021 | Table 2 lists top 15 diseases; no Dengue row | No Dengue row (logged as below threshold) | Exact |
