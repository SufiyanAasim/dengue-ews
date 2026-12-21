# Technical Architecture & Implementation Plan

## 1. System Architecture

The system follows a strict separation between **from-scratch numerical kernels** (`numerics/`), **epidemic domain logic** (`model/`), **forecasting/evaluation** (`forecast/`), **provenance-tracked data pipelines** (`data/`), **persistence** (`db/`), **API serving** (`api/`), and **interactive visualization** (`frontend/`).

```mermaid
flowchart TB
    subgraph External["External Data Sources"]
        OD["OpenDengue / WHO<br/>(Weekly Cases)"]
        NP["NASA POWER API<br/>(Temp, Rain, Humidity)"]
    end

    subgraph Offline["Offline CLI & Pipelines"]
        DATA["data/<br/>Ingestion, Provenance & Causal Gap Fill"]
        CAL["model/ & numerics/<br/>Calibration (Golden Section) & ODE (Euler/RK4)"]
        BT["forecast/<br/>Back-testing, Metrics, Error Bands, Risk"]
    end

    subgraph Storage["Persistence"]
        RAW["data/raw/ + manifest.json"]
        PROC["data/processed/"]
        DB[("PostgreSQL 16<br/>(SQLAlchemy 2.0 + Alembic)")]
    end

    subgraph Online["Online Serving & UI"]
        API["api/<br/>FastAPI + Pydantic v2"]
        UI["frontend/<br/>React 18 + TS + Tailwind + Plotly.js"]
    end

    subgraph Verify["Verification (Dev/Test Only)"]
        TEST["tests/<br/>AST Guard, Unit Tests, SciPy Cross-Check"]
    end

    OD --> DATA
    NP --> DATA
    DATA --> RAW
    DATA --> PROC
    PROC --> DB
    PROC --> CAL
    CAL --> BT
    CAL --> DB
    BT --> DB
    DB --> API
    CAL -. "Light live scenario / threshold" .-> API
    API --> UI
    TEST -. "Validates" .-> CAL
    TEST -. "Validates" .-> BT
```

---

## 2. Data Flow

1. **Acquisition & Provenance (`M1`, `dengue_ews.data`):**
   - Raw epidemiological and meteorological files are stored in `data/raw/` with a committed `data/raw/manifest.json` recording URL, retrieval timestamp, licence, and SHA-256 hash.
   - Weekly alignment maps all observations to `week_start` (Monday ISO week start).
   - Short gaps (`<= 2` weeks) are filled via linear interpolation (default) or local Newton divided-difference (`degree <= 3`), setting `is_interpolated = True`. Gaps `> 2` weeks remain `NaN`/missing.
2. **Offline Calibration & Back-testing (`M2`–`M8`, CLI scripts):**
   - **Calibration:** Coarse scan followed by Golden Section Search on `log(beta0)` over the last 8 weeks before each origin, with a closed-form weighted least-squares `kappa` per step (`D3`, `D16`). Full interval-narrowing trace is saved to `calibration_trace`.
   - **Rolling-Origin Back-test:** At each origin `t`, only data `<= t` is visible (causal gap-fill, causal climatology, causal calibration). Forecasts are generated for `1..12` weeks ahead using RK4 (`h` in weeks, `D13`). Residuals from strictly earlier origins form empirical `back-test error range` quantiles (`D11`).
   - **Threshold & Peak:** Golden Section finds `T_opt` of `R0^2(T)`; Newton–Raphson (cross-checked by Bisection) solves `R0^2(T) - 1 = 0` (`D7`). Bisection locates `d(incidence)/dt = 0` and `dI/dt = 0` (`D2`).
   - **Burden:** Composite Simpson's 1/3 + 3/8 (compared with Trapezoidal and cumulative-incidence ODE state) computes total new cases and weeks above capacity (`D10`).
3. **API & Dashboard (`M9`–`M10`):**
   - FastAPI serves persisted runs, traces, forecasts, and error metrics from PostgreSQL, and runs lightweight live computations (scenario slider perturbations, threshold queries, burden integration) on demand (`D15`).
   - React + Plotly.js renders interactive forecast charts with `back-test error range` bands, peak markers, risk badges, and step-by-step animations of Golden Section, Bisection, and Newton–Raphson iterations.

---

## 3. Module Boundaries

| Package | Allowed Dependencies | Forbidden Dependencies | Responsibility |
| :--- | :--- | :--- | :--- |
| `dengue_ews.numerics` | Python stdlib, `numpy` (arrays & elementwise math only) | `scipy`, `sklearn`, `statsmodels`, `numpy.interp/polyfit/trapz/gradient/linalg.solve` | Pure numerical algorithms from scratch: `ode`, `roots`, `optimize`, `interpolation`, `integrate`, `errors`. |
| `dengue_ews.model` | `dengue_ews.numerics`, `numpy` (elementwise/arrays), stdlib | Same as `numerics` | Thermal traits, unit conversion (`per_day -> per_week`), `SIR`/`SI` RHS, `R0^2(T)`, calibration objective, threshold & sensitivity. |
| `dengue_ews.forecast` | `dengue_ews.numerics`, `dengue_ews.model`, `numpy`, `pandas`, stdlib | Same as `numerics` | Peak detection, burden integration, rolling-origin back-testing, metrics, baselines, empirical error bands, risk rules, solver convergence study. |
| `dengue_ews.data` | `dengue_ews.numerics` (interpolation), `pandas`, `numpy`, `httpx`/`requests`, stdlib | `scipy`, `sklearn`, `statsmodels` | Data fetching, SHA-256 manifest management, weekly alignment, causal gap handling, climatology builder. |
| `dengue_ews.db` | `sqlalchemy`, `alembic`, `psycopg`, `pydantic` | Numerical solver libraries | ORM models, database session management, Alembic migrations, repository CRUD. |
| `dengue_ews.api` | `fastapi`, `pydantic`, `uvicorn`, `dengue_ews.db`, `dengue_ews.model`, `dengue_ews.forecast` | `scipy`, `sklearn`, `statsmodels` | REST endpoints, request/response schemas, OpenAPI documentation. |
| `tests` & `dengue_ews.verification` | All packages + `pytest`, `scipy` | N/A | Unit tests, AST import guard, synthetic recovery tests, SciPy reference cross-checks. |

---

## 4. Stack Confirmation

The proposed stack (Python 3.12, FastAPI, Pydantic v2, Uvicorn, NumPy, Pandas, PostgreSQL 16, SQLAlchemy 2.0, Alembic, React 18 + TypeScript + Vite + Tailwind + Plotly.js, Docker Compose, GitHub Actions) is **retained without changes**. Any future deviation will be logged in [DECISIONS.md](decisions.md).
