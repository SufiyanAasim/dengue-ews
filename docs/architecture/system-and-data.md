# 1. System Architecture, Data Sources & Preprocessing

## 1.1 System Architecture
The **Dengue Outbreak Prediction and Early Warning System** is structured as a modular monorepo separating from-scratch numerical algorithms from domain modeling, forecasting, persistence, and visualization:

- **Numerical Engine (`src/dengue_ews/numerics/`)**: Pure NumPy-array implementations of interpolation, quadrature, Euler/RK4 ODE solvers, root-finding, optimization, and error analysis (no `scipy`, `sklearn`, `statsmodels`, or `np.interp`/`np.polyfit`/`np.trapz`/`np.gradient`).
- **Epidemic Model (`src/dengue_ews/model/`)**: Host–vector SIR/SI ODEs, Mordecai et al. (2017) thermal traits, weekly weather forcing, recent-window Golden Section calibration, and threshold/peak/burden analyzers.
- **Forecasting & Back-Testing (`src/dengue_ews/forecast/`)**: Strictly causal `forecast()`, persistence and seasonal-naive baselines, multiprocessing rolling-origin back-tests, empirical residual quantiles (`back-test error range`), heuristic risk rules (`risk_rules.yaml`), and data-driven verdict generation.
- **Provincial Forecast (`src/dengue_ews/forecast/regional.py`)**: Ridge regression on recent growth and season, solved with the project's Gaussian elimination, with levels, warnings and a rolling-origin back-test. It drives the main pages ([regional-forecast.md](../guides/regional-forecast.md)).
- **Persistence & API (`src/dengue_ews/db/`, `src/dengue_ews/api/`)**: PostgreSQL + SQLAlchemy 2.1 + Alembic (12 tables including `data_sources` per D14 and `weather_history` per D16) and FastAPI `/api/v1` with Pydantic v2 validation and RFC 7807 `application/problem+json` errors.
- **Frontend (`frontend/`)**: React 19 + TypeScript + Vite + Tailwind CSS + Plotly.js + KaTeX (26 pages in seven sections, including 8 interactive numerical method pages).

## 1.2 Data Sources & Preprocessing

The main pages use weekly suspected cases by province from the NIH bulletins since May 2023, described in the [data research report](data-research.md). The rest of this section covers the national study of 2013–2017, on which the numerical methods are shown.

- **Region & Resolution (D1):** `Pakistan (National)`, `Week` (ISO week starting Monday), spanning `256` total calendar weeks (`106` observed case weeks across outbreak seasons `[2013, 2014, 2017]`; `256` observed weather weeks).
- **Case Data:** OpenDengue V1.4 (`Temporal_extract_V1_4.zip`, `Confirmed` weekly national counts).
- **Weather Data:** NASA POWER daily point API at Karachi (`24.86 N, 67.01 E`) aggregated to ISO weeks (`T2M`, `PRECTOTCORR`, `RH2M`), cross-checked against NOAA GHCN-Daily station `PKM00041780` with Pearson $r = 0.987$ (temperature) and $r = 0.8085$ (rainfall). The full 1981+ weekly record (`data/processed/weekly_weather_karachi.csv`) supplies the 10-year climatology used by forecasts.
- **Causal Gap Handling (D8):** Gaps $\le 2$ weeks are filled causally via linear interpolation (or windowed Newton divided difference of degree $\le 3$) and flagged `is_interpolated`; gaps $> 2$ weeks remain missing (`NaN`).

## 1.3 Mandatory Data Limitation & Scientific Note
> **Data Limitation (D1):** Publicly available weekly dengue surveillance for Karachi (Admin2, 2021–2022) and Sindh (Admin1, 2020–2022) spans fewer than 3 distinct outbreak seasons. Per Decision D1, this study uses National Weekly (`Pakistan (National)`, 2013–2017, `106` confirmed weekly observations across 3 outbreak seasons) paired with Karachi daily weather (`24.86 N, 67.01 E`) as a stated spatial proxy.

> **Scientific Note (Susceptible Depletion):** Reported cases are a very small fraction of the national population ($N_h = 241,499,431$), so susceptible depletion ($S_h / N_h$) is negligible within a season. Forecasts therefore run the model in its linear regime ($s \approx 1$) and the seasonal trend is driven by temperature. The earlier whole-history fit from a $10^{-6}$ seed contradicted this note: it left only `legacy_s_end_2013 = 0.0605` of the population susceptible after 2013, and adding 2017 forced a reporting fraction `legacy_rho_2017 = 2.476` (more than 100% of people). That fit is kept only for comparison (D16).
