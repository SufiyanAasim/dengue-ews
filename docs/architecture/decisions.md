# Architectural & Scientific Decisions Log

All resolved design decisions for the *Dengue Outbreak Prediction and Early Warning System Using Numerical Methods* project. Later implementation prompts rely on these decisions verbatim.

---

### D1 — Target Region & Data Availability Fallback
Choose automatically the first available option in this priority order that has **at least 3 distinct outbreak seasons** of real data:
1. Karachi weekly
2. Sindh weekly (using Karachi weather as a stated spatial proxy)
3. Karachi monthly (compare the model against monthly sums of simulated incidence; **never** disaggregate or split monthly counts into synthetic weeks)
4. National weekly (Pakistan)

**Mandatory disclosure:** State the chosen spatial/temporal resolution and its proxy limitation in every generated report and on the dashboard.

---

### D2 — Outbreak Peak Definition
- **Primary peak:** Peak of **incidence** (new reported cases per unit time), located as the root of `d(incidence)/dt = 0` using the **Bisection method**.
- **Secondary metric:** Also report the **prevalence peak** (root of `dI/dt = 0` via Bisection).

---

### D3 — Model Calibration
- Optimize over `log(beta0)` using **Golden Section Search** (preceded by a coarse grid scan to verify unimodality).
- For each candidate `beta0`, compute the reporting scale `kappa = rho * N_h` in **closed form** via ordinary least squares against reported cases.
- Thermal trait parameters, initial seed, and total human population `N_h` are fixed from peer-reviewed literature sources.
- **Mandatory checks:** Parameter sensitivity analysis and a synthetic parameter-recovery test (strictly inside `tests/`, clearly labelled synthetic).

---

### D4 — Future Weather Modes
Support three explicit weather modes for forecasting:
1. `observed`: Uses actual future weather (strictly for retrospective evaluation; **always labelled `hindcast`**).
2. `climatology`: **Headline forecast mode**, constructed strictly from earlier years (`< origin_year`) to prevent look-ahead.
3. `persistence`: Baseline mode holding the last observed week's weather constant over the forecast horizon.

---

### D5 — Compartmental Epidemic Model
- Human population: **SIR** (`S_h, I_h, R_h`)
- Mosquito population: **SI** (`S_v, I_v`)
- Include the extrinsic incubation period survival factor `exp(-mu * tau)` in mosquito-to-human transmission and in the basic reproduction number `R0`.
- **No extra compartments** (no exposed `E` compartment; incubation survival is represented via `exp(-mu * tau)`).

---

### D6 — Rainfall & Humidity Effects
- Rainfall enters as a **lagged saturating multiplier** on transmission, with **default effect OFF**.
- Humidity is **OFF by default**.
- Both are evaluated via **ablation in out-of-sample back-testing** and enabled in the default configuration **only if** out-of-sample forecast error improves.
- **Result (v1.0.0):** with the recent-window calibration (D16), rainfall raised mean climatology MAE from 574.86 to 589.09 and humidity raised it to 646.18, so both stay OFF.

---

### D7 — Critical Temperature Threshold (`R0^2(T) - 1 = 0`)
- Locate the thermal optimum `T_opt` of `R0^2(T)` using **Golden Section Search**.
- Solve `R0^2(T) - 1 = 0` using **Newton–Raphson** with initial guesses on each side of `T_opt` (yielding lower and upper critical temperatures).
- Cross-check convergence and roots against **Bisection** on the same equation.
- Edge case: If `max R0^2(T) <= 1`, report `"no sustained transmission"`.

---

### D8 — Interpolation & Gap Handling
- **Linear interpolation** by default.
- **Newton divided difference** interpolation only on a local window of **degree at most 3** for gaps of **at most 2 weeks**.
- Gaps longer than 2 weeks remain missing (not interpolated).
- Gap filling inside back-tests is **strictly causal** (uses only data at or before forecast origin `t`).
- Weather knots are aligned at **week starts** (`week_start`).

---

### D9 — ODE Solver Accuracy Study
- Keep weather forcing fixed across all step sizes.
- Evaluate Euler and RK4 at step sizes `h in {1, 1/2, 1/4, 1/8}` (plus `1/16, 1/32` weeks).
- Reference solution: **RK4 at `h = 1/256`**, independently cross-checked against `scipy.integrate.solve_ivp` (in tests/verification only).
- Report observed orders of convergence from **log-log slopes** of error vs. `h`.

---

### D10 — Numerical Integration & Burden Estimation
- Use **Simpson's 1/3 rule** on the even part of the sub-intervals, and **Simpson's 3/8 rule** on the last 3 intervals if the total interval count is odd (also compare against Trapezoidal rule).
- Independent cross-check: include **cumulative incidence** as an extra ODE state during integration and compare against quadrature.
- Hospital **capacity** is defined in units of **reported cases per week**.

---

### D11 — Evaluation Metrics, Baselines & Error Bands
- Primary metrics: **MAE** and **RMSE**.
- **Relative error** is computed and reported **only** where `actual >= 5` cases (to avoid division-by-small-number distortion).
- Mandatory baselines: **persistence** (last observed week carried forward) and **same-week-last-year**.
- Forecast uncertainty band: **empirical quantiles of residuals** from strictly earlier forecast origins, explicitly labelled **`back-test error range`**.

---

### D12 — Early Warning Risk Levels
- Risk levels `Low`, `Moderate`, `High`, `Critical` are determined by explicit, configurable rules combining:
  1. Forecast growth rate
  2. Predicted peak vs. hospital capacity
  3. Current/forecast temperature vs. critical transmission temperature
- Evaluated retrospectively on past seasons and explicitly documented as **heuristic**.

---

### D13 — Solver Time Units
- The ODE solver clock `t` is measured in **weeks**.
- All per-day biological/entomological rates from literature are multiplied by `7` in **one single, unit-tested conversion function**.

---

### D14 — Database Schema Additions
Extend the 10 proposal tables with:
- A `data_sources` table for dataset provenance (`url`, `retrieved_at`, `licence`, `sha256`).
- `case_definition`, `forecast_origin`, `weather_mode`, `code_version`, and `params` (`JSONB`) columns on `dengue_cases` / `model_runs` as appropriate.

---

### D15 — Offline Execution vs. Live API Serving
- Heavy computational jobs (calibration, rolling-origin back-testing, solver convergence studies) run **offline via CLI** and persist their results and traces to the database/artifacts.
- The FastAPI backend serves stored results plus **lightweight live computations** (e.g. single-horizon scenario simulation, threshold lookup, burden integration).

---

### Scientific Note — Susceptible Depletion in Large Cities
> If reported cases represent a small fraction of infections in a very large city (such as Karachi, population ~15–20M), susceptible depletion (`S_h / N_h`) is negligible over a single season, and the epidemic peak is driven primarily by **weather forcing** (temperature/rainfall modulation of vector transmission) rather than herd immunity. All project documents, reports, and dashboard interpretations **must not claim otherwise**.

---

### D16 — Recent-Window Forecast Calibration
- **Problem:** the original calibration simulated the whole history from a $10^{-6}$ seed. The
  2013 epidemic then used up 94% of susceptibles, so later seasons could only be fitted with a
  reporting fraction above 1, and back-test forecasts lost to both baselines.
- **Decision:** at every origin, fit $\beta_0$ on the last 8 weeks only, starting on the dominant
  eigenvector of the linearised infected subsystem with a $10^{-12}$ seed (linear regime,
  $s \approx 1$). Weights are $0.4^{\text{age}}$ and a ridge prior (weight 0.03) pulls
  $\log\beta_0$ towards $R_0^2(28^\circ\text{C}) = 0.4$. Golden Section searches
  $\pm 1.2$ around that value. $\kappa$ keeps its closed-form least-squares solution.
- **Climatology:** the mean of the 10 full years before the origin year from the NASA POWER
  1981+ weekly record (table `weather_history`), so 2013 no longer falls back to persistence.
- **Evidence:** over 82 origins, mean skill +0.116 vs persistence and +0.400 vs seasonal naive.
  With settings chosen on held-out seasons the skill is −0.064 and +0.337. Wider $\beta_0$
  ranges were tested and made forecasts much worse.
- **Consequence:** the reporting fraction $\rho$ is not identified and is reported as null. The
  whole-history fit remains available (`window_weeks=None`) for comparison and teaching.

---

### D17 — Provincial Forecasts from the NIH Bulletins
- **Problem:** the national weekly series ends in November 2017, so the system could only show what
  it would have said then. D1 also ruled out Sindh for lack of three seasons.
- **Finding:** the NIH weekly bulletins give an unbroken weekly series from 29 May 2023 for Sindh,
  Khyber Pakhtunkhwa, Balochistan and Islamabad, now four seasons.
- **Decision:** the main pages use this series. Sindh, Khyber Pakhtunkhwa and Balochistan get
  forecasts and warnings. Punjab and Islamabad: see D18.
  Karachi has district figures in 11 weeks only, so its observed counts are shown and no forecast
  is made or derived from the provincial total.
- **Model:** ridge regression of log growth on recent growth and season, one per province and
  horizon. It was chosen on weeks before 24 November 2025 against persistence, the same week last
  year and the same regression with weather. The host–vector model was less accurate on the same
  weeks. Results: [evaluation report](../guides/regional-evaluation.md).
- **Levels:** percentiles (75, 90, 97.5) of the province's own past, because no official limits per
  province were found. D12 stays in force for the national study.
- **Consequence:** the national study and the host–vector model are kept, labelled as a study of
  2013–2017, under Data & Methodology. Different case definitions (suspected and confirmed) are
  never joined into one series.

### D18 — Alert Level, Islamabad and Punjab
- **Problem:** warnings came late, forecasts were too low in outbreaks, and two of five areas showed
  no result.
- **Alert:** a level between watch and warning when at least half of the past error sets lift one of
  the next four weeks to High. The threshold was chosen with rules fixed beforehand, on weeks before
  24 November 2025.
- **Forecast:** six blends and corrections were tested by the same procedure. None passed, so the
  model is unchanged. The code and results stay in the repository
  (`forecast/regional_candidates.py`).
- **Islamabad:** gets the forecast as a trial. Levels need at least 5, 10 and 20 cases a week, so that
  two cases are not called High.
- **Punjab:** gets no forecast. Its last full season is shown for the same weeks, with how much such
  counts differ between years in the other provinces.
- **Blind test:** weeks from 23 November 2026 on are scored separately in the evaluation report.
