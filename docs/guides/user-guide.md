# User guide

The dashboard is for public-health planners and students. It shows Pakistan's weekly dengue
cases (2013–2017) next to Karachi weather, predicts the next 4–12 weeks, issues a rule-based
warning level, and explains, step by step, how each number is computed.

> **Read this first.** The latest data is the week of 20 November 2017, so the dashboard runs in
> *historical demonstration mode*: it shows what the system would have said at that point, not
> current surveillance. Forecasts have moderate skill and are not accurate enough for decisions
> on their own. Warning levels are heuristic rules, not probabilities. Never use the dashboard
> for clinical decisions.

## Main pages

| Page | What you see | How to use it |
| :--- | :--- | :--- |
| **Overview** (`/`) | A written summary of the latest week, the warning level and what it means, four key figures, reported and predicted cases on one chart, observations, the area covered, and preparedness considerations | Start here. Every sentence is generated from the data and the stored forecast; "About this prediction" says where each part comes from. |
| **Dengue Trends** (`/trends`) | Weekly cases with outbreak seasons shaded, seasons compared week by week, a table per year, and cases next to Karachi weather | Use it to see how this season compares with earlier ones. |
| **Predictions** (`/predictions`) | Expected cases for the next 4–12 weeks with the range of past errors, how reliable the forecast is, and where its inputs come from | Choose the start week, the forecast period, the weather assumption and the planning capacity. A past start week also shows what was reported later. The technical details (calibration, peak root, burden integrals) are in the expandable section at the bottom. |
| **Weather scenarios** (`/predictions/scenario`) | Baseline vs a warmer or wetter scenario | A what-if simulation, not a prediction. Move the sliders; the curves update after a short pause. |
| **Risk Map** (`/risk-map`) | Which areas the system can forecast and warn for | The data is national, so only Pakistan as a whole has a level. Provinces and cities are listed as "Not available" rather than given an invented level. |
| **Early Warnings** (`/warnings`) | The current level, what each level means, how often past warnings were right, and how early they came in each season | Read the track record before relying on a level. |

### Weather assumptions on the Predictions page

| Option | Meaning |
| :--- | :--- |
| **10-year average** (default) | Future weeks use the average of the 10 previous years. A real forecast. |
| **Repeat the start week** | The start week's weather is repeated. |
| **What actually happened (hindcast)** | Uses the weather that really happened, which is only known afterwards. Marked as a hindcast. |

The planning capacity box moves the capacity line and the weeks-above-capacity figure only. The
warning level always uses the system's fixed capacity of 500 cases a week.

### Reading the warning level

| Level | Rule (capacity = 500 reported cases per week) |
| :--- | :--- |
| Critical | Forecast peak at or above capacity, and cases growing at least 1.25× or already at capacity |
| High | Forecast peak at least half of capacity while the temperature is inside the transmission band, or cases growing at least 1.5× to a peak of 100 or more |
| Moderate | Cases growing at least 1.15× while the temperature is inside the band, or a peak of at least 20% of capacity |
| Low | None of the above |

The exact thresholds are in `src/dengue_ews/forecast/risk_rules.yaml`. In the back-test, a
High or Critical warning was followed by a week above capacity within 4 weeks in 82% of cases,
and when capacity was reached within 4 weeks, a warning had been given 64% of the time.

## Data & Methodology

The technical workspace, for readers who want to check the work.

| Page | What it covers |
| :--- | :--- |
| Overview (`/methodology`) | The three kinds of output (simulation, forecast, warning) and links to everything below |
| Data Sources | Where every number comes from, with citations and the weekly records as CSV |
| Data Quality | Gaps, filled weeks and the NOAA station cross-check |
| Mathematical Models | The host–vector equations, $R_0$, and how a forecast is produced |
| Critical Temperature | $R_0^2$ against temperature and the band where outbreaks can grow |
| Numerical Methods | One page per method (below) |
| Model Comparison | A past forecast next to what really happened and two simple baselines |
| Back-testing | Error and skill per season and horizon, the verdict, and the leave-one-season-out check |
| Error Analysis | MAE, RMSE and relative error worked by hand |
| Technical Parameters | The stored run, fitted values, solver settings, warning rules and back-test run |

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

The left sidebar has the six sections; Predictions and Data & Methodology open to show their
pages. Collapse the sidebar to icons with the button in the top bar or the `[` key. `T`
switches between the light and dark theme and Ctrl+Enter (Cmd+Enter on a Mac) opens
Predictions. The top bar always shows the area covered and the date of the latest data.

Addresses from version 2 (`/forecast`, `/data`, `/methods/newton` and so on) still work and
redirect to the new pages.
