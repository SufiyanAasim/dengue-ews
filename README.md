<div align="center">

# 🦟 Dengue Outbreak Prediction and Early Warning System

### A from-scratch numerical forecasting, calibration, and early-warning dashboard for Pakistan

[![Version](https://img.shields.io/badge/version-3.0.0-0f766e?style=flat)](docs/releases/v3.0.0.md)
[![Release](https://img.shields.io/badge/release-Antibiotic%20%E2%80%94%20Product%20Redesign-8A2BE2?style=flat)](docs/releases/v3.0.0.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-22c55e?style=flat)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.12%20%7C%203.13-3776ab?style=flat&logo=python&logoColor=white)](docs/development/development.md)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.168-009688?style=flat&logo=fastapi&logoColor=white)](docs/api/api.md)
[![React](https://img.shields.io/badge/React-18-61dafb?style=flat&logo=react&logoColor=black)](frontend/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-336791?style=flat&logo=postgresql&logoColor=white)](render.yaml)
[![Tests](https://img.shields.io/badge/tests-76%20passing%20%7C%2095%25%20cov-16a34a?style=flat)](tests/)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-0ea5e9?style=flat)](CONTRIBUTING.md)

Model Pakistan's weekly dengue dynamics using Karachi temperature and humidity,
forecast 4–12 weeks ahead with measured back-test error, and inspect every
numerical method (Euler, RK4, Bisection, Newton–Raphson, Golden Section,
Trapezoid, Simpson, Newton interpolation) step by step.

[**Release Notes (Antibiotic)**](docs/releases/v3.0.0.md) · [**Changelog**](CHANGELOG.md) · [**Roadmap**](ROADMAP.md) · [**Report a Bug**](.github/ISSUE_TEMPLATE/bug_report.yml)

</div>

---

**Authors:** [M Sufiyan Aasim](https://github.com/SufiyanAasim) (`sufiyanaasim@outlook.com`) · Muhammad Umer Qureshi (`umerqureshi.dev@gmail.com`) · Muhammad Umer (`muhammadumer99998@gmail.com`)<br>
**Latest release:** v3.0.0 — **Antibiotic** _(Product Redesign)_

**Docs:** [Architecture](docs/architecture/system-and-data.md) · [Model & Methods](docs/architecture/model-and-methods.md) · [API](docs/api/api.md) · [Development](docs/development/development.md) · [User Guide](docs/guides/user-guide.md) · [Deployment](docs/deployment/deployment.md) · [Troubleshooting](docs/troubleshooting/troubleshooting.md) · [Release Notes](docs/releases/)<br>
**Community:** [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Support](SUPPORT.md) · [Roadmap](ROADMAP.md) · [Release Process](RELEASE.md) · [Code of Conduct](CODE_OF_CONDUCT.md)

Dengue Outbreak Prediction and Early Warning System (Dengue EWS) couples a
host–vector SIR/SI ODE model with Mordecai et al. (2017) thermal traits and
real weekly surveillance data — built for the Numerical Analysis course
(GSC 321 / GSL-321) at Bahria University, Karachi Campus. Every core numerical
routine is written from scratch with **no SciPy** in production modules.

> [!IMPORTANT]
> **Honest summary.** Pakistan's weekly confirmed cases for 2013, 2014 and 2017
> (106 observed weeks, OpenDengue) are modelled with Karachi weather as a stated
> proxy. Across 82 rolling-origin back-test forecasts the model beats persistence
> (mean MAE skill **+0.116**) and seasonal naive (**+0.400**): *moderate skill,
> not yet accurate*. When calibration settings are chosen without the evaluated
> season, skill against persistence drops to **−0.064**. Risk levels are
> heuristic rules. **Not for clinical use.**

## ✨ Features

### 📈 Forecasts with Measured Error
- Re-calibrated at every forecast origin on the trailing 8-week window using the growth eigenvector
- Empirical back-test error ranges alongside 4–12 week projections
- Three weather modes: **10-year climatology**, **persistence**, and **observed hindcast** (labelled)
- `peak_status` explicitly flags rising curves at the horizon edge rather than reporting a false peak

### 🔍 Honest Back-Test & Evaluation
- 82 strictly causal rolling-origin back-test forecasts (zero look-ahead leakage, verified by tests)
- Persistence and seasonal-naive baselines, ablations, and leave-one-season-out evaluation
- Verified provenance: download scripts, SHA-256 manifest, gap flags, and NOAA cross-check

### 🚨 Early Warning & Risk Levels
- **Low / Moderate / High / Critical** levels from documented rules in `src/dengue_ews/forecast/risk_rules.yaml`
- 82% of High/Critical warnings were followed by a week above hospital capacity within 4 weeks
- Unverifiable false alarms (no verification-window data) tracked separately

### 🧮 From-Scratch Numerical Engine
- **Critical temperatures**: Newton–Raphson vs Bisection on $R_0^2(T) - 1 = 0$
- **Peak & burden**: Bisection for exact peak week; trapezoid and composite Simpson 1/3 + 3/8 cross-checked against ODE cumulative incidence
- **ODE solvers**: Euler and RK4 with observed convergence-order verification
- **Interpolation & optimisation**: linear, Newton divided-difference, and Golden Section Search
- Zero SciPy/scikit-learn/statsmodels imports in `numerics/`, `model/`, or `forecast/` (enforced by static audit and pytest)

### 🖥️ Dashboard
- **Six sections**: Overview, Dengue Trends, Predictions, Risk Map, Early Warnings, and Data & Methodology
- **Overview** opens with a generated summary of the latest week, the warning level and what it means, reported and predicted cases on one chart, and preparedness considerations
- **Historical demonstration mode** is shown on every page, because the latest data is from November 2017
- **Risk Map** lists which areas have a forecast; provinces and cities are marked "Not available" instead of being given an invented level
- **Data & Methodology** holds the data sources, models, back-testing, technical parameters and the **8 interactive method pages** (what, why, formula, implementation, iterations, SciPy cross-check, limitations)
- Light and dark themes, collapsible sidebar, keyboard shortcuts; old v2 addresses redirect to the new pages

### 🔌 REST API Surface

| Endpoint | Purpose |
| :--- | :--- |
| `GET /api/v1/health` | Service, database, and `3.0.0` version health check |
| `POST /api/v1/forecast` | 4–12 week forecast with `peak_status` and empirical bands |
| `POST /api/v1/scenario` | Warmer/wetter what-if projection against baseline |
| `POST /api/v1/thresholds` | Critical temperatures ($T_{\text{low}}, T_{\text{high}}$) using calibrated $\beta_0$ |
| `GET /api/v1/backtest/summary` | Rolling back-test metrics and `warning_skill` |
| `GET /api/v1/risk/current` | Latest early-warning level and evidence |

Full reference: [docs/api/api.md](docs/api/api.md) · OpenAPI schema: [docs/api/openapi.json](docs/api/openapi.json) · Interactive: `/docs` and `/redoc`.

---

## 📸 Screenshots

| Overview | Predictions |
| :---: | :---: |
| ![Overview page](docs/images/01_overview.png) | ![Predictions page](docs/images/04_forecast.png) |
| **Early Warnings** | **Golden Section method** |
| ![Early Warnings page](docs/images/18_warnings.png) | ![Golden Section page](docs/images/11_method_golden.png) |

---

## 🏗️ Architecture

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

Heavy jobs (calibration, back-test, solver study) run offline via the CLI and are stored in PostgreSQL; the API serves stored results plus light live computations. See [system and data](docs/architecture/system-and-data.md), [model and methods](docs/architecture/model-and-methods.md), and [design decisions](docs/architecture/decisions.md).

---

## 🛠️ Technology Stack

| Layer | Technology |
| :--- | :--- |
| Numerics & model | Python 3.12 / 3.13, NumPy, pandas (no SciPy in core modules) |
| API | FastAPI, Pydantic v2, Uvicorn |
| Database | PostgreSQL 16, SQLAlchemy 2.0, Alembic, psycopg 3 |
| Frontend | React 18, TypeScript, Vite, Tailwind CSS, Plotly.js, KaTeX |
| Testing | pytest (76 passing, 95.4% numerics cov), SciPy (reference only), Vitest, Playwright |
| Quality | ruff, mypy (strict), ESLint, custom static, math, and authenticity audits |
| Deployment | Render (API + PostgreSQL), Vercel (frontend) |

---

## 🚀 Getting Started

### Requirements
- Python 3.12 or 3.13
- Node.js 22 or newer
- PostgreSQL 16 (local install)

### Clone and install

```bash
git clone https://github.com/SufiyanAasim/dengue-ews.git
cd dengue-ews

python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -e ".[dev]"

cd frontend && npm ci && cd ..
```

### Quick start

```bash
cp .env.example .env
# ensure PostgreSQL 16 is running and DATABASE_URL matches
python -m dengue_ews.cli bootstrap            # migrate, load, calibrate, back-test, forecast
uvicorn dengue_ews.api.app:app --reload       # http://localhost:8000/docs
cd frontend && npm run dev                    # http://localhost:5173
```

The Vite dev server proxies `/api` to port 8000. The [Makefile](Makefile) wraps common commands (`make bootstrap`, `make run-api`, `make run-frontend`, `make test`, `make lint`, `make audit`).

---

## ⚙️ Configuration

Settings come from environment variables or `.env` (see [.env.example](.env.example)).

| Variable | Required | Default | Description |
| :--- | :---: | :--- | :--- |
| `DATABASE_URL` | Yes | `postgresql+psycopg://postgres:postgres@localhost:5432/dengue_ews` | PostgreSQL connection (`postgres://` URLs also work) |
| `FRONTEND_ORIGIN` | Production | `http://localhost:5173` | Comma-separated origins allowed by CORS |
| `FRONTEND_ORIGIN_REGEX` | No | – | Extra allowed origins as a regex (e.g. Vercel previews) |
| `LOG_LEVEL` | No | `INFO` | Log level |
| `REQUEST_TIMEOUT_SECONDS` | No | `30` | Time limit per request |
| `RATE_LIMIT_PER_MINUTE` | No | `600` | Requests per minute per client IP |
| `BACKTEST_WORKERS` | No | CPU count − 1 | Processes for a back-test recomputation |
| `TEST_DATABASE_URL` | Tests | – | Separate database for `pytest` |
| `VITE_API_BASE_URL` | Production | – | API base URL used by the frontend build |

Model parameters live in `src/dengue_ews/model/params.yaml`; risk rules in `src/dengue_ews/forecast/risk_rules.yaml`.

---

## ☁️ Cloud Deployment

| Part | Host | Configuration |
| :--- | :--- | :--- |
| **Backend + DB** | Render (native Python runtime + PostgreSQL) | [render.yaml](render.yaml) |
| **Frontend** | Vercel (root directory `frontend`) | [frontend/vercel.json](frontend/vercel.json) |

Step-by-step instructions: [docs/deployment/deployment.md](docs/deployment/deployment.md).

---

## 🗂️ Project Structure

```text
dengue-ews/
├── .github/             # Workflows (lint, test, build, security), templates, Dependabot
├── data/
│   ├── raw/             # Downloaded sources (gitignored) + MANIFEST.json
│   ├── interim/         # Extraction logs
│   ├── processed/       # Weekly CSVs, study outputs, default back-test cache
│   └── reference/       # Published totals for sanity checks
├── docs/
│   ├── api/             # API reference and OpenAPI schema
│   ├── architecture/    # Requirements, data, model, decisions
│   ├── deployment/      # Render and Vercel deployment guide
│   ├── development/     # Development guide, rules, verification, performance
│   ├── guides/          # User guide, methods, calibration, results
│   ├── images/          # Screenshots and figures
│   ├── releases/        # Per-version release notes (v1.0.0 Syrup, v2.0.0 Tablet, v3.0.0 Antibiotic)
│   └── troubleshooting/
├── frontend/            # React + TypeScript + Vite dashboard
├── notebooks/           # Exploratory notebook
├── scripts/             # Downloads, studies, report generators, audits
├── src/dengue_ews/      # Python package (numerics, model, forecast, data, db, api)
├── tests/               # pytest suite (76 passing, 3 skipped)
├── render.yaml          # Render Blueprint
└── pyproject.toml, alembic.ini, Makefile
```

---

## 🧠 Numerical & Modelling Concepts Applied

| Concept | Implementation |
| :--- | :--- |
| Interpolation | Linear weather forcing & Newton divided-difference interpolation (`numerics/interpolation.py`) |
| ODE integration | From-scratch Euler & RK4 solvers for host–vector SIR/SI dynamics (`numerics/ode.py`) |
| Root finding | Bisection & Newton–Raphson for critical temperatures $R_0^2(T) - 1 = 0$ (`numerics/roots.py`) |
| Optimisation | Golden Section Search for window calibration & optimal temperature (`numerics/optimize.py`) |
| Numerical quadrature | Composite trapezoid & Simpson 1/3 + 3/8 for cumulative burden (`numerics/integration.py`) |
| Error & convergence | MAE, RMSE, relative error, and observed convergence order (`numerics/errors.py`) |
| Causal validation | Rolling-origin back-test with strict leakage tests and leave-one-season-out check |

---

## 📦 Releases

Each release has a one-word codename. Full notes live in [docs/releases](docs/releases/) and the chronological record is in [CHANGELOG.md](CHANGELOG.md).

| Version | Codename | Milestone | Highlights |
| :--- | :--- | :--- | :--- |
| [v3.0.0](docs/releases/v3.0.0.md) | **Antibiotic** | Product Redesign | Six-section navigation, generated situation summary, Trends, Predictions, honest Risk Map, Early Warnings track record, Data & Methodology workspace, historical demonstration mode |
| [v2.0.0](docs/releases/v2.0.0.md) | **Tablet** | Live Deployment | Live on Render and Vercel, Docker setup removed, `/` redirects to API docs, GitHub `production`/`preview` deployments, FastAPI 0.168.4 |
| [v1.0.0](docs/releases/v1.0.0.md) | **Syrup** | Foundation | Host–vector model, from-scratch numerics, 82-origin back-test, FastAPI (34 endpoints), React dashboard (16 pages), Render & Vercel deploy |

---

## 🧪 Testing

```bash
ruff check src tests scripts && mypy src
TEST_DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/dengue_ews_test pytest --cov=dengue_ews.numerics --cov-fail-under=90
python scripts/audit_authenticity.py
python scripts/audit_math.py
python scripts/audit_static.py
cd frontend && npm run lint && npm run typecheck && npm test && npm run build
```

The suite covers the numerical methods (95.4% coverage of `numerics/`, requirement ≥ 90%), look-ahead leakage, API validation & error handling, migrations, and documented numbers. See the [verification matrix](docs/development/verification-matrix.md).

---

## 🛡️ Security

No user accounts or personal data; inputs validated with Pydantic; RFC 7807 errors without stack traces; per-IP rate limits and request timeouts; CORS restricted to configured origins. Report vulnerabilities privately as described in [SECURITY.md](SECURITY.md).

---

## 🤝 Contributors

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

**Why no SciPy?** The project demonstrates the course methods; SciPy is used only in tests and audits to verify them.

**Why does the threshold page sometimes say "no sustained transmission"?** The critical temperatures depend on the calibrated transmission scale, which is small late in a season.

**Can I trust the risk level?** Treat it as a prompt to inspect local surveillance, not as a clinical decision. See [results and limits](docs/guides/results-and-limits.md).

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
