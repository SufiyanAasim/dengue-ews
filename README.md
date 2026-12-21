# Dengue Outbreak Prediction and Early Warning System

![Version](https://img.shields.io/badge/version-1.0.0-0f766e)
![License](https://img.shields.io/badge/license-MIT-blue)
![Python](https://img.shields.io/badge/python-3.12%20%7C%203.13-3776ab)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688)
![React](https://img.shields.io/badge/React-18-61dafb)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-336791)

A dengue forecasting and early-warning system for Pakistan in which every numerical method
(interpolation, ODE solvers, root finding, optimisation, integration, error analysis) is
written from scratch and shown step by step in an interactive dashboard. Built for the
Numerical Analysis course (GSC 321 / GSL-321) at Bahria University, Karachi Campus.

> **Honest summary.** Pakistan's weekly confirmed cases for 2013, 2014 and 2017 (106 observed
> weeks, OpenDengue) are modelled with Karachi weather as a stated proxy. Across 82
> rolling-origin back-test forecasts the model beats persistence (mean MAE skill **+0.116**)
> and seasonal naive (**+0.400**): *moderate skill, not yet accurate*. When the calibration
> settings are chosen without the evaluated season, the skill against persistence drops to
> **−0.064**. Risk levels are heuristic rules. Not for clinical use.

## Contents

- [Overview](#overview)
- [Features](#features)
- [Screenshots](#screenshots)
- [Architecture](#architecture)
- [Technology stack](#technology-stack)
- [Requirements](#requirements)
- [Installation](#installation)
- [Quick start](#quick-start)
- [Configuration](#configuration)
- [Running locally](#running-locally)
- [Docker](#docker)
- [Cloud deployment](#cloud-deployment)
- [API documentation](#api-documentation)
- [Project structure](#project-structure)
- [Testing](#testing)
- [Performance](#performance)
- [Security](#security)
- [Team](#team)
- [Contributing](#contributing)
- [Roadmap](#roadmap)
- [FAQ](#faq)
- [Troubleshooting](#troubleshooting)
- [License](#license)
- [Acknowledgements](#acknowledgements)
- [Support](#support)

## Overview

Dengue transmission depends on temperature through the mosquito's biting rate, survival and
incubation. The system couples a host–vector SIR/SI model with temperature-dependent traits
(Mordecai et al., 2017) and real weekly data, then answers four planning questions:

1. How many cases are expected over the next 4–12 weeks, and how wrong were similar forecasts?
2. Between which temperatures can an outbreak grow ($R_0 > 1$)?
3. When will cases peak?
4. How many cases in total, and for how long above hospital capacity?

Every answer is computed with a method from the course and can be inspected on its own page.

## Features

- **Forecasts with measured error**: re-calibrated at each week on the last 8 weeks, with
  back-test error ranges and three weather assumptions (10-year climatology, persistence, or
  observed weather as a labelled hindcast).
- **Honest evaluation**: 82 strictly causal back-test origins, persistence and seasonal-naive
  baselines, ablations and a leave-one-season-out check.
- **Early warning**: Low / Moderate / High / Critical levels from documented rules; 82% of
  High/Critical warnings were followed by a week above capacity within 4 weeks.
- **Critical temperatures**: Newton–Raphson vs Bisection on $R_0^2(T) - 1 = 0$.
- **Peak and burden**: Bisection for the exact peak week; trapezoid and Simpson integration
  cross-checked against the ODE's cumulative incidence.
- **What-if scenarios**: warmer or wetter weather against the baseline.
- **8 interactive method pages** with animated iterations and errors.
- **Reproducible data**: download scripts, SHA-256 manifest, gap flags, NOAA cross-check.

## Screenshots

| Overview | Forecast |
| :---: | :---: |
| ![Overview page](docs/images/01_overview.png) | ![Forecast page](docs/images/04_forecast.png) |
| **Back-test** | **Golden Section method** |
| ![Back-test page](docs/images/08_backtest.png) | ![Golden Section page](docs/images/11_method_golden.png) |

## Architecture

```mermaid
flowchart LR
    subgraph Sources
        OD[OpenDengue V1.4<br/>weekly cases]
        NP[NASA POWER<br/>Karachi daily weather]
        NO[NOAA GHCN-Daily<br/>cross-check]
    end
    subgraph Backend [Render]
        B[data.build<br/>weekly table + gap fill]
        DB[(PostgreSQL 16)]
        M[model + numerics<br/>ODE, calibration, analysers]
        F[forecast<br/>forecaster, back-test, risk]
        API[FastAPI /api/v1]
    end
    UI[React dashboard<br/>Vercel]
    OD --> B
    NP --> B
    NO --> B
    B --> DB
    DB --> F
    M --> F
    F --> DB
    DB --> API
    M --> API
    API --> UI
```

Heavy jobs (calibration, back-test, solver study) run offline through the CLI and are stored;
the API serves stored results plus light live computations. Details:
[system and data](docs/architecture/system-and-data.md),
[model and methods](docs/architecture/model-and-methods.md),
[design decisions](docs/architecture/decisions.md).

## Technology stack

| Layer | Technology |
| :--- | :--- |
| Numerics and model | Python 3.12, NumPy, pandas (no SciPy in core modules) |
| API | FastAPI, Pydantic v2, Uvicorn |
| Database | PostgreSQL 16, SQLAlchemy 2.0, Alembic, psycopg 3 |
| Frontend | React 18, TypeScript, Vite, Tailwind CSS, Plotly.js, KaTeX |
| Testing | pytest, SciPy (reference only), Vitest, Playwright |
| Quality | ruff, mypy (strict), ESLint, custom static and math audits |
| Deployment | Render (API + PostgreSQL), Vercel (frontend), Docker |

## Requirements

- Python 3.12 or 3.13
- Node.js 22 or newer
- PostgreSQL 16 (local or Docker)

## Installation

```bash
git clone <repository-url> dengue-ews
cd dengue-ews

python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -e ".[dev]"

cd frontend && npm ci && cd ..
```

## Quick start

```bash
cp .env.example .env
docker compose up -d db                       # PostgreSQL on localhost:5432
python -m dengue_ews.cli bootstrap            # migrate, load, calibrate, back-test, forecast
uvicorn dengue_ews.api.app:app --reload       # http://localhost:8000/docs
cd frontend && npm run dev                    # http://localhost:5173
```

## Configuration

Settings come from environment variables or a `.env` file (see [.env.example](.env.example)).

| Variable | Required | Default | Description |
| :--- | :---: | :--- | :--- |
| `DATABASE_URL` | Yes | `postgresql+psycopg://postgres:postgres@localhost:5432/dengue_ews` | PostgreSQL connection; `postgres://` URLs also work |
| `FRONTEND_ORIGIN` | Production | `http://localhost:5173` | Comma-separated origins allowed by CORS |
| `FRONTEND_ORIGIN_REGEX` | No | – | Extra allowed origins as a regex (e.g. Vercel previews) |
| `LOG_LEVEL` | No | `INFO` | Log level |
| `REQUEST_TIMEOUT_SECONDS` | No | `30` | Time limit per request |
| `RATE_LIMIT_PER_MINUTE` | No | `600` | Requests per minute per client IP |
| `BACKTEST_WORKERS` | No | CPU count − 1 | Processes for a back-test recomputation |
| `TEST_DATABASE_URL` | Tests | – | Separate database for `pytest` |
| `VITE_API_BASE_URL` | Production | – | API base URL used by the frontend build |

Model parameters are in `src/dengue_ews/model/params.yaml`; risk rules in
`src/dengue_ews/forecast/risk_rules.yaml`.

## Running locally

```bash
python -m dengue_ews.cli bootstrap                                   # once, or after data changes
uvicorn dengue_ews.api.app:app --host 127.0.0.1 --port 8000 --reload
cd frontend && npm run dev -- --host 127.0.0.1 --port 5173
```

The Vite dev server proxies `/api` to port 8000. The [Makefile](Makefile) wraps these
commands (`make bootstrap`, `make run-api`, `make run-frontend`, `make test`, `make lint`).

## Docker

```bash
docker compose up --build        # PostgreSQL + API on http://localhost:8000
```

The API container runs `bootstrap` before starting, so the database is ready on first start.

## Cloud deployment

- **Backend**: Render Blueprint from [render.yaml](render.yaml) (web service + PostgreSQL).
- **Frontend**: Vercel project with root directory `frontend` and `VITE_API_BASE_URL` set to
  the Render URL.

Step-by-step instructions: [docs/deployment/deployment.md](docs/deployment/deployment.md).

## API documentation

- Reference: [docs/api/api.md](docs/api/api.md)
- OpenAPI schema: [docs/api/openapi.json](docs/api/openapi.json)
- Interactive: `/docs` and `/redoc` on a running server

```bash
curl -X POST http://localhost:8000/api/v1/forecast \
  -H "Content-Type: application/json" \
  -d '{"origin": "2017-09-04", "horizon_weeks": 4}'
```

## Project structure

```text
.
├── .github/             Workflows, issue and PR templates, Dependabot
├── data/
│   ├── raw/             Downloaded sources (not in git) + MANIFEST.json
│   ├── interim/         Extraction logs
│   ├── processed/       Weekly CSVs, study outputs, default back-test cache
│   └── reference/       Published totals for sanity checks
├── docs/
│   ├── api/             API reference and OpenAPI schema
│   ├── architecture/    Requirements, data, model, decisions
│   ├── deployment/      Render, Vercel and Docker
│   ├── development/     Development guide, rules, verification, performance
│   ├── guides/          User guide, methods, calibration, results
│   ├── images/          Screenshots and figures
│   ├── releases/        Release notes
│   └── troubleshooting/
├── frontend/            React dashboard
├── notebooks/           Exploratory notebook
├── scripts/             Downloads, studies, report generators, audits
├── src/dengue_ews/      Python package (numerics, model, forecast, data, db, api)
├── tests/               pytest suite
├── Dockerfile, docker-compose.yml, render.yaml
└── pyproject.toml, alembic.ini, Makefile
```

## Testing

```bash
ruff check src tests scripts && mypy src
TEST_DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/dengue_ews_test pytest
python scripts/audit_math.py      # every method checked against SciPy
cd frontend && npm run lint && npm run typecheck && npm test && npx playwright test
```

The suite covers the numerical methods (with at least 90% coverage of `numerics/`),
look-ahead leakage, the API's validation and error handling, migrations and the documented
numbers. See the [verification matrix](docs/development/verification-matrix.md).

## Performance

Typical single-request times on a desktop CPU are under one second for simulation, peak and
burden endpoints; the full back-test (82 origins × 3 weather modes) takes a few seconds with
multiprocessing and is cached. Measurements: [docs/development/performance.md](docs/development/performance.md).

## Security

No accounts or personal data; inputs validated with Pydantic; RFC 7807 errors without stack
traces; per-IP rate limits and request time limits; CORS limited to configured origins.
Report vulnerabilities privately as described in [SECURITY.md](SECURITY.md).

## Team

| Member | Role | Areas |
|---|---|---|
| M Sufiyan Aasim (main author) | MLOps Engineer | Host–vector model, calibration, forecast and back-test (`model`, `forecast`), data pipeline, audits, CI, Docker, Render and Vercel deployment |
| Muhammad Umer Qureshi | Developer | Numerical methods (`src/dengue_ews/numerics`), REST API and database layer (`api`, `db`) |
| Muhammad Umer | Developer | React dashboard (`frontend/`) and user-facing documentation |

## Contributing

Read [CONTRIBUTING.md](CONTRIBUTING.md) and the [Code of Conduct](CODE_OF_CONDUCT.md). Commits
follow Conventional Commits; changes are recorded in [CHANGELOG.md](CHANGELOG.md).

## Roadmap

See [ROADMAP.md](ROADMAP.md): district-level data, better out-of-sample calibration,
probabilistic forecasts and an Urdu interface.

## FAQ

**Why national data with Karachi weather?** Public weekly data for Karachi or Sindh covers
fewer than three outbreak seasons; national data covers three (decision D1).

**Why no SciPy?** The project demonstrates the course methods; SciPy is used only in tests to
check them.

**Why does the threshold page sometimes say "no sustained transmission"?** The critical
temperatures depend on the calibrated transmission scale, which is small late in a season.

**Can I trust the risk level?** Treat it as a prompt to look at local surveillance, not as a
decision. See [results and limits](docs/guides/results-and-limits.md).

## Troubleshooting

Common problems with CORS, cold starts, environment variables and tests are covered in
[docs/troubleshooting/troubleshooting.md](docs/troubleshooting/troubleshooting.md).

## License

[MIT](LICENSE) © 2026 M Sufiyan Aasim, Muhammad Umer Qureshi, Muhammad Umer.

Data keeps its own licence: OpenDengue (CC BY 4.0), NASA POWER (public domain), NOAA GHCN-Daily
(public domain).

## Acknowledgements

- **Cases**: OpenDengue V1.4, Clarke et al., global dengue surveillance database (CC BY 4.0).
- **Weather**: NASA Langley Research Center POWER Project, funded through the NASA Earth
  Science Applied Sciences Program (24.86 N, 67.01 E).
- **Cross-check**: NOAA GHCN-Daily station PKM00041780 (Jinnah International Airport, Karachi).
- **Thermal traits**: Mordecai et al. (2017), *PLOS Neglected Tropical Diseases*,
  doi:10.1371/journal.pntd.0005568.
- **Methods**: Bahria University Numerical Analysis Lab Manual (GSL-321).

## Support

See [SUPPORT.md](SUPPORT.md). Authors: M Sufiyan Aasim (main author, MLOps Engineer), Muhammad
Umer Qureshi (Developer) and Muhammad Umer (Developer); see [Team](#team).
