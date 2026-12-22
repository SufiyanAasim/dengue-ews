# End-to-End Requirements Verification Matrix

Every requirement ID from `docs/architecture/requirements.md` (`A1`–`D12`, `M1`–`M10`) is mapped below to its automated tests, API endpoints, frontend pages, and persisted result artifacts, with status filled from actual runs.

| ID | Requirement | Automated Test(s) | API Endpoint(s) | Frontend Page(s) | Artifact / Result File | Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :---: |
| **A1** | Data import & alignment (`week_start`, `is_interpolated`) | `test_data_pipeline.py`, `test_manifest.py` | `/api/v1/data/cases`, `/api/v1/data/weather`, `/api/v1/data/quality` | Data, Data Quality | `data/processed/weekly_pakistan_national.csv`, `quality_report.json` | PASS |
| **A2** | Gap handling (`<=2w` filled, `>2w` preserved) | `test_two_week_gap_filled_and_three_week_gap_preserved`, `test_fill_causal_no_leakage_and_trailing_gap_unfilled` | `/api/v1/data/cases`, `/api/v1/methods/interpolation/dengue` | Data Quality, Method: Interpolation | `docs/architecture/data-quality.md` | PASS |
| **B3** | Weather-driven SIR/SI ODE simulation (Euler & RK4) | `test_model.py`, `test_numerics_ode.py` | `/api/v1/simulate`, `/api/v1/methods/ode-compare` | Method: Euler vs RK4 | `docs/architecture/model-spec.md` | PASS |
| **B4** | Golden Section calibration on `log(beta0)` + trace | `test_calibration.py` | `/api/v1/calibration/{run_id}`, `/trace`, `/api/v1/methods/golden-section/dengue` | Method: Golden Section | `data/processed/calibration_summary.json`, `docs/guides/calibration.md` | PASS |
| **B5** | Critical temperature finder (`R0^2(T) - 1 = 0`) | `test_threshold_newton_bisection_and_scipy_brentq` | `/api/v1/thresholds`, `/api/v1/methods/thresholds-demo` | Critical Temp, Method: Newton-Raphson | `data/processed/analysis_traces.json`, `docs/guides/analysers.md` | PASS |
| **C6** | 4–12w case forecast + empirical error range | `test_forecast.py`, `test_db_and_api.py` | `/api/v1/forecast/latest`, `/api/v1/forecast` | Host–vector forecast | `docs/images/22_host_vector_forecast.png` | PASS |
| **C7** | Peak prediction (`d(inc)/dt = 0` & `dI/dt = 0` via Bisection) | `test_peak_detection_matches_fine_grid_and_edge_cases` | `/api/v1/peak`, `/api/v1/methods/peak-bisection` | Host–vector forecast, Method: Bisection Peak | `data/processed/analysis_traces.json` | PASS |
| **C8** | Burden integration & capacity weeks | `test_burden_integration_order_and_edge_cases`, `test_numerics_integration.py` | `/api/v1/burden`, `/api/v1/methods/integration/dengue` | Host–vector forecast, Method: Integration | `data/processed/analysis_traces.json` | PASS |
| **C9** | Heuristic risk levels (`Low`–`Critical`) | `test_risk_rules_boundaries` | `/api/v1/risk/current` | Host–vector forecast, Back-Test | `src/dengue_ews/forecast/risk_rules.yaml` | PASS |
| **D10** | Interactive scenario perturbation | `test_api_contract_and_validation` | `/api/v1/scenario` | Scenario | `docs/images/07_scenario.png` | PASS |
| **D11** | Solver comparison & convergence orders | `test_solver_study.py` | `/api/v1/solver-study`, `/solver-study/run` | Method: Euler vs RK4 | `data/processed/solver_study.json`, `docs/guides/solver-study.md` | PASS |
| **D12** | Chronological back-test, baselines & verdict | `test_forecast.py` | `/api/v1/backtest/summary`, `/origins`, `/compare` | Forecast vs Actual, Back-Test, Method: Errors | `data/processed/backtests/*.json`, `docs/guides/backtest-report.md` | PASS |
| **M1** | Data acquisition & interpolation | `test_numerics_interpolation.py`, `test_data_pipeline.py` | `/api/v1/data/*`, `/api/v1/methods/interpolation/dengue` | Data, Data Quality, Method: Interpolation | `data/raw/MANIFEST.json`, `docs/architecture/data-sources.md` | PASS |
| **M2** | Epidemic model & ODE solvers | `test_model.py`, `test_numerics_ode.py` | `/api/v1/simulate` | Method: Euler vs RK4 | `docs/architecture/model-spec.md` | PASS |
| **M3** | Solver accuracy study | `test_solver_study.py` | `/api/v1/solver-study` | Method: Euler vs RK4 | `docs/guides/solver-study.md` | PASS |
| **M4** | Calibration engine | `test_calibration.py` | `/api/v1/calibration/{run_id}` | Method: Golden Section | `docs/guides/calibration.md` | PASS |
| **M5** | Threshold analyzer | `test_analysis.py` | `/api/v1/thresholds` | Critical Temp, Method: Newton-Raphson | `docs/guides/analysers.md` | PASS |
| **M6** | Peak detector | `test_analysis.py` | `/api/v1/peak` | Host–vector forecast, Method: Bisection Peak | `docs/guides/analysers.md` | PASS |
| **M7** | Burden estimator | `test_analysis.py`, `test_numerics_integration.py` | `/api/v1/burden` | Host–vector forecast, Method: Integration | `docs/guides/analysers.md` | PASS |
| **M8** | Back-test evaluation & early warning | `test_forecast.py` | `/api/v1/backtest/*`, `/api/v1/risk/current` | Back-Test, Forecast vs Actual | `docs/guides/backtest-report.md` | PASS |
| **M9** | Backend API & PostgreSQL database | `test_db_and_api.py`, `test_failure_and_hardening.py` | All `/api/v1/*` | All 26 pages | `docs/api/openapi.json` | PASS |
| **D17** | Provincial data, forecasts and warnings | `test_regional.py`, `test_regional_api.py`, `regional.test.ts` | `/api/v1/regional/*` | Overview, Dengue Trends, Predictions, Risk Map, Early Warnings, Weather, Forecast Validation | `data/processed/regional/`, `docs/guides/regional-evaluation.md` | PASS |
| **M10** | React 19 Dashboard | `components.test.tsx`, `dashboard.spec.ts`, `methods.spec.ts` | All `/api/v1/*` | All 26 pages | `docs/images/01_*.png`–`22_*.png` | PASS |

## Partial / Known Scope Notes
- **D1 Spatial Proxy (national study):** Pakistan national weekly cases are paired with Karachi daily weather because Karachi/Sindh weekly archives span `< 3` outbreak seasons (`docs/architecture/data-feasibility.md`).
- **Local Execution:** Local verification and fresh-clone bootstrap run against the local PostgreSQL 18 cluster (`localhost:5433`).
