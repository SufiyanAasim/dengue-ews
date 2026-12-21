# Project Requirements & Traceability Matrix

**Project:** Dengue Outbreak Prediction and Early Warning System Using Numerical Methods  
**Target Region:** Karachi, Pakistan (subject to data availability fallback in [DECISIONS.md](decisions.md) D1)  
**Course:** Numerical Analysis (`GSC 321` / Lab `GSL-321`), Department of Software Engineering, Bahria University (Karachi Campus)  
**Source Documents:**
- [Proposal_Dengue_Predictor_Detailed.docx](proposal.docx)
- `NA.pdf`, the course lab manual (kept locally in `docs/source/`, not redistributed)

---

## 1. Functional Requirements (`A1`–`D12`)

The proposal defines 12 core functionalities across four groups (`A` Data, `B` Simulation & Calibration, `C` Forecast & Warning, `D` Analysis & Reporting). Each is assigned a stable traceability ID.

| ID | Proposal Group & Item | Requirement Description | Linked Module(s) |
| :--- | :--- | :--- | :--- |
| **A1** | A.1 Data import & cleaning | Load weekly dengue cases and weekly weather (`avg_temp`, `rainfall`, `humidity`) for the chosen region, align by week start (`week_start`), and flag every filled value (`is_interpolated`). | `M1`, `M9` |
| **A2** | A.2 Gap handling | Fill short gaps (up to 2 weeks) by interpolation; longer gaps are preserved as missing and reported rather than guessed. | `M1` |
| **B3** | B.3 Weather-driven outbreak simulation | Solve the host–vector (`SIR` human / `SI` mosquito) ODE system with Euler and RK4 at a selectable step size `h` (weeks). | `M2`, `M9` |
| **B4** | B.4 Automatic calibration | Fit the transmission scale `beta0` (specifically `log(beta0)`) to historical reported cases using Golden Section Search, recording every interval-narrowing step (`a, b, c, d, error_c, error_d`). | `M4`, `M9` |
| **B5** | B.5 Critical weather finder | Solve `R0^2(T) - 1 = 0` with Newton–Raphson (compared against Bisection) to determine the lower and upper critical temperatures between which dengue transmission is sustained. | `M5`, `M9` |
| **C6** | C.6 Case forecast | Produce expected weekly reported cases for the next 4–12 weeks (`horizon_weeks`), accompanied by an empirical back-test error range from strictly earlier forecast origins. | `M8`, `M9`, `M10` |
| **C7** | C.7 Peak prediction | Locate the primary outbreak peak week (fractional week, e.g. `10.4`) and expected peak cases as the root of `d(incidence)/dt = 0` via Bisection, and also report the prevalence peak (`dI/dt = 0`). | `M6`, `M9`, `M10` |
| **C8** | C.8 Burden estimate | Integrate the forecast incidence curve (new cases per week) to obtain total new cases and count weeks above a user-configurable hospital capacity (reported cases/week). | `M7`, `M9`, `M10` |
| **C9** | C.9 Risk level | Classify outbreak risk as `Low`, `Moderate`, `High`, or `Critical` from explicit configurable rules over forecast growth, predicted peak vs. capacity, and temperature vs. critical temperature. | `M8`, `M9`, `M10` |
| **D10** | D.10 Scenario simulation | Allow interactive perturbation of temperature or rainfall and recompute peak week, burden, and forecast curve shifts. | `M2`, `M7`, `M9`, `M10` |
| **D11** | D.11 Solver comparison | Compare Euler and RK4 against a fine-step reference (`h = 1/256` RK4, cross-checked against SciPy) across `h in {1, 1/2, 1/4, 1/8, 1/16, 1/32}` and report observed convergence orders via log-log slopes. | `M3`, `M10` |
| **D12** | D.12 Accuracy & back-testing | Evaluate rolling-origin forecasts strictly without look-ahead using MAE, RMSE, and relative error (where actual `>= 5` cases), benchmarked against persistence and same-week-last-year baselines, and check whether warnings fired in time. | `M8`, `M9`, `M10` |

---

## 2. Module Distribution (`M1`–`M10`)

| Module ID | Name (Proposal Owner) | Numerical Concept | Role & Concrete Output | Target Package |
| :--- | :--- | :--- | :--- | :--- |
| **M1** | Data acquisition & preprocessing (Umer) | Interpolation (Linear, Newton Divided Difference) | Fills short missing gaps (`<= 2` weeks) and supplies sub-weekly weather values to the ODE solver. Output: complete, provenance-tracked, gap-flagged dataset. | `dengue_ews.data`, `dengue_ews.numerics.interpolation` |
| **M2** | Epidemic model & simulation engine (Qureshi) | Euler method, Runge–Kutta 4 (RK4) | Solves the host–vector `SIR`/`SI` ODEs step by step. Euler is the baseline; RK4 is the primary solver. Output: simulated incidence and infected curves. | `dengue_ews.model`, `dengue_ews.numerics.ode` |
| **M3** | Solver accuracy study (Umer) | Numerical error analysis (absolute/relative error, order of convergence) | Runs Euler and RK4 across `h in {1, 1/2, 1/4, 1/8, 1/16, 1/32}` against `h = 1/256` RK4 reference (cross-checked with SciPy). Output: convergence table, log-log slopes, justified solver choice. | `dengue_ews.forecast.convergence`, `dengue_ews.numerics.errors` |
| **M4** | Calibration engine (Qureshi) | Golden Section Search + closed-form least squares | Minimizes `E(log(beta0)) = sum((simulated - reported)^2)` with `kappa = rho * N_h` solved analytically per evaluation, preceded by a coarse unimodality scan. Output: calibrated `beta0`, `kappa`, and full trace. | `dengue_ews.model.calibration`, `dengue_ews.numerics.optimize` |
| **M5** | Threshold analyzer (Qureshi) | Newton–Raphson + Golden Section + Bisection | Finds thermal optimum via Golden Section, then solves `R0^2(T) - 1 = 0` on both sides via Newton–Raphson (compared with Bisection). Output: lower/upper critical temperatures and iteration trace. | `dengue_ews.model.threshold`, `dengue_ews.numerics.roots` |
| **M6** | Peak detector (Qureshi) | Bisection method | Brackets sign change of `d(incidence)/dt` (and `dI/dt`) and halves interval to tolerance. Output: fractional peak week, peak cases, and iteration trace. | `dengue_ews.forecast.peak`, `dengue_ews.numerics.roots` |
| **M7** | Burden estimator (Umer) | Numerical integration (Trapezoidal, Simpson's 1/3 + 3/8) | Integrates forecast incidence to compute total new cases and weeks above capacity; cross-checked against cumulative incidence ODE state. Output: burden per scenario. | `dengue_ews.forecast.burden`, `dengue_ews.numerics.integrate` |
| **M8** | Forecast evaluation & early warning (Umer) | Error analysis (MAE, RMSE, relative error) & empirical quantiles | Runs strictly causal back-tests at 1–12 week horizons, computes empirical residual error bands, benchmarks baselines, and evaluates heuristic risk rules. Output: accuracy report and risk level (`Low`–`Critical`). | `dengue_ews.forecast.backtest`, `dengue_ews.forecast.risk` |
| **M9** | Backend API & database (Qureshi) | Integration of `M1`–`M8` | FastAPI endpoints serving stored offline calibration/back-test runs and light live computations, backed by PostgreSQL + SQLAlchemy 2.0 + Alembic. | `dengue_ews.api`, `dengue_ews.db` |
| **M10** | Dashboard (Umer) | Visualization of all results | React 18 + TypeScript + Tailwind + Plotly.js UI displaying forecasts, error bands, peaks, risk status, scenario sliders, and animated numerical method traces. | `frontend/` |

---

## 3. Numerical Method to Lab Manual (`NA.pdf`) Mapping

Every numerical algorithm implemented in `dengue_ews.numerics` maps directly to a lab experiment in Bahria University's Numerical Analysis Lab Manual (`GSL-321`, `NA.pdf`):

| Numerical Method | Project Usage | Lab Manual Reference | Lab Title in `NA.pdf` |
| :--- | :--- | :--- | :--- |
| **Absolute, Relative & Truncation Error** | Solver accuracy study (`M3`), back-test error metrics (`M8`), convergence order analysis | **Lab No. 2** (pp. 13–21) | *Measuring Errors, Types of Errors, Propagation of Errors, Round Off and Truncation Errors* |
| **EVT, IVT & MVT Foundations** | Bracketing guarantees for Bisection (`M5`, `M6`) and existence of optima (`M4`) | **Lab No. 3** (pp. 22–30) | *Extreme, Intermediate & Mean Value Theorems* |
| **Bisection Method** | Outbreak peak detection (`M6`, `d(incidence)/dt = 0` & `dI/dt = 0`) and threshold cross-check (`M5`) | **Lab No. 4** (pp. 31–37) | *Solution of Non-Linear Equations by Bisection Method & False Position Method* |
| **Newton–Raphson Method** | Critical temperature threshold `R0^2(T) - 1 = 0` (`M5`) | **Lab No. 5** (pp. 38–44) | *Solution of Non-Linear Equations by Newton-Raphson Method and Fixed-Point Iterative Method* |
| **Newton's Divided Difference Interpolation** | Filling short gaps (`<= 2` weeks, degree `<= 3` local window) and sub-weekly weather (`M1`, `D8`) | **Lab No. 7** (pp. 52–57); uniform-grid context in **Lab No. 6** (pp. 45–51) | *Interpolation - Newton's Divided Difference Formula & Lagrange's Interpolation* |
| **Numerical Differentiation** | Slope/rate estimation (`d(incidence)/dt`, `dI/dt`, thermal derivative checks where needed) | **Lab No. 8** (pp. 58–63) | *Differentiation - Newton's Forward & Newton's Backward Formula* |
| **Trapezoidal & Simpson's 1/3 Rule** | Burden estimation (`M7`, integrating incidence over forecast horizon) | **Lab No. 9** (pp. 64–71) | *Integration - Trapezoidal Rule & Simpson's One-Third Rule* |
| **Simpson's 3/8 Rule** | Composite integration tail handling when interval count is odd (`M7`, `D10`) | **Lab No. 10** (pp. 72–77) | *Integration - Simpson's Three-Eighth Rule, Integration with Unequal Segments* |
| **Euler's Method** | Baseline ODE solver for `SIR`/`SI` system (`M2`, `M3`) | **Lab No. 11** (pp. 78–83) | *Numerical Solution of ODEs - Euler's Method, Improvement of Euler's Method* |
| **Runge–Kutta 4 (RK4)** | Primary ODE solver (`M2`, `M3`) and `h = 1/256` reference solution | **Lab No. 12** (pp. 84–90) | *Numerical Solution of ODEs: Runge-Kutta Methods* |
| **Golden Section Search** | Calibrating `log(beta0)` (`M4`, `D3`) and locating `R0^2(T)` thermal optimum (`M5`, `D7`) | **Lab No. 13** (pp. 91–94) | *Numerical Optimization - Golden Section Search Method* |

*(Note: Lab No. 1 covers Python basics; Lab No. 14 covers LU Decomposition, which is not required for the scalar `beta0` / closed-form `kappa` calibration design in `D3`.)*

---

## 4. Technology Stack

| Layer | Proposed Technology | Notes / Pinning Policy |
| :--- | :--- | :--- |
| **Language & Runtime** | Python 3.12 | Enforced in `pyproject.toml` (`requires-python = ">=3.12,<3.13"` or `~=3.12.0`). |
| **Core Numerical & Data** | `numpy`, `pandas` | Pinned in `pyproject.toml`. Only array storage and elementwise math permitted in `numerics/`, `model/`, `forecast/`. |
| **Verification (Dev/Test Only)** | `scipy` | Listed strictly in `[project.optional-dependencies].dev`; forbidden in production numerical modules. |
| **Backend API** | FastAPI, Pydantic v2, Uvicorn | REST API with OpenAPI docs (`M9`). |
| **Database** | PostgreSQL 16, SQLAlchemy 2.0, Alembic | Relational storage for data, runs, traces, and forecasts (`M9`, `D14`). |
| **Frontend** | React 18 + TypeScript (Vite), Tailwind CSS, Plotly.js | Interactive dashboard (`M10`). |
| **Data Sources** | OpenDengue, WHO, NASA POWER API | Real historical epidemiological & meteorological data with provenance manifests. |
| **Quality & CI** | `pytest`, `ruff`, `mypy`, GitHub Actions, Docker Compose | Automated lint, type check, AST import guard, and unit tests on every commit. |

---

## 5. Database Tables

The 10 proposal tables plus the mandatory additions from Decision `D14` (`data_sources`, `case_definition`, `forecast_origin`, `weather_mode`, `code_version`, and `params` JSONB):

1. `data_sources` *(D14)* — `source_id` (PK), `name`, `url`, `licence`, `retrieved_at`, `sha256`, `notes`.
2. `regions` — `region_id` (PK), `name`, `province`, `population`.
3. `dengue_cases` — `id` (PK), `region_id` (FK), `source_id` (FK, *D14*), `week_start`, `reported_cases`, `case_definition` (*D14*), `is_interpolated`.
4. `weather_data` — `id` (PK), `region_id` (FK), `source_id` (FK, *D14*), `week_start`, `avg_temp`, `rainfall`, `humidity`, `is_interpolated`.
5. `model_runs` — `run_id` (PK), `region_id` (FK), `method` (`Euler`/`RK4`), `step_h`, `beta0`, `reporting_frac`, `train_start`, `train_end`, `forecast_origin` (*D14*), `weather_mode` (*D14*), `code_version` (*D14*), `params` (JSONB, *D14*), `created_at`.
6. `calibration_trace` — `id` (PK), `run_id` (FK), `iteration`, `a`, `b`, `c`, `d`, `error_c`, `error_d`.
7. `threshold_results` — `id` (PK), `run_id` (FK), `root_type` (`lower`/`upper`), `start_guess`, `iteration`, `T_value`, `residual`.
8. `peak_results` — `id` (PK), `run_id` (FK), `iteration`, `week_low`, `week_high`, `mid`, `slope`, `peak_week`, `peak_cases`.
9. `forecasts` — `id` (PK), `run_id` (FK), `week_start`, `predicted_cases`, `lower`, `upper`, `risk_level`.
10. `burden_results` — `id` (PK), `run_id` (FK), `scenario`, `rule` (`Trapezoidal`/`Simpson`), `total_new_cases`, `weeks_above_capacity`.
11. `error_metrics` — `id` (PK), `run_id` (FK), `horizon_weeks`, `mae`, `rmse`, `relative_error`, `method`.
