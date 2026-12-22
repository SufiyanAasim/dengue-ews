# 3. Calibration, Back-Testing, Honest Limits & Method-to-Feature Map

All numerical values below match [docs/results.json](../results.json).

## 3.1 Calibration & Identifiability (D3, D16)
For each candidate $\log(\beta_0)$ in Golden Section Search, the reporting scale is solved in closed form by weighted least squares:
$$\hat{\kappa}(\beta_0) = \frac{\sum w_w Q_w(\beta_0)\, y_w}{\sum w_w Q_w(\beta_0)^2}, \qquad w_w = 0.4^{\text{age}_w},$$
on the last 8 weeks before the origin, plus a ridge penalty on $\log\beta_0$ (see [model-and-methods.md](../architecture/model-and-methods.md)). At the latest data week (`calibration_train_end = 2017-11-20`) this gave `beta0 = 0.047355`, `kappa_hat = 1.903831e+16` (cases per unit of the $10^{-12}$ seed, so only the product is meaningful) and `rmse_train = 570.39` after `21` iterations; values within 5% of the minimum span `identifiability_5pct_log_ratio = 0.64` in $\log\beta_0$.

The original whole-history fit (from a $10^{-6}$ seed at the start of 2013) was replaced because it was not usable for forecasting: it left only `legacy_s_end_2013 = 0.0605` of people susceptible after 2013, so no later outbreak was possible, and including 2017 forced a reporting fraction `legacy_rho_2017 = 2.476`.

## 3.2 Chronological Back-Testing & Leakage Safeguards (D4, D6, D11)
- **Strict Causality:** At each origin $t$, calibration, gap filling, climatology (the 10 full years before the origin year) and the `back-test error range` quantiles (`r_origin < t` and `r_target_week <= t`) use no future data.
- **Results Across `82` Origins (`[2013, 2014, 2017]`):**
  - Headline `climatology` verdict: **`moderate skill (not yet accurate)`**.
  - Mean MAE skill vs. persistence: `0.116`; vs. seasonal naive: `0.4`.
  - Pooled MAE over horizons 1–12: model `352.3`, persistence `442.1`, seasonal naive `473.6`. Horizons 1–4: model `203.1`, persistence `224.2`.
  - Early warning (High/Critical vs. a week at or above capacity within 4 weeks): precision `0.824`, recall `0.636`.
- **Out-of-sample check:** the calibration settings were chosen on these same seasons. Choosing them with each season held out gives mean skill `-0.064` vs. persistence and `0.337` vs. seasonal naive (`scripts/run_season_holdout.py`). So the model clearly beats seasonal naive, but only matches persistence out of sample.
- **Search bound:** $\beta_0$ sits on the upper search bound at `15` of 82 origins (outbreak onsets). Wider ranges were tested and made forecasts much worse.
- **D6 Ablations:** Baseline MAE `574.86` vs. Rainfall ON `589.09` vs. Humidity ON `646.18`, so both stay off.

## 3.3 Honest Limitations & Non-Use Statement
- **What the system CANNOT claim:** It does **not** anticipate sudden outbreak onsets (August 2013, August 2017) before they appear in the data, and out of sample it is no better than persistence.
- **What the system MUST NOT be used for:** Clinical diagnosis, individual patient triage, or sole operational resource allocation without local surveillance verification.

## 3.4 Provincial Forecast (2023 onwards)
The figures above belong to the national study. The forecasts on the main pages come from a regression per province, evaluated separately: [regional-evaluation.md](regional-evaluation.md). In short: smaller errors than "no change" for all three provinces, by a small margin in the first four weeks; too low in outbreak weeks; a trial only for Islamabad and no forecast for Punjab; and only one or two outbreak starts per province to judge the warnings.

## 3.5 Complete Method-to-Feature Mapping Table

| Numerical Method | Module | API Endpoint(s) | Dashboard Page(s) | Test File(s) |
| :--- | :--- | :--- | :--- | :--- |
| **Linear & Newton Interpolation** | [interpolation.py](../../src/dengue_ews/numerics/interpolation.py) | `/api/v1/methods/interpolation/dengue`, `/api/v1/data/cases` | Data, Data Quality, Method: Interpolation | [test_numerics_interpolation.py](../../tests/test_numerics_interpolation.py) |
| **Euler & RK4 ODE Solvers** | [ode.py](../../src/dengue_ews/numerics/ode.py) | `/api/v1/simulate`, `/api/v1/solver-study`, `/api/v1/methods/ode-compare` | Host–vector forecast, Weather scenarios, Method: Euler vs RK4 | [test_numerics_ode.py](../../tests/test_numerics_ode.py), [test_solver_study.py](../../tests/test_solver_study.py) |
| **Golden Section & Unimodality Scan** | [optimize.py](../../src/dengue_ews/numerics/optimize.py) | `/api/v1/calibration/{run_id}/trace`, `/api/v1/methods/golden-section/dengue` | Method: Golden Section | [test_numerics_roots_opt.py](../../tests/test_numerics_roots_opt.py), [test_calibration.py](../../tests/test_calibration.py) |
| **Newton-Raphson Root Finder** | [roots.py](../../src/dengue_ews/numerics/roots.py) | `/api/v1/thresholds`, `/api/v1/methods/thresholds-demo` | Critical Temp, Method: Newton-Raphson | [test_numerics_roots_opt.py](../../tests/test_numerics_roots_opt.py), [test_analysis.py](../../tests/test_analysis.py) |
| **Bisection Root Finder** | [roots.py](../../src/dengue_ews/numerics/roots.py) | `/api/v1/peak`, `/api/v1/methods/peak-bisection` | Host–vector forecast, Method: Bisection Peak | [test_analysis.py](../../tests/test_analysis.py) |
| **Trapezoid & Simpson 1/3 + 3/8** | [integration.py](../../src/dengue_ews/numerics/integration.py) | `/api/v1/burden`, `/api/v1/methods/integration/dengue` | Host–vector forecast, Method: Integration | [test_numerics_integration.py](../../tests/test_numerics_integration.py) |
| **Gaussian Elimination** | [linear.py](../../src/dengue_ews/numerics/linear.py) | `/api/v1/regional/forecast`, `/api/v1/regional/outlook` | Overview, Predictions, Early Warnings | [test_regional.py](../../tests/test_regional.py) |
| **Error Measures & Order Fit** | [errors.py](../../src/dengue_ews/numerics/errors.py) | `/api/v1/backtest/summary`, `/api/v1/backtest/compare`, `/api/v1/methods/errors-worked` | Forecast vs Actual, Back-Test, Method: Errors | [test_numerics_errors.py](../../tests/test_numerics_errors.py), [test_forecast.py](../../tests/test_forecast.py) |
