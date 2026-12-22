# User guide

The dashboard is for public-health planners and students. It shows suspected dengue cases by
province from the weekly bulletins of the National Institute of Health (NIH), forecasts the next
12 weeks for Sindh, Khyber Pakhtunkhwa, Balochistan and, as a trial, Islamabad, and says when an outbreak is likely.

> **Read this first.** Bulletins appear some weeks after the week they describe. Every main page
> shows the date and age of the newest one, and part of the forecast period has usually passed
> already. Counts are suspected cases. Forecasts have been too low during outbreaks. Never use the
> dashboard for clinical decisions.

## Main pages

| Page | What you see | How to use it |
| :--- | :--- | :--- |
| **Overview** (`/`) | The current warnings in one line, all provinces in a table, a written summary, four key figures and the chart of one province, and preparedness considerations | Start here. Select a province in the table or above the chart. |
| **Dengue Trends** (`/trends`) | Weekly cases of five areas, the years on one calendar, a table per year, and cases next to temperature and rainfall | Compare this season with earlier ones. Gaps in a line are weeks that were not reported. |
| **Predictions** (`/predictions`) | Expected cases for 1, 4, 8 or 12 weeks with a range, the direction, the peak, and past errors | Choose the province, the start week and the period, then press **Run forecast**. The model is fitted on the server with the weeks up to the start week. For an earlier start week the table also shows what was reported later. |
| **Risk Map** (`/risk-map`) | The level of each province, and reported cases by district for Khyber Pakhtunkhwa and Sindh | Select a province on the map. Choose one of the weeks for which NIH lists districts. |
| **Early Warnings** (`/warnings`) | For each province: what changed, what is expected, when, why, how reliable such signals were, and what to consider | Read the record of past warnings at the bottom before relying on a signal. |
| **Weather** (`/environment`) | Observed weather, the usual weather, a 16-day forecast, and how suitable the temperature is for transmission | Background information. The case forecast does not use weather, because it did not make it better. |

### Reading the levels and signals

| Level | Rule |
| :--- | :--- |
| Critical | Higher than 97.5% of the province's weeks so far |
| High | Higher than 90% |
| Elevated | Higher than 75% |
| Normal | Below that |

A **warning** means that the expected number of cases reaches the High level within four weeks. A
**watch** means that only the upper end of the range does. Between them, an **alert** means that the
expected number stays below High, but past errors make reaching it at least 50% likely.

A warning is usually right but often comes when cases are already high. An alert comes earlier and
is wrong more often. A watch misses little but is often a false alarm.

The levels compare a province with its own past. They do not compare provinces with each other and
say nothing about hospital capacity.

### Areas with little data

- **Islamabad** has a trial forecast. It reports so few cases that expecting none was closer in the
  past. Rely on the reported counts.
- **Punjab** has not reported since the week of 31 March 2025. The Overview and Predictions pages show
  what it reported in the same weeks of 2024–25. That is not a forecast.
- **Karachi**: its districts appear in 11 bulletins only. The Risk Map shows those counts. No
  Karachi forecast is made or estimated from the Sindh total.

## Data & Methodology

The technical workspace, for readers who want to check the work.

| Page | What it covers |
| :--- | :--- |
| Overview (`/methodology`) | The three kinds of output (simulation, forecast, warning) and links to everything below |
| Data Sources | Where every number comes from, with citations and the weekly records as CSV |
| Data Quality | Completeness and checks of the bulletins; gaps and the station cross-check of the national study |
| Forecast Validation | Errors of all past provincial forecasts, the comparison with simpler rules, and every past warning |
| National study 2013–2017 | The older national series, the host–vector forecast on it, and the weather scenarios |
| Mathematical Models | The host–vector equations, $R_0$, and how a forecast is produced |
| Critical Temperature | $R_0^2$ against temperature and the band where outbreaks can grow |
| Numerical Methods | One page per method (below) |
| Model Comparison | A past forecast next to what really happened and two simple baselines |
| Back-testing | Error and skill per season and horizon, the verdict, and the leave-one-season-out check |
| Error Analysis | MAE, RMSE and relative error worked by hand |
| Technical Parameters | The stored run, fitted values, solver settings, warning rules and back-test run |

Model Comparison, Back-testing, Error Analysis, Technical Parameters and the method pages all use
the national study. The bar at the top says so.

### Numerical method pages

Each page starts with what the method does, why the system needs it, where it is implemented
and its limitations, then runs it on the real problem it solves, with the iterations, the error
at each step and a cross-check against SciPy.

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
| Bisection Peak | Bracketing root finding | Exact peak week |
| Integration | Trapezoid and Simpson | Total cases over the horizon |
| Error Analysis | MAE, RMSE, relative error | Judging forecasts |
| Method Map | Overview | Which method powers which feature |

## When something looks wrong

- **"Waking up the server…"**: the free server is starting; wait up to a minute.
- **An error banner with a request id**: something failed on the server. Quote the id when you
  report it.
- **"No sustained transmission"**: a valid result late in a season; see
  [troubleshooting](../troubleshooting/troubleshooting.md).

## Navigation and shortcuts

The left sidebar has the seven sections; Data & Methodology opens to show its pages. Collapse the sidebar to icons with the button in the top bar or the `[` key. `T`
switches between the light and dark theme and Ctrl+Enter (Cmd+Enter on a Mac) opens
Predictions. The top bar always shows the area covered and the date of the latest data.

Older addresses (`/forecast`, `/data`, `/methods/newton`, `/predictions/scenario` and so on) still work and
redirect to the new pages.
