# 10-Minute Live Demo Script

## Pre-Demo Checklist
1. Confirm PostgreSQL is running and `.env` is configured (`DATABASE_URL`).
2. Run `python -m dengue_ews.cli bootstrap` (or verify `/api/v1/health` returns `{"status": "ok", "database": "connected"}`).
3. Start backend: `.venv\Scripts\uvicorn.exe dengue_ews.api.app:app --host 127.0.0.1 --port 8000`
4. Start frontend: `cd frontend && npm run dev -- --host 127.0.0.1 --port 5173`
5. Open `http://127.0.0.1:5173` in a browser; keep `docs/images/` and `docs/results.json` open as offline backup.

## Timed 10-Minute Walkthrough

- **0:00 – 1:15 | Overview (`/`)**: Point out the **Evidence Classification** bar (Mathematical Simulation vs. Forecast with Measured Error vs. Heuristic Warning), current risk badge with `run_id` provenance, and the **Data Limitation (D1)** disclosure.
- **1:15 – 2:15 | Data & Data Quality (`/data`, `/quality`)**: Show the `256` calendar weeks, amber-marked `<=2w` interpolated points, shaded `[2013, 2014, 2017]` outbreak seasons, and the NOAA GHCN-Daily cross-check ($r = 0.987$ for temperature).
- **2:15 – 4:00 | Forecast (`/forecast`)**: Switch Weather Mode from `Climatology` to `Observed (Hindcast)` to show the explicit **Hindcast** badge; adjust capacity (e.g. `500`) and horizon (`4`–`12w`), highlighting the fractional peak week (Bisection), Trapezoid vs. Simpson 1/3+3/8 burden, and `back-test error range`.
- **4:00 – 5:30 | Forecast vs Actual & Back-Test (`/compare`, `/backtest`)**: Select a past origin (`2013` / `2014`), show persistence and seasonal-naive baselines, then open **Back-Test** to show the honest backend-generated verdict (`moderate skill (not yet accurate)`, `+0.116` vs. persistence in-sample, about equal to persistence when settings are chosen on held-out seasons).
- **5:30 – 7:00 | Critical Temperature & Scenario (`/thresholds`, `/scenario`)**: Click the `2013-08-26` build-up button to show `[T_low, T_high]` (about `26.8 C` – `33.6 C` for $\beta_0$ fitted at that week; the latest late-season fit has no band) and the scale-dependence note; move the temperature/rainfall sliders on **Scenario** to demonstrate debounced live ODE comparison.
- **7:00 – 9:30 | Interactive Numerical Methods (`/methods/*`)**:
  - Open **Golden Section** (`/methods/golden-section`) and click **Play** to animate `[a, b, c, d]` narrowing on $E(\beta_0)$.
  - Open **Newton-Raphson** (`/methods/newton`) to contrast about `5` Newton iterations vs. `24` Bisection iterations on the log-residual plot.
  - Open **Euler vs RK4** (`/methods/ode`) and **Method Map** (`/methods/map`) to show log-log convergence slopes and SciPy cross-checks.
- **9:30 – 10:00 | Summary & Q&A**: Reiterate scientific honesty (real data, strict causality, documented limits).

## Fallback Plan (If Network or Database Fails)
- **If external network fails:** The entire stack runs 100% locally from `data/raw/`, `data/processed/`, and local PostgreSQL — no external network is needed during the demo.
- **If PostgreSQL fails:** Restart the local PostgreSQL service/cluster; if unavailable during live presentation, show the pre-captured `docs/images/01_overview.png`–`16_method_map.png`, `docs/development/verification-report.md`, and `docs/results.json`.
- **If API returns an error:** Point out the clean RFC 7807 `application/problem+json` error banner (no stack trace, includes `request_id`).
