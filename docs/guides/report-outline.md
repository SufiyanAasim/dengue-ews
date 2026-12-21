# Written Academic Report Outline

1. **Introduction & Problem Statement**
   - Dengue burden in Pakistan/Karachi, motivation for numerical early-warning systems.
   - *Reference:* [docs/architecture/requirements.md](../architecture/requirements.md), [docs/architecture/decisions.md](../architecture/decisions.md).
2. **Data Acquisition, Provenance & Quality Control**
   - OpenDengue V1.4, NASA POWER (`24.86 N, 67.01 E`), NOAA GHCN-Daily cross-check (`PKM00041780`), D1 fallback decision & limitation statement.
   - *Tables/Figures:* Quality summary by year (`docs/architecture/data-quality.md`), `docs/images/02_data.png`, `docs/images/03_quality.png`.
3. **Compartmental Host–Vector Mathematical Model**
   - SIR/SI ODEs, Mordecai et al. (2017) thermal traits, unit conversion (D13), $R_0^2$ Next-Generation Matrix derivation, susceptible depletion note.
   - *Tables/Figures:* Parameter table (`src/dengue_ews/model/params.yaml`), [docs/architecture/model-spec.md](../architecture/model-spec.md).
4. **From-Scratch Numerical Methods & Verification**
   - Interpolation (Runge phenomenon), Euler vs. RK4 (convergence orders), Golden Section calibration, Newton-Raphson vs. Bisection thresholds, Bisection peak, Trapezoid & Simpson 1/3+3/8 burden.
   - *Tables/Figures:* SciPy cross-check table (`docs/development/verification-report.md`), `docs/images/09_*.png`–`16_*.png`.
5. **Chronological Back-Testing, Ablations & Early-Warning Evaluation**
   - Strict no-look-ahead architecture, persistence & seasonal-naive baselines, empirical `back-test error range`, D6 ablations, D12 heuristic risk timeline, honest verdict (`moderate skill (not yet accurate)`).
   - *Tables/Figures:* Per-season/horizon tables (`docs/guides/backtest-report.md`), `docs/images/05_compare.png`, `docs/images/08_backtest.png`.
6. **Software Engineering, API, Database & CI**
   - PostgreSQL + SQLAlchemy 2.0 + Alembic (12 tables), FastAPI `/api/v1`, React 18 + Plotly.js + KaTeX, load-test benchmarks (`docs/development/performance.md`), verification matrix (`docs/development/verification-matrix.md`).
7. **Conclusions, Limitations & Future Work**
   - Summary of verified numerical accuracy vs. epidemiological forecast limits when using national/proxy data.
