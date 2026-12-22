# 10-Minute Live Demo Script

## Pre-Demo Checklist
1. Confirm PostgreSQL is running and `.env` is configured (`DATABASE_URL`).
2. Run `python -m dengue_ews.cli bootstrap` (or verify `/api/v1/health` returns `{"status": "ok", "database": "connected"}`).
3. Start backend: `.venv\Scripts\uvicorn.exe dengue_ews.api.app:app --host 127.0.0.1 --port 8000`
4. Start frontend: `cd frontend && npm run dev -- --host 127.0.0.1 --port 5173`
5. Open `http://127.0.0.1:5173` in a browser; keep `docs/images/` and `docs/results.json` open as offline backup.

## Timed 10-Minute Walkthrough

- **0:00 – 1:30 | Overview (`/`)**: Read the warning line and the notice with the date of the newest NIH bulletin. Show the province table, select **Khyber Pakhtunkhwa**, and read the summary next to the chart with the range and the High level. Then select **Islamabad** (trial forecast) and **Punjab** (last reported season, no forecast) and say why.
- **1:30 – 2:30 | Dengue Trends & Risk Map (`/trends`, `/risk-map`)**: Compare the years on one calendar and show Punjab's empty weeks. On the map, select a province, then switch the district table to **Sindh** and read the note on Karachi.
- **2:30 – 4:00 | Predictions (`/predictions?region=kp`)**: Choose the start week `2025-09-01` and `8 weeks`, press **Run forecast**, and compare the forecast with what was reported: 7 of 8 weeks inside the range, but the middle too low. This is the honest weak point.
- **4:00 – 5:00 | Early Warnings & Weather (`/warnings`, `/environment`)**: Read one warning card, the difference between watch, alert and warning, and the record of past warnings. On **Weather**, show the test that found no overall gain from weather.
- **5:00 – 6:30 | Data & Methodology (`/methodology`)**: Open **Data Quality** for the checks of the bulletins and **Forecast Validation** for every past warning. Then the national study of 2013–2017: **Model Comparison** and **Back-testing** for the verdict (`moderate skill (not yet accurate)`, `+0.116` vs. persistence in-sample, about equal to persistence when settings are chosen on held-out seasons). Open **Critical Temperature** and click the `2013-08-26` build-up button to show `[T_low, T_high]` (about `26.8 C` – `33.6 C`).
- **6:30 – 9:30 | Numerical Methods (`/methodology/methods/*`)**:
  - Each page opens with what the method does, why the system needs it, its code file and its limitations.
  - Open **Golden Section** and click **Play** to animate `[a, b, c, d]` narrowing on $E(\beta_0)$.
  - Open **Newton-Raphson** to contrast about `5` Newton iterations vs. `24` Bisection iterations on the log-residual plot.
  - Open **Euler vs RK4** and **Method Map** to show log-log convergence slopes and SciPy cross-checks; finish on **Technical Parameters** for the stored run settings.
- **9:30 – 10:00 | Summary & Q&A**: Reiterate scientific honesty (real data, strict causality, documented limits).

## Fallback Plan (If Network or Database Fails)
- **If external network fails:** The entire stack runs 100% locally from `data/raw/`, `data/processed/`, and local PostgreSQL — no external network is needed during the demo, except for the 16-day weather forecast, which the page then marks as not available.
- **If PostgreSQL fails:** Restart the local PostgreSQL service/cluster; if unavailable during live presentation, show the screenshots in `docs/images/`, `docs/development/verification-report.md`, and `docs/results.json`.
- **If API returns an error:** Point out the clean RFC 7807 `application/problem+json` error banner (no stack trace, includes `request_id`).
