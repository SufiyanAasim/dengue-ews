# Development guide

## Prerequisites

| Tool | Version |
| :--- | :--- |
| Python | 3.12 or 3.13 |
| Node.js | 22 or newer (CI uses 22) |
| PostgreSQL | 16 (local install or Docker) |
| Git | any recent version |

## Setup

```bash
git clone <repository-url> dengue-ews
cd dengue-ews

python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -e ".[dev,data]"

cp .env.example .env          # then edit DATABASE_URL if needed
docker compose up -d db       # or use your own PostgreSQL 16

python -m dengue_ews.cli bootstrap
uvicorn dengue_ews.api.app:app --reload --port 8000
```

In a second terminal:

```bash
cd frontend
npm ci
npm run dev                   # http://localhost:5173, proxies /api to port 8000
```

The `.[data]` extra installs PyMuPDF, needed only to re-extract the NIH PDF reports.

## Repository layout

```text
.github/            CI workflows, issue and PR templates, Dependabot
data/raw/           Downloaded sources (not in git) + MANIFEST.json with SHA-256 checksums
data/interim/       Intermediate extraction outputs
data/processed/     Canonical weekly CSVs, study outputs, default back-test cache
data/reference/     Published totals used only for sanity checks
docs/               Architecture, API, deployment, guides, images, releases
frontend/           React + TypeScript + Vite dashboard
notebooks/          Exploratory notebook for the first numerical methods
scripts/            Data download, study and report generators, audits
src/dengue_ews/     Python package
  numerics/         From-scratch numerical methods (no SciPy)
  model/            Host–vector ODE model, thermal traits, calibration, analysers
  forecast/         Forecaster, baselines, back-test, error bands, risk rules
  data/             Data build pipeline and source parsers
  db/               SQLAlchemy models, Alembic migrations, loaders
  api/              FastAPI app, routes and schemas
tests/              pytest suite
```

## CLI

| Command | What it does |
| :--- | :--- |
| `python -m dengue_ews.cli migrate` | Alembic upgrade to head |
| `python -m dengue_ews.cli load-data` | Upsert processed CSVs into PostgreSQL |
| `python -m dengue_ews.cli run-calibration [--train-end YYYY-MM-DD]` | Window calibration, stored as `cal_<date>` |
| `python -m dengue_ews.cli run-backtest` | Back-test (cached) and store the summary |
| `python -m dengue_ews.cli run-forecast [--origin ...] [--horizon N]` | Forecast and risk, stored |
| `python -m dengue_ews.cli bootstrap` | All of the above in order; safe to repeat |

## Rebuilding data and results

Raw files are not in git. To rebuild everything from the original sources:

```bash
python scripts/download_opendengue.py
python scripts/download_nasa_power.py
python scripts/download_noaa_ghcnd.py
python -m dengue_ews.data.build        # writes data/processed/*.csv and the quality report
```

`tests/test_manifest.py` checks every present raw file against `data/raw/MANIFEST.json`.

Study outputs and report numbers:

| Script | Output |
| :--- | :--- |
| `scripts/run_solver_study.py` | `data/processed/solver_study.json`, convergence figures in `docs/images/` |
| `scripts/run_calibration.py` | `data/processed/calibration_summary.json`, `docs/images/calibration_diagnostics.png` |
| `scripts/run_analysis.py` | `data/processed/analysis_traces.json` |
| `scripts/run_backtest.py` | Back-test caches, ablation summary, `docs/guides/backtest-report.md` |
| `scripts/run_season_holdout.py` | `data/processed/backtests/season_holdout.json` (about 15 min) |
| `scripts/export_numbers.py` | `docs/results.json` |

After `export_numbers.py`, update the numbers in the final report docs;
`tests/test_docs_consistency.py` fails until they match `docs/results.json`.

If `run_backtest.py` writes a new default cache file name, update the exception for it in
`.gitignore` so deployments keep a warm cache.

## Quality checks

```bash
ruff check src tests scripts
mypy src                                   # strict
pytest                                     # set TEST_DATABASE_URL for the DB tests
python scripts/audit_math.py               # compares each method with SciPy
python scripts/audit_static.py             # forbids SciPy/NumPy shortcuts in core modules
python scripts/audit_authenticity.py       # checks data provenance and no placeholders

cd frontend
npm run lint && npm run typecheck && npm test && npm run build
npx playwright test                        # needs API on :8000 and Vite on :5173
```

`TEST_DATABASE_URL` must point to a separate database: the tests drop and recreate its tables.
Tests that need the raw NIH PDFs are skipped when those files are absent.

## Rules for core modules

- `numerics/`, `model/` and `forecast/` may not import SciPy, scikit-learn or statsmodels, and
  may not call NumPy shortcuts such as `np.interp`, `np.polyfit`, `np.trapz` or `np.gradient`.
  The static audit and a test enforce this. SciPy is allowed in tests and audits only.
- A forecast at origin `t` may only use data up to `t` (see
  [project rules](project-rules.md)). Leakage tests in `tests/test_forecast.py` check this.
- Results shown to users must come from real computations on real data.

## Git workflow

- Branches: `main` (stable), `develop`, `feature/<name>`, `bugfix/<name>`, `docs/<name>`,
  `release/vX.Y.Z`, `hotfix/<name>`.
- Commits follow Conventional Commits: `feat(forecast): ...`, `fix(api): ...`, `docs: ...`.
- Versions follow Semantic Versioning; tags are `vX.Y.Z`. Update `CHANGELOG.md`,
  `pyproject.toml`, `src/dengue_ews/__init__.py` and `frontend/package.json` together.
