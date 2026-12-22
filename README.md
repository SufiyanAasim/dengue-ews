<div align="center">

<img src="frontend/public/favicon.svg" alt="Dengue EWS app icon" width="96" height="96" />

# Dengue EWS

**Dengue forecasts and outbreak warnings for the provinces of Pakistan, from official weekly bulletins, with measured errors, from-scratch numerical methods and a traceable technical workspace**

[![Python](https://img.shields.io/badge/Python-3.12%20%7C%203.13-0f766e?style=flat&logo=python&logoColor=white)](docs/development/development.md)
[![Version](https://img.shields.io/badge/version-v4.0.0-0f766e?style=flat)](docs/releases/v4.0.0.md)
[![Release](https://img.shields.io/badge/name-Painkiller-167fa8?style=flat)](docs/releases/v4.0.0.md)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.168-009688?style=flat&logo=fastapi&logoColor=white)](docs/api/api.md)
[![React](https://img.shields.io/badge/React-18-61dafb?style=flat&logo=react&logoColor=black)](frontend/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-336791?style=flat&logo=postgresql&logoColor=white)](render.yaml)
[![Tests](https://github.com/SufiyanAasim/dengue-ews/actions/workflows/test.yml/badge.svg?branch=main)](.github/workflows/test.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-22c55e?style=flat)](LICENSE)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-e9a23b?style=flat)](CONTRIBUTING.md)

Read the current dengue situation by province in plain language, see expected cases
for the next 1–12 weeks, check how often past warnings were right, and follow every
number back to its bulletin, method and test.

[**Web app**](https://dengue-ews.vercel.app) · [**Painkiller notes**](docs/releases/v4.0.0.md) · [**API docs**](https://dengue-ews-api.onrender.com/docs) · [**API health**](https://dengue-ews-api.onrender.com/api/v1/health) · [**User guide**](docs/guides/user-guide.md) · [**Changelog**](CHANGELOG.md) · [**Roadmap**](ROADMAP.md) · [**Report a bug**](.github/ISSUE_TEMPLATE/bug_report.yml)

</div>

---

> [!IMPORTANT]
> **Read this first.** The data comes from the weekly bulletins of the National Institute of Health
> (NIH) and ends with the week to 22 November 2026; bulletins appear some weeks late. Counts are
> **suspected** cases. The forecasts have smaller errors than "next weeks = this week" for all three
> provinces, but the gain in the first four weeks is small (10–22%) and **they have been too low
> during outbreaks**. Islamabad has only a trial forecast, Punjab has not reported since March 2025,
> and Karachi has no forecast because weekly data for the city covers only 11 weeks. **Not for clinical or emergency use.**

---

## ✨ Features

### 🩺 Situation by province

- **Suspected cases of the newest week** for Sindh, Khyber Pakhtunkhwa, Balochistan, Punjab and
  Islamabad, with the change, the rate per 100,000 people and the usual level for the season.
- A written summary and preparedness considerations, generated from the data and the forecast.
- The date and age of the newest bulletin on every main page.

### 📈 Forecasts with measured error

- Expected weekly cases for the next **1–12 weeks** in Sindh, Khyber Pakhtunkhwa and Balochistan, and
  as a trial in Islamabad.
- For Punjab, the counts of the same weeks in its last reported season, marked as no forecast.
- **Run forecast** fits the model on the server for any start week since May 2024, using only the
  weeks up to it, and shows what was reported afterwards.
- A range built from the errors of earlier forecasts, the direction, and the expected peak week.
- Chosen by a rolling back-test against "no change", the same week last year, the same model with
  weather, and the host–vector model.

### 🚨 Early warnings with a track record

- **Normal / Elevated / High / Critical** from each province's own past.
- A **warning** when the expected cases reach the High level within four weeks, an **alert** when
  past errors make that at least 50% likely, a **watch** when only the upper end of the range does.
- Back-test for the three main provinces: 44 of 48 weeks with a warning were followed by a High week
  within four weeks, but it caught only 44 of 64 such weeks. Alerts and warnings together caught 57
  of 64, with 14 false alarms in 71 weeks. The record is shown per province.

### 🗺️ Map and districts

- Province levels on a map, and reported cases by district for Khyber Pakhtunkhwa and Sindh in the
  weeks for which NIH publishes them, Karachi included.
- Areas without a forecast are marked, with the reason.

### 🌦️ Weather and environment

- Observed weather, the 2010–2022 average, a 16-day forecast, and how suitable the temperature is for
  transmission.
- The result of the test whether weather improves the case forecast. It did not, so it is not used.

### 🧮 From-scratch numerical engine

- Euler and classical RK4, Bisection, Newton–Raphson, Golden Section Search, linear and Newton
  divided-difference interpolation, trapezoid, composite Simpson 1/3 + 3/8, and Gaussian elimination
  with partial pivoting.
- Observed convergence orders, step-by-step iterations and a SciPy cross-check on the method pages.
- No SciPy, scikit-learn or statsmodels in `numerics/`, `model/` or `forecast/`, enforced by a
  static audit and a test.

### 🔬 Data & Methodology workspace

- Data sources, data quality, forecast validation with every past warning, model equations, critical
  temperature, model comparison, back-testing, error analysis and technical parameters.
- The **national study 2013–2017**: the host–vector (SIR/SI) model on confirmed national cases, with
  weather scenarios. The numerical method pages run on it.
- Every method page explains what the method does, why the system needs it, where it is
  implemented and where it stops working.

### 🧪 Quality and provenance

- Every past forecast uses only what was known at the time; leakage is checked by tests.
- Bulletin rows are added up against the printed totals, and the monthly sums against OpenDengue
  (correlation 0.96 over 41 months).
- Missing reports stay missing: no case count is interpolated or read as zero.
- SHA-256 manifest for the raw downloads and a station cross-check of the weather.

---

## 📸 Screenshots

| Overview | Predictions |
| :---: | :---: |
| ![Overview page](docs/images/01_overview.png) | ![Predictions page](docs/images/04_forecast.png) |
| **Early Warnings** | **Risk Map** |
| ![Early Warnings page](docs/images/18_warnings.png) | ![Risk Map page](docs/images/19_risk_map.png) |
| **Weather & Environment** | **Golden Section method** |
| ![Weather page](docs/images/20_environment.png) | ![Golden Section page](docs/images/11_method_golden.png) |

---

## 🏗️ Architecture

```text
┌──────────────────────────────────────────────────────────────────────────┐
│                        React dashboard (Vercel)                          │
│ Overview · Dengue Trends · Predictions · Risk Map · Early Warnings       │
│ Weather · Data & Methodology workspace with 8 numerical method pages     │
└────────────────────────────────────┬─────────────────────────────────────┘
                                     │ HTTPS + JSON
                                     ▼
┌──────────────────────────────────────────────────────────────────────────┐
│                     FastAPI service /api/v1 (Render)                     │
│ 41 endpoints · RFC 7807 errors · request ids · rate limit · time limit   │
└──────────────────┬────────────────────────────────────┬──────────────────┘
                   │ stored runs                        │ live computation
                   ▼                                    ▼
┌─────────────────────────────────────┐┌───────────────────────────────────┐
│ PostgreSQL 16 (Render)              ││ Python package dengue_ews         │
│ 12 tables: cases, weather, history, ││ numerics  from-scratch methods    │
│ model runs, traces, forecasts,      ││ model     host–vector equations   │
│ thresholds, peaks, burden, metrics  ││ forecast  back-test and warnings  │
└──────────────────┬──────────────────┘└────────────────┬──────────────────┘
                   │                                    │
                   └─────────────────┬──────────────────┘
                                     ▼
┌──────────────────────────────────────────────────────────────────────────┐
│ data pipeline: PDF extraction, totals check, weekly alignment, checksums │
│ NIH bulletins · OpenDengue · NASA POWER · NOAA station · Open-Meteo      │
└──────────────────────────────────────────────────────────────────────────┘
```

Calibration, the back-test and the solver study run through the CLI and are stored in
PostgreSQL. The API serves those results and runs light computations on request. Details:
[system and data](docs/architecture/system-and-data.md),
[model and methods](docs/architecture/model-and-methods.md) and
[design decisions](docs/architecture/decisions.md).

### The models in brief

**Provincial forecast.** For every province and number of weeks ahead, a ridge regression predicts
the growth of log(1 + cases) from recent growth and the time of year. The normal equations are solved
with the project's own Gaussian elimination. Method and rules:
[regional-forecast.md](docs/guides/regional-forecast.md). Results:
[evaluation report](docs/guides/regional-evaluation.md).

**Host–vector model.** Humans move between susceptible, infectious and recovered (SIR); mosquitoes are
susceptible or infectious (SI), with rates that depend on temperature (Mordecai et al., 2017). It runs
the national study, the critical temperatures, the scenarios and the numerical method pages. On the
provincial data it was less accurate than the regression, so it does not make those forecasts.

---

## 🛠️ Technology stack

| Layer | Technology |
| --- | --- |
| Numerics and model | Python 3.12 / 3.13 · NumPy · pandas |
| Verification | SciPy, only as a reference in tests, audits and the method-page cross-checks |
| API | FastAPI 0.168 · Pydantic v2 · Uvicorn |
| Database | PostgreSQL 16 · SQLAlchemy 2.1 · Alembic · psycopg 3 |
| Dashboard | React 19 · TypeScript 5 · Vite 7 · Tailwind CSS 3 · Plotly.js · KaTeX |
| Testing | pytest · Vitest · Testing Library · Playwright |
| Quality | ruff · mypy (strict) · ESLint · static, math and authenticity audits |
| Delivery | GitHub Actions · Render Blueprint · Vercel |

---

## 📦 App versions

| Version | Name | Milestone | Highlights |
| --- | --- | --- | --- |
| [v4.0.0](docs/releases/v4.0.0.md) | **Painkiller** | Provincial forecasts | NIH data to November 2026, forecasts and outbreak warnings by province, alert level, map and weather pages, data refresh |
| [v3.0.0](docs/releases/v3.0.0.md) | **Antibiotic** | Product redesign | Generated situation summary, Predictions, Early Warnings track record, honest Risk Map, Data & Methodology workspace |
| [v2.0.0](docs/releases/v2.0.0.md) | **Tablet** | Live deployment | API and database on Render, dashboard on Vercel, deployment workflows, Docker setup removed |
| [v1.0.0](docs/releases/v1.0.0.md) | **Syrup** | Foundation | Host–vector model, from-scratch numerics, 82-origin back-test, 34-endpoint API, first dashboard |

Tags use the exact version (`v4.0.0`) and the tag message carries the name
(`v4.0.0 — Painkiller`). Render and Vercel deploy `main`; the version that is live right now is
the `code_version` in [`/api/v1/health`](https://dengue-ews-api.onrender.com/api/v1/health) and in
the dashboard's sidebar footer. The free Render instance sleeps when idle, so the first request
can take about a minute.

---

## 🚀 Getting started

### Requirements

- Python 3.12 or 3.13.
- Node.js 22 or newer.
- PostgreSQL 16.

### Clone and install

```bash
git clone https://github.com/SufiyanAasim/dengue-ews.git
cd dengue-ews
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -e ".[dev,data]"
cp .env.example .env
```

PowerShell users can replace `cp` with `Copy-Item`. Create the database named in `DATABASE_URL`
before the next step.

### Start the API

```bash
python -m dengue_ews.cli bootstrap            # migrate, load, calibrate, back-test, forecast
uvicorn dengue_ews.api.app:app --reload       # http://localhost:8000/docs
```

`bootstrap` is safe to repeat; it reuses the cached back-test when the data and version match.

### Start the dashboard

In a second terminal:

```bash
cd frontend
npm ci
npm run dev                                   # http://localhost:5173
```

The Vite server passes `/api` to port 8000. The [Makefile](Makefile) wraps the common commands
(`make bootstrap`, `make run-api`, `make run-frontend`, `make test`, `make lint`, `make audit`).

### Ask for a forecast

```bash
curl -X POST http://localhost:8000/api/v1/regional/forecast \
  -H "Content-Type: application/json" \
  -d '{"region": "sindh", "horizon_weeks": 8}'
```

| Endpoint | Purpose |
| --- | --- |
| `GET /api/v1/health` | Service, database and version |
| `GET /api/v1/regional/outlook` | Forecast, level and warning of every province |
| `POST /api/v1/regional/forecast` | Fit and run the forecast from any start week |
| `GET /api/v1/regional/evaluation` | Back-test and warning record of a province |
| `GET /api/v1/regional/districts` | Reported cases by district |
| `GET /api/v1/regional/environment` | Observed, usual and forecast weather |
| `POST /api/v1/scenario` | Warmer or wetter what-if against the baseline |
| `POST /api/v1/thresholds` | Critical temperatures where R₀² = 1 |
| `GET /api/v1/backtest/summary` | Back-test metrics, verdict and warning skill |

### Update the data

```bash
python scripts/refresh_data.py                # new bulletins, weather, checks, back-test, reports
python -m dengue_ews.cli load-data
```

NIH offers no programming interface, so the refresh reads the PDF tables. A scheduled workflow looks
for new bulletins every Monday; publishing them is a normal commit. Details:
[processing log](data/metadata/processing_log.md).

All 41 endpoints: [API reference](docs/api/api.md) · [OpenAPI schema](docs/api/openapi.json).

---

## ⚙️ Configuration

Settings come from environment variables or `.env`; [.env.example](.env.example) documents each one.

| Variable | Required | Default | Description |
| --- | --- | --- | --- |
| `DATABASE_URL` | Yes | `postgresql+psycopg://postgres:postgres@localhost:5432/dengue_ews` | PostgreSQL connection; `postgres://` URLs also work |
| `FRONTEND_ORIGIN` | Production | `http://localhost:5173` | Comma-separated browser origins allowed by CORS |
| `FRONTEND_ORIGIN_REGEX` | No | Unset | Extra allowed origins as a pattern, for example Vercel previews |
| `LOG_LEVEL` | No | `INFO` | Application log level |
| `REQUEST_TIMEOUT_SECONDS` | No | `30` | Time limit per request |
| `RATE_LIMIT_PER_MINUTE` | No | `600` | Requests per minute per client IP |
| `BACKTEST_WORKERS` | No | CPU count − 1 | Processes for recomputing the back-test; `1` on Render |
| `TEST_DATABASE_URL` | Tests only | Unset | Separate database for `pytest`; its tables are dropped and recreated |
| `VITE_API_BASE_URL` | Production | Unset | API address without `/api/v1`, read when the dashboard is built |

Model parameters are in [`params.yaml`](src/dengue_ews/model/params.yaml) and warning rules in
[`risk_rules.yaml`](src/dengue_ews/forecast/risk_rules.yaml).

### Deployment

| Part | Host | Configuration |
| --- | --- | --- |
| API and PostgreSQL | Render | [render.yaml](render.yaml) |
| Dashboard | Vercel, root directory `frontend` | [frontend/vercel.json](frontend/vercel.json) |

Step by step: [deployment guide](docs/deployment/deployment.md).

---

## 🗂️ Project structure

```text
dengue-ews/
├── .github/
│   ├── ISSUE_TEMPLATE/       # Bug, feature, question, documentation and security forms
│   ├── workflows/            # Lint, test, build, security, data refresh, deploys
│   ├── CODEOWNERS
│   ├── PULL_REQUEST_TEMPLATE.md
│   └── dependabot.yml
├── data/
│   ├── raw/                  # Downloaded sources (not in git) and MANIFEST.json checksums
│   ├── interim/              # Extraction log for the NIH bulletins
│   ├── metadata/             # Dataset inventory, dictionary, processing log, quality report
│   ├── processed/            # Weekly cases and weather, study outputs, back-test cache
│   └── reference/            # Published totals, used only for sanity checks
├── docs/
│   ├── api/                  # API reference and OpenAPI schema
│   ├── architecture/         # Requirements, data, model and design decisions
│   ├── deployment/           # Render and Vercel guide
│   ├── development/          # Setup, rules, performance and verification
│   ├── guides/               # User guide, methods, calibration, back-test, viva questions
│   ├── images/               # Screenshots and study figures
│   ├── releases/             # Release notes per version
│   └── troubleshooting/      # Common deployment, setup and model questions
├── frontend/
│   ├── e2e/                  # Playwright tests against the real API and database
│   └── src/
│       ├── api/              # Typed client and types generated from OpenAPI
│       ├── components/       # Layout, charts, provenance and method introductions
│       ├── lib/              # Turns API data into the plain-language summaries
│       ├── pages/            # Main pages, methodology/, methods/ and national/
│       └── test/             # Vitest unit and component tests
├── notebooks/                # Exploratory notebook for the first methods
├── scripts/                  # Downloads, studies, report generators and audits
├── src/dengue_ews/
│   ├── numerics/             # Interpolation, integration, ODE, roots, optimisation, linear, errors
│   ├── model/                # Host–vector equations, thermal traits, calibration, analysers
│   ├── forecast/             # Provincial forecast and warnings; national forecaster, back-tests
│   ├── data/                 # Weekly alignment, gap handling, checksums, PDF extraction
│   ├── db/                   # SQLAlchemy models, Alembic migrations, loaders
│   ├── api/                  # FastAPI app, routes, schemas and error handling
│   ├── verification/         # SciPy cross-checks
│   └── cli.py                # migrate, load-data, run-*, bootstrap
├── tests/                    # pytest suite
├── render.yaml               # Render Blueprint: API and PostgreSQL
├── pyproject.toml            # Package, pinned dependencies and tool settings
├── Makefile                  # Shortcuts for the common commands
├── CHANGELOG.md
├── CODE_OF_CONDUCT.md
├── CONTRIBUTING.md
├── LICENSE
├── RELEASE.md
├── ROADMAP.md
├── SECURITY.md
├── SUPPORT.md
└── README.md
```

---

## 🧠 Numerical methods and where they are used

| Method | Used for | Code |
| --- | --- | --- |
| Linear and Newton divided-difference interpolation | Weather between weekly values; case gaps of up to 2 weeks | [`interpolation.py`](src/dengue_ews/numerics/interpolation.py) |
| Euler and classical RK4 | Solving the host–vector equations | [`ode.py`](src/dengue_ews/numerics/ode.py) |
| Golden Section Search | Fitting β₀; temperature of highest transmission | [`optimize.py`](src/dengue_ews/numerics/optimize.py) |
| Newton–Raphson | Critical temperatures, where R₀²(T) = 1 | [`roots.py`](src/dengue_ews/numerics/roots.py) |
| Bisection | Peak week and capacity crossings | [`roots.py`](src/dengue_ews/numerics/roots.py) |
| Trapezoid and Simpson 1/3 + 3/8 | Total expected cases over the forecast | [`integration.py`](src/dengue_ews/numerics/integration.py) |
| Gaussian elimination with partial pivoting | Fitting the provincial forecast | [`linear.py`](src/dengue_ews/numerics/linear.py) |
| MAE, RMSE, relative error, observed order | Judging forecasts and solvers | [`errors.py`](src/dengue_ews/numerics/errors.py) |

---

## 🧪 Testing

```bash
ruff check src tests scripts && mypy src
pytest --cov=dengue_ews.numerics --cov-fail-under=90     # set TEST_DATABASE_URL for the DB tests
python scripts/audit_static.py
python scripts/audit_math.py
python scripts/audit_authenticity.py

cd frontend
npm run lint && npm run typecheck && npm test && npm run build
npx playwright test                                      # needs the API and dashboard running
```

122 backend tests pass, with 96% line coverage of `numerics/`; the ones that read the raw NIH
bulletins are skipped where those files are absent. The dashboard has 20 unit and component tests and
5 end-to-end tests that compare the pages with the running API. The
[verification matrix](docs/development/verification-matrix.md) links each requirement to its tests.

---

## 🛡️ Security

The API holds no user accounts or personal data. Inputs are validated, errors carry no stack
traces, requests are rate and time limited, and CORS allows only the configured origins. Report
vulnerabilities privately using [SECURITY.md](SECURITY.md).

This remains an academic demonstration, not a surveillance service. Operational use would need
timely confirmed case reports, validation on more seasons and review by public-health professionals.
[Results and limits](docs/guides/results-and-limits.md) says what the system cannot claim.

---

## 👥 Authors

<table>
  <tr>
    <td align="center">
      <a href="https://github.com/SufiyanAasim">
        <img src="https://github.com/SufiyanAasim.png" width="72" alt="SufiyanAasim"/><br/>
        <sub><b>M Sufiyan Aasim</b></sub>
      </a><br/>
      <a href="https://github.com/SufiyanAasim"><sub>@SufiyanAasim</sub></a><br/>
      <sub>Main Author · MLOps Engineer</sub><br/>
      <sub><code>sufiyanaasim@outlook.com</code></sub>
    </td>
    <td align="center">
      <a href="https://github.com/UmerCodes19">
        <img src="https://github.com/UmerCodes19.png" width="72" alt="UmerCodes19"/><br/>
        <sub><b>Muhammad Umer Qureshi</b></sub>
      </a><br/>
      <a href="https://github.com/UmerCodes19"><sub>@UmerCodes19</sub></a><br/>
      <sub>Developer · Numerics, API &amp; DB</sub><br/>
      <sub><code>umerqureshi.dev@gmail.com</code></sub>
    </td>
    <td align="center">
      <a href="https://github.com/MuhammadUmerrrrr">
        <img src="https://github.com/MuhammadUmerrrrr.png" width="72" alt="MuhammadUmerrrrr"/><br/>
        <sub><b>Muhammad Umer</b></sub>
      </a><br/>
      <a href="https://github.com/MuhammadUmerrrrr"><sub>@MuhammadUmerrrrr</sub></a><br/>
      <sub>Developer · Frontend &amp; Docs</sub><br/>
      <sub><code>muhammadumer99998@gmail.com</code></sub>
    </td>
  </tr>
</table>

### Who owns what

| Domain | Modules | Owner & Contact |
| --- | --- | --- |
| **Model, calibration & forecasting** | `model/` · `forecast/` · `data/` | M Sufiyan Aasim — [@SufiyanAasim](https://github.com/SufiyanAasim) (`sufiyanaasim@outlook.com`) |
| **MLOps, audits, CI & deployment** | `.github/workflows/` · `scripts/audit_*.py` · `render.yaml` · `frontend/vercel.json` | M Sufiyan Aasim — [@SufiyanAasim](https://github.com/SufiyanAasim) (`sufiyanaasim@outlook.com`) |
| **Numerical methods engine** | `src/dengue_ews/numerics/` | Muhammad Umer Qureshi — [@UmerCodes19](https://github.com/UmerCodes19) (`umerqureshi.dev@gmail.com`) |
| **REST API & database layer** | `src/dengue_ews/api/` · `src/dengue_ews/db/` | Muhammad Umer Qureshi — [@UmerCodes19](https://github.com/UmerCodes19) (`umerqureshi.dev@gmail.com`) |
| **React dashboard & documentation** | `frontend/` · `docs/` | Muhammad Umer — [@MuhammadUmerrrrr](https://github.com/MuhammadUmerrrrr) (`muhammadumer99998@gmail.com`) |

See [CONTRIBUTING.md](CONTRIBUTING.md) and the [Code of Conduct](CODE_OF_CONDUCT.md) to get involved.

---

## ❓ FAQ

**Is this live data?** No. It is as current as the newest NIH bulletin, which appears some weeks after the week it describes. Only the weather forecast is fetched live.

**Why is there no forecast for Karachi?** NIH lists its districts in only 11 weeks. A forecast needs several seasons, and splitting the Sindh total would invent numbers. The [research report](docs/architecture/data-research.md) says which data would change this.

**Why is weather not used in the forecast?** It was tested and gave no gain over the three provinces together. The time of year already carries the usual weather.

**Why no SciPy?** The project shows how the methods work, so they are written from scratch. SciPy is used only to check them: in tests, audits and the comparison shown on the method pages.

**Why does the Critical Temperature page sometimes say "no sustained transmission"?** The critical temperatures depend on the calibrated transmission scale, which is small late in a season.

**Can I trust the warning level?** Treat it as a prompt to look at local surveillance, not as a clinical decision. See [results and limits](docs/guides/results-and-limits.md).

---

## 📄 License

[MIT License](LICENSE) © 2026 M Sufiyan Aasim, Muhammad Umer Qureshi, Muhammad Umer.

Data keeps its own licence: NIH bulletins (public official reports), Open-Meteo (CC BY 4.0), OCHA HDX boundaries (CC BY-IGO), OpenDengue (CC BY 4.0), NASA POWER (public domain), NOAA GHCN-Daily (public domain).

## 🙏 Acknowledgements

- **Provincial cases**: National Institute of Health, Islamabad, IDSR Weekly Public Health Bulletin.
- **National cases**: OpenDengue V1.4, Clarke et al., global dengue surveillance database (CC BY 4.0).
- **Weather**: NASA Langley Research Center POWER Project, funded through the NASA Earth Science Applied Sciences Program. Weather forecast by Open-Meteo.com.
- **Population and map**: Pakistan Bureau of Statistics, Census 2023; OCHA HDX administrative boundaries.
- **Cross-check**: NOAA GHCN-Daily station PKM00041780 (Jinnah International Airport, Karachi).
- **Thermal traits**: Mordecai et al. (2017), *PLOS Neglected Tropical Diseases*, doi:10.1371/journal.pntd.0005568.

---

<div align="center">

⭐ **Star this repo if you like seeing every numerical method run step by step on real data.**

[Report Bug](.github/ISSUE_TEMPLATE/bug_report.yml) · [Request Feature](.github/ISSUE_TEMPLATE/feature_request.yml) · [Changelog](CHANGELOG.md) · [Support](SUPPORT.md)

</div>
