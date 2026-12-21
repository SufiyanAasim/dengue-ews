# Canonical Dataset & Data Quality Report

Generated deterministically by `python -m dengue_ews.data.build`.

- **Region:** Pakistan (National) (`Week`)
- **Case Definition:** `Confirmed`
- **Calendar Span:** `2012-12-31` to `2017-11-20` (`256` ISO weeks)
- **Observed Case Weeks:** `106` / `256`
- **Observed Weather Weeks:** `256` / `256`
- **Gap-Fill Method:** `linear` (max gap `<= 2` weeks, D8)
- **Canonical CSV SHA-256:** `986039bd5e54f7fea81ab6a1f0cb4671a3e7c3d3fad7918a2e328fe273692da7`

## 1. Missing, Filled, and Flagged Counts by Year

| Year | Weeks | Cases Missing (Raw) | Cases Filled | Cases Missing (Final) | Case Outliers | Weather Missing (Raw) | Weather Filled | Weather Outliers |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2012 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2013 | 52 | 0 | 0 | 0 | 17 | 0 | 0 | 29 |
| 2014 | 52 | 19 | 5 | 14 | 0 | 0 | 0 | 18 |
| 2015 | 52 | 52 | 0 | 52 | 0 | 0 | 0 | 23 |
| 2016 | 52 | 52 | 0 | 52 | 0 | 0 | 0 | 20 |
| 2017 | 47 | 27 | 0 | 27 | 13 | 0 | 0 | 21 |

## 2. Longest Gaps (`> 2` Weeks, Preserved as Missing per D8)

| Variable | Start Week | End Week | Length (Weeks) |
| :--- | :--- | :--- | ---: |
| `cases` | `2014-06-23` | `2014-08-18` | 9 |
| `cases` | `2014-12-01` | `2017-07-03` | 136 |

## 3. Weather Cross-Check (NASA POWER vs. NOAA GHCN-Daily `PKM00041780`)

- **Weekly Mean Temperature Correlation:** $r = 0.9870$ (`n = 203` overlapping weeks)
- **Weekly Total Rainfall Correlation:** $r = 0.8085$ (`n = 201` overlapping weeks)

## 4. Outbreak Seasons Detected

**Rule:** Calendar year with >= 100 total confirmed cases AND peak weekly cases >= 50.

| Year | Observed Weeks | Total Confirmed Cases | Peak Weekly Cases |
| ---: | ---: | ---: | ---: |
| 2013 | 52 | 17628 | 2184 |
| 2014 | 33 | 567 | 163 |
| 2017 | 20 | 24685 | 2973 |

## 5. Mandatory Limitation Statement (D1)

> Data Limitation (D1): Publicly available weekly dengue surveillance for Karachi (Admin2, 2021-2022) and Sindh (Admin1, 2020-2022) spans fewer than 3 distinct outbreak seasons. Per Decision D1, this study uses National Weekly (Pakistan, 2013-2017, 106 confirmed weekly observations across 3 outbreak seasons from OpenDengue V1.4) paired with Karachi daily weather (NASA POWER, 24.86 N, 67.01 E) as a stated spatial proxy. National totals aggregate multi-province outbreaks (including Punjab/KP/Sindh), so Karachi weather is an approximate proxy and absolute case counts reflect national confirmed reporting rather than Karachi-only burden.
