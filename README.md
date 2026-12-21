<div align="center">

<img src="frontend/public/favicon.svg" alt="Dengue EWS app icon" width="96" height="96" />

# Dengue EWS

**Dengue outbreak prediction and early warning for Pakistan, with from-scratch numerical methods, measured forecast error, rule-based warnings and a traceable technical workspace**

[![Python](https://img.shields.io/badge/Python-3.12%20%7C%203.13-0f766e?style=flat&logo=python&logoColor=white)](docs/development/development.md)
[![Version](https://img.shields.io/badge/version-v3.0.0-0f766e?style=flat)](docs/releases/v3.0.0.md)
[![Release](https://img.shields.io/badge/name-Antibiotic-167fa8?style=flat)](docs/releases/v3.0.0.md)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.168-009688?style=flat&logo=fastapi&logoColor=white)](docs/api/api.md)
[![React](https://img.shields.io/badge/React-18-61dafb?style=flat&logo=react&logoColor=black)](frontend/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-336791?style=flat&logo=postgresql&logoColor=white)](render.yaml)
[![Tests](https://github.com/SufiyanAasim/dengue-ews/actions/workflows/test.yml/badge.svg?branch=main)](.github/workflows/test.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-22c55e?style=flat)](LICENSE)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-e9a23b?style=flat)](CONTRIBUTING.md)

Read the dengue situation in plain language, see expected cases for the next
4–12 weeks, check how often past warnings were right, and follow every number
back to its data source, equation and numerical method.

[**Web app**](https://dengue-ews.vercel.app) · [**Antibiotic notes**](docs/releases/v3.0.0.md) · [**API docs**](https://dengue-ews-api.onrender.com/docs) · [**API health**](https://dengue-ews-api.onrender.com/api/v1/health) · [**User guide**](docs/guides/user-guide.md) · [**Changelog**](CHANGELOG.md) · [**Roadmap**](ROADMAP.md) · [**Report a bug**](.github/ISSUE_TEMPLATE/bug_report.yml)

</div>

---

> [!IMPORTANT]
> **Read this first.** The case data ends on 20 November 2017, so the dashboard runs in
> *historical demonstration mode*. Across 82 past start weeks the model beats "next week = this
> week" (mean MAE skill **+0.116**) and the seasonal average (**+0.400**), which it labels
> *moderate skill (not yet accurate)*. When its settings are chosen without the season being
> tested, skill against persistence falls to **−0.064**. Warning levels are heuristic rules.
> **Not for clinical or emergency use.**

Built for the Numerical Analysis course (GSC 321 / GSL-321) at Bahria University, Karachi Campus.

---

## ✨ Features

### 🩺 Situation overview

- **Generated summary** of the latest reported week, the change from the week before and the
  expected direction, written from the data and the stored forecast.
- **Warning level with its meaning** and the rule that set it, next to four key figures.
- Reported and predicted cases on one chart, with the range of past forecast errors shaded.
- **Historical demonstration mode** notice, and the date of the latest data in the top bar.

### 📈 Predictions with measured error

- Weekly case forecasts for the next **4–12 weeks**, refitted to the 8 weeks before the start week.
- Three weather assumptions: 10-year average, repeat the start week, or a labelled hindcast.
- Past start weeks show what was reported afterwards, next to what the model expected.
- `peak_status` says when cases are still rising at the end of the period instead of reporting a
  false peak.
- **Weather scenarios** compare the baseline with a warmer or wetter what-if.

### 🚨 Early warnings with a track record

- **Low / Moderate / High / Critical** levels from documented rules in
  [`risk_rules.yaml`](src/dengue_ews/forecast/risk_rules.yaml).
- 14 of 17 High or Critical warnings (**82%**) were followed within 4 weeks by a week at or above
  the planning capacity of 500 reported cases.
- 14 of 22 start weeks that led into such a week (**64%**) had a warning; the rest are shown as
  misses, not hidden.
- Lead time before the peak is listed for every back-tested season.

### 🗺️ Honest coverage

- **Dengue Trends** compares outbreak seasons week by week and lists totals per year.
- **Risk Map** lists which areas have a forecast. Only national weekly data supports one, so
  provinces and cities are marked "Not available" rather than given an invented level.

### 🧮 From-scratch numerical engine

- Euler and classical RK4, Bisection, Newton–Raphson, Golden Section Search, linear and Newton
  divided-difference interpolation, trapezoid and composite Simpson 1/3 + 3/8.
- Observed convergence orders, step-by-step iterations and a SciPy cross-check on the method pages.
- No SciPy, scikit-learn or statsmodels in `numerics/`, `model/` or `forecast/`, enforced by a
  static audit and a test.

### 🔬 Data & Methodology workspace

- Data sources, data quality, model equations, critical temperature, model comparison,
  back-testing, error analysis and technical parameters.
- Every method page explains what the method does, why the system needs it, where it is
  implemented and where it stops working.

### 🧪 Quality and provenance

- 82 strictly causal rolling-origin forecasts; leakage is checked by tests.
- Leave-one-season-out evaluation, ablations and two simple baselines.
- SHA-256 manifest for the raw downloads and a NOAA cross-check of the weather series
  (temperature r = 0.987).

---

## 📸 Screenshots

| Overview | Predictions |
| :---: | :---: |
| ![Overview page](docs/images/01_overview.png) | ![Predictions page](docs/images/04_forecast.png) |
| **Early Warnings** | **Golden Section method** |
| ![Early Warnings page](docs/images/18_warnings.png) | ![Golden Section page](docs/images/11_method_golden.png) |

---

## 🏗️ Architecture

```text
┌──────────────────────────────────────────────────────────────────────────┐
│                        React dashboard (Vercel)                          │
│ Overview · Dengue Trends · Predictions · Risk Map · Early Warnings       │
│ Data & Methodology workspace with 8 numerical method pages               │
└────────────────────────────────────┬─────────────────────────────────────┘
                                     │ HTTPS + JSON
                                     ▼
┌──────────────────────────────────────────────────────────────────────────┐
│                     FastAPI service /api/v1 (Render)                     │
│ 34 endpoints · RFC 7807 errors · request ids · rate limit · time limit   │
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
│ data pipeline: weekly alignment, gap flags, checksums                    │
│ OpenDengue V1.4 cases · NASA POWER weather · NOAA GHCN-Daily check       │
└──────────────────────────────────────────────────────────────────────────┘
```

Calibration, the back-test and the solver study run through the CLI and are stored in
PostgreSQL. The API serves those results and runs light computations on request. Details:
[system and data](docs/architecture/system-and-data.md),
[model and methods](docs/architecture/model-and-methods.md) and
[design decisions](docs/architecture/decisions.md).

### The model in brief

Humans move between susceptible, infectious and recovered (SIR); mosquitoes are susceptible or
infectious (SI). Karachi temperature sets the biting, transmission, incubation and mortality
rates (Mordecai et al., 2017). Rainfall and humidity terms exist but are switched off, because
turning them on made the back-test worse (MAE 574.86 → 589.09 with rainfall, 646.18 with
humidity).

---

## 🛠️ Technology stack

| Layer | Technology |
| --- | --- |
| Numerics and model | Python 3.12 / 3.13 · NumPy · pandas |
| Verification | SciPy, only as a reference in tests, audits and the method-page cross-checks |
| API | FastAPI 0.168 · Pydantic v2 · Uvicorn |
| Database | PostgreSQL 16 · SQLAlchemy 2.0 · Alembic · psycopg 3 |
| Dashboard | React 18 · TypeScript 5 · Vite 7 · Tailwind CSS 3 · Plotly.js · KaTeX |
| Testing | pytest · Vitest · Testing Library · Playwright |
| Quality | ruff · mypy (strict) · ESLint · static, math and authenticity audits |
| Delivery | GitHub Actions · Render Blueprint · Vercel |

---

## 📦 App versions

| Version | Name | Milestone | Highlights |
| --- | --- | --- | --- |
| [v3.0.0](docs/releases/v3.0.0.md) | **Antibiotic** | Product redesign | Generated situation summary, Predictions, Early Warnings track record, honest Risk Map, Data & Methodology workspace |
| [v2.0.0](docs/releases/v2.0.0.md) | **Tablet** | Live deployment | API and database on Render, dashboard on Vercel, deployment workflows, Docker setup removed |
| [v1.0.0](docs/releases/v1.0.0.md) | **Syrup** | Foundation | Host–vector model, from-scratch numerics, 82-origin back-test, 34-endpoint API, first dashboard |

Tags use the exact version (`v3.0.0`) and the tag message carries the name
(`v3.0.0 — Antibiotic`). Render and Vercel deploy `main`; the version that is live right now is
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
curl -X POST http://localhost:8000/api/v1/forecast \
  -H "Content-Type: application/json" \
  -d '{"origin": "2017-09-04", "horizon_weeks": 4}'
```

| Endpoint | Purpose |
| --- | --- |
| `GET /api/v1/health` | Service, database and version |
| `GET /api/v1/risk/current` | Latest warning level and the rule that set it |
| `GET /api/v1/forecast/latest` | Stored forecast shown on the Overview |
| `POST /api/v1/forecast` | 4–12 week forecast from any start week |
| `POST /api/v1/scenario` | Warmer or wetter what-if against the baseline |
| `POST /api/v1/thresholds` | Critical temperatures where R₀² = 1 |
| `GET /api/v1/backtest/summary` | Back-test metrics, verdict and warning skill |

All 34 endpoints: [API reference](docs/api/api.md) · [OpenAPI schema](docs/api/openapi.json).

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
│   ├── workflows/            # Lint, test, build, security, production and preview deploys
│   ├── CODEOWNERS
│   ├── PULL_REQUEST_TEMPLATE.md
│   └── dependabot.yml
├── data/
│   ├── raw/                  # Downloaded sources (not in git) and MANIFEST.json checksums
│   ├── interim/              # Extraction log for the NIH bulletins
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
│       ├── pages/            # Main pages, methodology/ and methods/
│       └── test/             # Vitest unit and component tests
├── notebooks/                # Exploratory notebook for the first methods
├── scripts/                  # Downloads, studies, report generators and audits
├── src/dengue_ews/
│   ├── numerics/             # Interpolation, integration, ODE, roots, optimisation, errors
│   ├── model/                # Host–vector equations, thermal traits, calibration, analysers
│   ├── forecast/             # Forecaster, baselines, back-test, error bands, warning rules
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

For v3.0.0, 77 backend tests pass and 3 are skipped (they need the raw NIH bulletins, which are
not in git), with 95% line coverage of `numerics/`. The dashboard has 12 unit and component tests
and 3 end-to-end tests that compare the pages with the live API. The
[verification matrix](docs/development/verification-matrix.md) links each requirement to its tests.

---

## 🛡️ Security

The API holds no user accounts or personal data. Inputs are validated, errors carry no stack
traces, requests are rate and time limited, and CORS allows only the configured origins. Report
vulnerabilities privately using [SECURITY.md](SECURITY.md).

This remains an academic demonstration, not a surveillance service. Operational use would need
current local case reports, validation on more seasons and review by public-health professionals.
[Results and limits](docs/guides/results-and-limits.md) says what the system cannot claim.

---

## 👥 Authors

<table>
  <tr>
    <td align="center">
      <a href="https://github.com/SufiyanAasim">
        <sub><b>M Sufiyan Aasim</b></sub>
      </a><br/>
      <sub>Main Author · MLOps Engineer</sub><br/>
      <sub><code>sufiyanaasim@outlook.com</code></sub>
    </td>
    <td align="center">
      <sub><b>Muhammad Umer Qureshi</b></sub><br/>
      <sub>Developer · Numerics, API &amp; DB</sub><br/>
      <sub><code>umerqureshi.dev@gmail.com</code></sub>
    </td>
    <td align="center">
      <sub><b>Muhammad Umer</b></sub><br/>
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
| **Numerical methods engine** | `src/dengue_ews/numerics/` | Muhammad Umer Qureshi (`umerqureshi.dev@gmail.com`) |
| **REST API & database layer** | `src/dengue_ews/api/` · `src/dengue_ews/db/` | Muhammad Umer Qureshi (`umerqureshi.dev@gmail.com`) |
| **React dashboard & documentation** | `frontend/` · `docs/` | Muhammad Umer (`muhammadumer99998@gmail.com`) |

See [CONTRIBUTING.md](CONTRIBUTING.md) and the [Code of Conduct](CODE_OF_CONDUCT.md) to get involved.

---

## ❓ FAQ

**Why national data with Karachi weather?** Public weekly data for Karachi or Sindh covers fewer than three outbreak seasons; national data covers three (decision D1).

**Why no SciPy?** The project demonstrates the course methods. SciPy is used only to check them: in tests, audits and the comparison shown on the method pages.

**Why does the Critical Temperature page sometimes say "no sustained transmission"?** The critical temperatures depend on the calibrated transmission scale, which is small late in a season.

**Can I trust the warning level?** Treat it as a prompt to look at local surveillance, not as a clinical decision. See [results and limits](docs/guides/results-and-limits.md).

---

## 📄 License

[MIT License](LICENSE) © 2026 M Sufiyan Aasim, Muhammad Umer Qureshi, Muhammad Umer.

Data keeps its own licence: OpenDengue (CC BY 4.0), NASA POWER (public domain), NOAA GHCN-Daily (public domain).

## 🙏 Acknowledgements

- **Cases**: OpenDengue V1.4, Clarke et al., global dengue surveillance database (CC BY 4.0).
- **Weather**: NASA Langley Research Center POWER Project, funded through the NASA Earth Science Applied Sciences Program (24.86 N, 67.01 E).
- **Cross-check**: NOAA GHCN-Daily station PKM00041780 (Jinnah International Airport, Karachi).
- **Thermal traits**: Mordecai et al. (2017), *PLOS Neglected Tropical Diseases*, doi:10.1371/journal.pntd.0005568.
- **Methods**: Bahria University Numerical Analysis Lab Manual (GSL-321).

---

<div align="center">

⭐ **Star this repo if you like seeing every numerical method run step by step on real data.**

[Report Bug](.github/ISSUE_TEMPLATE/bug_report.yml) · [Request Feature](.github/ISSUE_TEMPLATE/feature_request.yml) · [Changelog](CHANGELOG.md) · [Support](SUPPORT.md)

</div>
