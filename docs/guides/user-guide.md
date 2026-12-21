# User guide

The dashboard is for public-health planners and students. It shows Pakistan's weekly dengue
cases (2013–2017) next to Karachi weather and explains, step by step, how each number is
computed.

> **Read this first.** Forecasts beat simple baselines in back-tests but are not accurate
> enough for decisions on their own. Risk levels are heuristic rules, not probabilities. Never
> use the dashboard for clinical decisions.

## Planner pages

| Page | What you see | How to use it |
| :--- | :--- | :--- |
| **Overview** (`/`) | Current risk level, latest forecast, key back-test numbers, data limitation note | Start here. The badge under the risk level says which stored run it comes from. |
| **Data** (`/data`) | Weekly cases and weather; outbreak seasons shaded; interpolated weeks marked | Hover a point to read its exact value and source. |
| **Data quality** (`/quality`) | Gaps, filled weeks, NOAA station cross-check | Gaps longer than 2 weeks are left empty on purpose. |
| **Forecast** (`/forecast`) | Forecast for the next 4–12 weeks with the back-test error range, peak and burden | Choose the start week, the horizon, the weather assumption and the hospital capacity. |
| **Forecast vs actual** (`/compare`) | A past forecast next to what really happened and two simple baselines | Pick a start week from the list to judge the model honestly. |
| **Critical temperature** (`/thresholds`) | $R_0^2$ against temperature and the band where outbreaks can grow | Pick the week to fit transmission at. Late in a season $R_0^2$ stays below 1 everywhere ("No sustained transmission"); the outbreak build-up buttons show the band. |
| **Scenario** (`/scenario`) | Baseline vs a warmer or wetter scenario | Pick a start week and move the sliders; the curves update after a short pause. |
| **Back-test** (`/backtest`) | Error and skill per season and horizon, the verdict, early-warning hit rate, and the leave-one-season-out check | Skill above 0 means better than the baseline. |

### Weather assumptions on the Forecast page

| Option | Meaning |
| :--- | :--- |
| **Climatology** (default) | Future weeks use the average of the 10 previous years. A real forecast. |
| **Persistence** | The start week's weather is repeated. |
| **Observed (hindcast)** | Uses the weather that really happened, which is only known afterwards. Marked as a hindcast. |

### Reading the risk level

| Level | Rule (capacity = 500 reported cases per week) |
| :--- | :--- |
| Critical | Forecast peak at or above capacity, and cases growing at least 1.25× or already at capacity |
| High | Forecast peak at least half of capacity while the temperature is inside the transmission band, or cases growing at least 1.5× to a peak of 100 or more |
| Moderate | Cases growing at least 1.15× while the temperature is inside the band, or a peak of at least 20% of capacity |
| Low | None of the above |

The exact thresholds are in `src/dengue_ews/forecast/risk_rules.yaml`. In the back-test, a
High or Critical warning was followed by a week above capacity within 4 weeks in 82% of cases,
and when capacity was reached within 4 weeks, a warning had been given 64% of the time.

## Numerical method pages

Each page shows one method from the course on the real problem it solves, with the iterations,
the error at each step and a play control to animate them.

The pages that run the model open at 2013-08-26, three weeks before the 2013 peak, so there is
an outbreak to work on. Their start-week list only offers weeks with enough observed data after
them. On the Bisection page, when the incidence peak falls exactly on a week boundary the slope
jumps instead of crossing zero, so the page bisects the smooth peak of infectious people
(dI/dt = 0) and says so.

| Page | Method | Used for |
| :--- | :--- | :--- |
| Interpolation | Linear and Newton divided differences | Filling gaps of up to 2 weeks |
| Euler vs RK4 | ODE solvers | Simulating the epidemic model |
| Golden Section | One-dimensional minimisation | Fitting the transmission scale $\beta_0$ |
| Newton–Raphson | Root finding with derivatives | Critical temperatures |
| Bisection peak | Bracketing root finding | Exact peak week |
| Integration | Trapezoid and Simpson | Total cases over the horizon |
| Errors | MAE, RMSE, relative error | Judging forecasts |
| Method map | Overview | Which method powers which feature |

## When something looks wrong

- **"Waking up the server…"**: the free server is starting; wait up to a minute.
- **An error banner with a request id**: something failed on the server. Quote the id when you
  report it.
- **"No sustained transmission"**: a valid result late in a season; see
  [troubleshooting](../troubleshooting/troubleshooting.md).

## Navigation and shortcuts

The left sidebar lists the planning pages and the numerical-method pages; collapse it to icons
with the button in the top bar or the `[` key. `T` switches between the light and dark theme
and Ctrl+Enter (Cmd+Enter on a Mac) opens the Forecast page. On wide screens the run pill in the
top bar shows the stored run, scope, solver and back-test settings. On the Overview, `1`, `2` and `3` show or hide the forecast, the back-test error
range and the capacity line, and `D` opens or closes the provenance panel. Drag across the main
chart to zoom into a period; double-click or press Reset zoom to go back. On the Golden Section,
Newton-Raphson and Bisection Peak pages, hover a row of the iteration table to see that step on
the chart.

The moving dots and rings in the background are decoration only: small dots stand for
mosquitoes, rings for people, and the waves along the bottom for seasonal outbreaks. They carry
no data and stay still when the operating system asks for reduced motion.
