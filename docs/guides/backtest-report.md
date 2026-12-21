# Chronological Back-Test & Early-Warning Evaluation

## 1. Study Scope & Mandatory Limitation Disclosure (D1 & Scientific Note)

> Data Limitation (D1): Publicly available weekly dengue surveillance for Karachi (Admin2, 2021-2022) and Sindh (Admin1, 2020-2022) spans fewer than 3 distinct outbreak seasons. Per Decision D1, this study uses National Weekly (Pakistan, 2013-2017, 106 confirmed weekly observations across 3 outbreak seasons from OpenDengue V1.4) paired with Karachi daily weather (NASA POWER, 24.86 N, 67.01 E) as a stated spatial proxy. National totals aggregate multi-province outbreaks (including Punjab/KP/Sindh), so Karachi weather is an approximate proxy and absolute case counts reflect national confirmed reporting rather than Karachi-only burden.

> **Scientific Note (Susceptible Depletion):** Because reported cases represent a very small fraction of the national population ($N_h = 241,499,431$), susceptible depletion ($S_h / N_h$) is negligible within a single season. Forecasts therefore run the model in its linear regime ($s \approx 1$): $\beta_0$ is re-fitted at every origin on the last 8 weeks (weights $0.4^{\text{age}}$, ridge prior towards $R_0^2(28^\circ\text{C}) = 0.4$) and the epidemic trend is driven by temperature.

## 2. Back-Test Design & Causality Rules

- **Season Rule:** ISO years with $\ge 10$ valid non-interpolated case weeks and a peak $\ge 100$ cases (`[2013, 2014, 2017]`).
- **Origin Eligibility:** `origin` with $\ge 12$ prior non-interpolated case observations, a finite non-interpolated observation at `origin`, and at least 1 valid target week in `origin+1 .. origin+12`.
- **Calibration:** `window` mode, window `8` weeks, decay `0.4`, prior weight `0.03`, prior $R_0^2(28^\circ$C$)$ = `0.4`, search range $\pm$`1.2` in $\log\beta_0$.
- **Climatology:** mean weekly weather of the `10` full years before the origin year from the NASA POWER 1981+ record (strictly causal).
- **Origins Evaluated:** `82` origins across seasons `[2013, 2014, 2017]`.
- **Runtime:** `4.262 s` using `23` worker(s) (code version `3.0.0`, config hash `42fe111cddbc`).

## 3. Generated Plain-Language Verdict

**Verdict:** `moderate skill (not yet accurate)`

The climatology model beats both baselines in a majority of seasons on 11/12 horizons (mean skill +0.116 vs persistence, +0.400 vs seasonal naive), but error magnitudes (mean rel err 82.2% where actual >= 5) do not support calling it accurate.

### Per-Horizon Skill Summary (Headline `climatology` Mode)

| Horizon (w) | Seasons Beating Both | Mean Skill vs Persistence | Mean Skill vs Seasonal Naive | Majority Beat Both? |
| ---: | ---: | ---: | ---: | :---: |
| 1 | 2/3 | -0.044 | +0.476 | Yes |
| 2 | 2/3 | +0.052 | +0.494 | Yes |
| 3 | 2/3 | +0.094 | +0.452 | Yes |
| 4 | 3/3 | +0.099 | +0.452 | Yes |
| 5 | 3/3 | +0.102 | +0.464 | Yes |
| 6 | 3/3 | +0.195 | +0.435 | Yes |
| 7 | 3/3 | +0.167 | +0.414 | Yes |
| 8 | 2/3 | +0.169 | +0.432 | Yes |
| 9 | 2/3 | +0.178 | +0.342 | Yes |
| 10 | 2/3 | +0.173 | +0.373 | Yes |
| 11 | 2/3 | +0.195 | +0.312 | Yes |
| 12 | 1/3 | +0.010 | +0.156 | No |

## 4. Per-Season Performance (Headline `climatology` vs Baselines & Hindcast `observed`)

| Season | Mode | Horizon | N | MAE | RMSE | MAE Persist | MAE SeasNaive | Skill vs Persist | Skill vs SeasNaive | Mean Rel Err (>=5) |
| ---: | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2013 | climatology | 1 | 41 | 160.2 | 307.0 | 160.3 | 160.6 | +0.001 | +0.003 | 36.6% |
| 2013 | climatology | 4 | 41 | 315.9 | 623.9 | 373.0 | 356.8 | +0.153 | +0.115 | 70.4% |
| 2013 | climatology | 8 | 41 | 375.8 | 699.8 | 559.2 | 481.9 | +0.328 | +0.220 | 77.7% |
| 2013 | climatology | 12 | 41 | 385.5 | 720.8 | 720.7 | 553.2 | +0.465 | +0.303 | 75.5% |
| 2014 | climatology | 1 | 29 | 21.5 | 43.7 | 21.8 | 203.4 | +0.012 | +0.894 | 51.0% |
| 2014 | climatology | 4 | 25 | 16.5 | 39.3 | 18.3 | 168.5 | +0.102 | +0.902 | 92.7% |
| 2014 | climatology | 8 | 19 | 12.4 | 28.6 | 15.3 | 103.0 | +0.189 | +0.880 | 94.6% |
| 2014 | climatology | 12 | 14 | 41.1 | 101.7 | 28.1 | 59.5 | -0.463 | +0.310 | 77.8% |
| 2017 | climatology | 1 | 8 | 335.1 | 560.1 | 292.5 | 713.1 | -0.146 | +0.530 | 40.8% |
| 2017 | climatology | 4 | 8 | 933.2 | 1259.9 | 973.5 | 1414.5 | +0.041 | +0.340 | 66.9% |
| 2017 | climatology | 8 | 8 | 1823.2 | 1963.1 | 1807.0 | 2270.0 | -0.009 | +0.197 | 79.4% |
| 2017 | climatology | 12 | 8 | 1754.5 | 1941.5 | 1804.5 | 1532.2 | +0.028 | -0.145 | 260.4% |
| 2013 | observed (hindcast) | 1 | 41 | 163.1 | 322.3 | 160.3 | 160.6 | -0.018 | -0.016 | 38.5% |
| 2013 | observed (hindcast) | 4 | 41 | 355.1 | 758.6 | 373.0 | 356.8 | +0.048 | +0.005 | 79.3% |
| 2013 | observed (hindcast) | 8 | 41 | 395.2 | 743.8 | 559.2 | 481.9 | +0.293 | +0.180 | 83.1% |
| 2013 | observed (hindcast) | 12 | 41 | 409.7 | 735.1 | 720.7 | 553.2 | +0.431 | +0.259 | 77.0% |
| 2014 | observed (hindcast) | 1 | 29 | 21.9 | 44.3 | 21.8 | 203.4 | -0.006 | +0.892 | 49.3% |
| 2014 | observed (hindcast) | 4 | 25 | 16.0 | 39.2 | 18.3 | 168.5 | +0.127 | +0.905 | 80.1% |
| 2014 | observed (hindcast) | 8 | 19 | 10.9 | 28.3 | 15.3 | 103.0 | +0.283 | +0.894 | 39.3% |
| 2014 | observed (hindcast) | 12 | 14 | 45.2 | 120.3 | 28.1 | 59.5 | -0.609 | +0.241 | 57.1% |
| 2017 | observed (hindcast) | 1 | 8 | 334.4 | 556.5 | 292.5 | 713.1 | -0.143 | +0.531 | 40.7% |
| 2017 | observed (hindcast) | 4 | 8 | 980.8 | 1267.6 | 973.5 | 1414.5 | -0.007 | +0.307 | 69.3% |
| 2017 | observed (hindcast) | 8 | 8 | 1807.7 | 1959.8 | 1807.0 | 2270.0 | -0.000 | +0.204 | 79.0% |
| 2017 | observed (hindcast) | 12 | 8 | 1641.9 | 1877.3 | 1804.5 | 1532.2 | +0.090 | -0.072 | 186.4% |
| 2013 | persistence | 1 | 41 | 162.4 | 318.7 | 160.3 | 160.6 | -0.013 | -0.011 | 37.1% |
| 2013 | persistence | 4 | 41 | 329.4 | 680.4 | 373.0 | 356.8 | +0.117 | +0.077 | 90.0% |
| 2013 | persistence | 8 | 41 | 496.4 | 901.6 | 559.2 | 481.9 | +0.112 | -0.030 | 207.7% |
| 2013 | persistence | 12 | 41 | 684.2 | 1261.0 | 720.7 | 553.2 | +0.051 | -0.237 | 497.0% |
| 2014 | persistence | 1 | 29 | 22.0 | 43.7 | 21.8 | 203.4 | -0.013 | +0.892 | 53.9% |
| 2014 | persistence | 4 | 25 | 17.7 | 40.4 | 18.3 | 168.5 | +0.035 | +0.895 | 124.6% |
| 2014 | persistence | 8 | 19 | 10.4 | 28.7 | 15.3 | 103.0 | +0.320 | +0.899 | 86.2% |
| 2014 | persistence | 12 | 14 | 55.3 | 172.5 | 28.1 | 59.5 | -0.968 | +0.071 | 99.6% |
| 2017 | persistence | 1 | 8 | 320.2 | 548.1 | 292.5 | 713.1 | -0.095 | +0.551 | 39.6% |
| 2017 | persistence | 4 | 8 | 999.0 | 1274.1 | 973.5 | 1414.5 | -0.026 | +0.294 | 70.1% |
| 2017 | persistence | 8 | 8 | 2018.2 | 2192.7 | 1807.0 | 2270.0 | -0.117 | +0.111 | 90.6% |
| 2017 | persistence | 12 | 8 | 2940.5 | 3753.2 | 1804.5 | 1532.2 | -0.630 | -0.919 | 1083.2% |

## 5. Early-Warning Risk Timeline (Heuristic Rules, D12)

> **Note:** Risk levels (`Low`, `Moderate`, `High`, `Critical`) are heuristic rules configured in `src/dengue_ews/forecast/risk_rules.yaml` against `capacity = 500` reported cases/week.

| Season | Actual Peak Week (Cases) | First Moderate (Lead) | First High (Lead) | First Critical (Lead) | False Alarms (High/Crit) | Unverifiable (no data) |
| ---: | :--- | :--- | :--- | :--- | ---: | ---: |
| 2013 | 2013-09-16 (2184) | 2013-05-13 (+18.0w) | 2013-05-20 (+17.0w) | 2013-08-26 (+3.0w) | 1 | 0 |
| 2014 | 2014-10-13 (163) | 2014-04-28 (+24.0w) | 2014-06-02 (+19.0w) | Never | 1 | 0 |
| 2017 | 2017-10-09 (2973) | 2017-08-07 (+9.0w) | 2017-07-31 (+10.0w) | 2017-08-21 (+7.0w) | 0 | 0 |

### Warning Skill (High/Critical vs. an observed week >= capacity)

| Look-ahead | Hits | False alarms | Misses | Correct negatives | Precision | Recall |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 4 w | 14 | 3 | 8 | 56 | 0.82 | 0.64 |
| 8 w | 14 | 3 | 14 | 50 | 0.82 | 0.50 |
| 12 w | 14 | 3 | 18 | 47 | 0.82 | 0.44 |

## 6. Weather Forcing Ablation Study (D6)

| Variant | Mean Climatology MAE | Mean Climatology RMSE | Keep in Default? |
| :--- | ---: | ---: | :---: |
| Baseline (Rainfall OFF, Humidity OFF) | 574.86 | 742.66 | Yes |
| Rainfall ON (kappa_r=0.5, lag=2w) | 589.09 | 754.13 | No |
| Humidity ON (kappa_h=0.5) | 646.18 | 825.25 | No |

## 7. Known Limitations

- **Spatial Proxy (D1):** National weekly case totals are paired with Karachi meteorology; regional differences across Punjab/KP/Sindh reduce mechanistic forecast skill.
- **Sudden Onsets:** The forecast extrapolates the recent trend; it cannot anticipate an abrupt onset (e.g. August 2013 and August 2017) before it shows in the data.
- **Tuned Settings:** Window, decay, prior and search range were chosen on these same three seasons; see `docs/results.json` (`loso_*`) for the leave-one-season-out check.
- **Data Gaps:** The 9-week summer gap in 2014 and missing 2015-2016 case records limit continuous multi-season state tracking.
