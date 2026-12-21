# Data dictionary: provincial data

Files in `data/processed/regional/`. Weeks start on Monday (ISO 8601). An empty cell means
that the value was not reported or could not be computed; it never means zero.

## `cases.csv`: one row per province and bulletin

| Column | Type | Meaning | Kind |
| :--- | :--- | :--- | :--- |
| `region` | text | `sindh`, `kp`, `balochistan`, `punjab`, `islamabad` | |
| `week_start` | date | Monday of the week | |
| `cases` | integer | Suspected dengue cases in that week's bulletin | Reported |
| `checksum_ok` | true/false | The province row adds up to the total printed in the table | Check |
| `source_file` | text | Bulletin the number was read from | |

## `districts.csv`: only weeks when a bulletin lists dengue by district

| Column | Meaning | Kind |
| :--- | :--- | :--- |
| `province`, `district` | Names, with spelling made uniform | |
| `week_start` | Monday of the week | |
| `cases` | Suspected cases; empty for NR | Reported |
| `source_file` | Bulletin | |

## `lab_sindh.csv`: dengue tests in Sindh

| Column | Meaning | Kind |
| :--- | :--- | :--- |
| `week_start` | Monday of the week | |
| `tests`, `positives` | Samples tested and found positive | Reported |
| `source_file` | Bulletin | |

## `weather.csv`: one row per province and week, 2010 onwards

Mean of the province's cities: Karachi and Hyderabad for Sindh, Peshawar for Khyber
Pakhtunkhwa, Turbat for Balochistan, Lahore for Punjab, Islamabad.

| Column | Unit | Meaning | Kind |
| :--- | :--- | :--- | :--- |
| `temp_mean`, `temp_min`, `temp_max` | °C | Weekly mean of the daily mean, low and high at 2 m | Observed (satellite and model based) |
| `rainfall` | mm | Weekly total | Observed (satellite based) |
| `humidity` | % | Weekly mean relative humidity | Observed |
| `wind` | m/s | Weekly mean wind speed at 2 m | Observed |

## `integrated.csv`: cases and weather joined

All columns of `cases.csv` except `source_file`, all columns of `weather.csv`, and:

| Column | Meaning | Kind |
| :--- | :--- | :--- |
| `iso_year`, `iso_week` | ISO week number and its year | |
| `cases_per_100k` | `cases` divided by the 2023 census population, times 100,000 | Computed |

## `quality.json`, `evaluation.json`, `host_vector_check.json`

Results of the checks, of the back-test and of the comparison with the host–vector model.
Written out in [data_quality_report.md](data_quality_report.md) and
[regional-evaluation.md](../../docs/guides/regional-evaluation.md).

## Labels in the application

| Label | Meaning |
| :--- | :--- |
| Reported | Read from a published bulletin |
| Observed weather | NASA POWER, for days that have passed |
| Weather forecast | Open-Meteo, for days to come |
| Usual | Average of 2010–2022 for the same week of the year |
| Forecast, expected | Output of the provincial forecast model |
| Range | Spread of the errors of earlier forecasts, applied to this one |
| Filled | Interpolated; only in the national study of 2013–2017 |
| Scenario | What-if run of the host–vector model, not a forecast |
