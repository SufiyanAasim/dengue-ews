# 10-Minute Live Demo Script

## Pre-Demo Checklist
1. Confirm PostgreSQL is running and `.env` is configured (`DATABASE_URL`).
2. Run `python -m dengue_ews.cli bootstrap` (or verify `/api/v1/health` returns `{"status": "ok", "database": "connected"}`).
3. Start backend: `.venv\Scripts\uvicorn.exe dengue_ews.api.app:app --host 127.0.0.1 --port 8000`
4. Start frontend: `cd frontend && npm run dev -- --host 127.0.0.1 --port 5173`
5. Open `http://127.0.0.1:5173` in a browser; keep `docs/images/` and `docs/results.json` open as offline backup.

## Timed 10-Minute Walkthrough

- **0:00 – 1:30 | Overview (`/`)**: Read the generated situation summary and the **High** warning with its meaning, point out the **Historical demonstration mode** notice (data ends 20 Nov 2017), the four key figures, the reported-vs-predicted chart, and "About this prediction" (run id, data, weather assumption, validation).
- **1:30 – 2:30 | Dengue Trends & Risk Map (`/trends`, `/risk-map`)**: Show the shaded `[2013, 2014, 2017]` outbreak seasons and the season comparison; on **Risk Map**, explain why provinces and cities are "Not available" (national data only, no invented sub-national risk).
- **2:30 – 4:00 | Predictions (`/predictions`)**: Switch the weather assumption to `What actually happened (hindcast)` to show the **Hindcast** badge; change the start week, the forecast period (`4`–`12` weeks) and the planning capacity; open **Technical details** for the fractional peak week (Bisection), Trapezoid vs. Simpson 1/3+3/8 burden, and the error range per week ahead.
- **4:00 – 5:00 | Early Warnings (`/warnings`)**: Walk through what each level means, the track record (82% of High/Critical warnings followed by a week at capacity within 4 weeks) and the lead time per season.
- **5:00 – 6:30 | Data & Methodology (`/methodology`)**: Open **Data Sources** and **Data Quality** (`256` calendar weeks, `<=2w` gap filling, NOAA cross-check $r = 0.987$), then **Model Comparison** and **Back-testing** for the honest verdict (`moderate skill (not yet accurate)`, `+0.116` vs. persistence in-sample, about equal to persistence when settings are chosen on held-out seasons). Open **Critical Temperature** and click the `2013-08-26` build-up button to show `[T_low, T_high]` (about `26.8 C` – `33.6 C`).
- **6:30 – 9:30 | Numerical Methods (`/methodology/methods/*`)**:
  - Each page opens with what the method does, why the system needs it, its code file and its limitations.
  - Open **Golden Section** and click **Play** to animate `[a, b, c, d]` narrowing on $E(\beta_0)$.
  - Open **Newton-Raphson** to contrast about `5` Newton iterations vs. `24` Bisection iterations on the log-residual plot.
  - Open **Euler vs RK4** and **Method Map** to show log-log convergence slopes and SciPy cross-checks; finish on **Technical Parameters** for the stored run settings.
- **9:30 – 10:00 | Summary & Q&A**: Reiterate scientific honesty (real data, strict causality, documented limits).

## Fallback Plan (If Network or Database Fails)
- **If external network fails:** The entire stack runs 100% locally from `data/raw/`, `data/processed/`, and local PostgreSQL — no external network is needed during the demo.
- **If PostgreSQL fails:** Restart the local PostgreSQL service/cluster; if unavailable during live presentation, show the pre-captured `docs/images/01_overview.png`–`19_risk_map.png`, `docs/development/verification-report.md`, and `docs/results.json`.
- **If API returns an error:** Point out the clean RFC 7807 `application/problem+json` error banner (no stack trace, includes `request_id`).
