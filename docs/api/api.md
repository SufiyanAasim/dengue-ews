# API reference

Base path: `/api/v1`. The machine-readable schema is [`openapi.json`](openapi.json); a running
server also serves interactive docs at `/docs` (Swagger UI) and `/redoc`.

## Conventions

| Topic | Rule |
| :--- | :--- |
| Authentication | None. The API serves public, aggregated data and holds no user accounts. |
| Request headers | `Content-Type: application/json` for `POST` bodies. |
| Response headers | Every response carries `X-Request-ID`; quote it when reporting a problem. |
| Rate limit | `RATE_LIMIT_PER_MINUTE` requests per minute per client IP (default 600). |
| Timeout | Requests longer than `REQUEST_TIMEOUT_SECONDS` (default 30) are stopped. |
| Dates | ISO `YYYY-MM-DD`; a forecast `origin` must be a Monday week start present in the data. |
| Units | Cases are reported cases per week; time offsets are weeks after the origin. |

### Errors

Application errors use RFC 7807 `application/problem+json`:

```json
{
  "type": "https://httpstatuses.com/422",
  "title": "Validation Error",
  "status": 422,
  "detail": "body.horizon_weeks: Input should be less than or equal to 12",
  "request_id": "d94a0457080c"
}
```

| Status | Meaning |
| :---: | :--- |
| 200 | Success |
| 202 | Background job accepted (`POST /solver-study/run`) |
| 404 | Unknown run id, origin or route (unknown routes return FastAPI's plain `{"detail": "Not Found"}`) |
| 409 | Database not loaded yet; run `bootstrap` |
| 422 | Validation failed, or the inputs cannot be computed (e.g. an interval that does not bracket a root) |
| 429 | Rate limit exceeded |
| 500 | Unexpected error; no stack trace is returned |
| 503 | Database unavailable |
| 504 | Request exceeded the time limit |

## Core endpoints

### `GET /health`

Liveness and database check. Used by Render's health check.

```bash
curl https://<api-host>/api/v1/health
```

```json
{"status": "ok", "database": "connected", "code_version": "4.0.0"}
```

### `GET /risk/current`

Risk level of the latest stored forecast (heuristic rules from
`src/dengue_ews/forecast/risk_rules.yaml`).

```json
{
  "run_id": "fc_2017-11-20_h12_climatology",
  "forecast_origin": "2017-11-20",
  "risk_level": "High",
  "reasons": ["Growth=1.50x >= 1.50x with peak=189.5"],
  "growth_ratio": 1.5037802039736365,
  "peak_capacity_ratio": 0.37895261140135644,
  "capacity_per_week": 500.0,
  "is_heuristic": true
}
```

### `POST /forecast`

Calibrates the model on the 8 weeks up to `origin` and forecasts the next weeks. Strictly causal:
no data after `origin` is used, except in `observed` mode, which is labelled a hindcast.

| Field | Type | Default | Rules |
| :--- | :--- | :--- | :--- |
| `origin` | string or null | latest observed week | Week start present in the data |
| `horizon_weeks` | integer | `12` | 4–12 |
| `weather_mode` | string | `climatology` | `climatology`, `persistence` or `observed` |
| `step_h` | number | `0.25` | RK4 step in weeks; must divide 1 week exactly |
| `capacity_per_week` | number | `500` | 0–1,000,000 |

```bash
curl -X POST https://<api-host>/api/v1/forecast \
  -H "Content-Type: application/json" \
  -d '{"origin": "2017-09-04", "horizon_weeks": 4}'
```

Response (abridged):

```json
{
  "origin": "2017-09-04",
  "weather_mode": "climatology",
  "is_hindcast": false,
  "beta0": 0.3181841802473464,
  "risk_level": "Critical",
  "target_weeks": ["2017-09-11", "2017-09-18", "2017-09-25", "2017-10-02"],
  "predicted_cases": [2194.13, 2400.21, 2562.56, 2745.50],
  "error_bands": [{"horizon": 1, "label": "back-test error range", "n_samples": 78,
                   "lower": 2171.12, "upper": 2533.39}],
  "peak_status": "peak_beyond_horizon",
  "primary_peak_week": 4.0,
  "primary_peak_cases": 2850.13,
  "burden_trapezoid": 9905.32,
  "burden_simpson": 9912.25,
  "burden_ode_cumulative": 9902.40,
  "discrete_weeks_above_capacity": 5,
  "refined_weeks_above_capacity": 4.0
}
```

`peak_status` is `peak_found`, `peak_beyond_horizon` (still rising at the end) or
`already_past_peak` (falling from the start). `discrete_weeks_above_capacity` counts the weekly
samples including the origin week; `refined_weeks_above_capacity` is the continuous duration
found by bisection.

### `GET /forecast/latest`

The forecast stored by the last `bootstrap` or `run-forecast`, in the same shape as above plus
`run_id`.

### `POST /thresholds`

Critical temperatures where $R_0^2(T) = 1$, solved with Newton–Raphson and Bisection.

| Field | Type | Default | Rules |
| :--- | :--- | :--- | :--- |
| `beta0` | number or null | latest calibrated value | 0 < `beta0` ≤ 20 |
| `tol` | number | `1e-6` | Root tolerance |
| `rain_mm_week` | number | `0` | Weekly rainfall used by the rainfall multiplier |

If $\max_T R_0^2(T) \le 1$ the status is `no_sustained_transmission` and both roots are `null`.
This is the normal result late in a season, when the calibrated $\beta_0$ is small.

### `POST /scenario`

Re-runs the calibrated model with shifted weather: `temp_delta_c` (−10 to 10, default 2) and
`rain_scale` (0–5, default 1.5), returning baseline and scenario curves and the differences in
peak week and size. Other fields as in `/forecast`.

### `GET /backtest/summary`

Rolling-origin back-test of the default configuration: per-season and per-horizon MAE and skill,
the verdict, warning skill (hits, false alarms, misses, precision, recall) and run metadata.

### `GET /backtest/compare?origin=&weather_mode=climatology&horizon_weeks=12`

Model, persistence, seasonal-naive and actual values for one back-test origin.
`GET /backtest/origins` lists valid origins.

## Provincial forecast endpoints

Regions are `sindh`, `kp`, `balochistan` (forecast), `islamabad` (trial forecast) and `punjab` (data
only).
Method and rules: [regional-forecast.md](../guides/regional-forecast.md).

### `GET /regional/outlook`

Newest forecast, level and warning of every province.

- `regions`: areas with a forecast. `basis` is `model` or `trial`. `warning` is `none`, `watch`,
  `alert` or `warning`. `high_chance` is the share of past errors that would lift one of the next
  four weeks to High.
- `reference`: areas without a forecast (Punjab), with the last reported week and `last_season`, the
  counts of the same twelve weeks in the newest season that was reported in full.

### `POST /regional/forecast`

| Field | Type | Default | Meaning |
| :--- | :--- | :--- | :--- |
| `region` | string | required | `sindh`, `kp`, `balochistan` or `islamabad` |
| `origin` | date | newest week | Monday; only data up to this week is used |
| `horizon_weeks` | 1–12 | 12 | Weeks ahead |

```bash
curl -X POST https://<api-host>/api/v1/regional/forecast \
  -H "Content-Type: application/json" \
  -d '{"region": "kp", "origin": "2025-09-01", "horizon_weeks": 8}'
```

Each entry of `forecast` has `week_start`, `weeks_ahead`, `cases`, `lower`, `upper` and `reported`
(the later count, or `null`). An unknown region gives 404; a region without a forecast or an origin
outside the allowed weeks gives 422.

## All endpoints

| Method | Path | Purpose |
| :--- | :--- | :--- |
| GET | `/health` | Liveness and database status |
| GET | `/regions` | Regions in the database |
| GET | `/regional/outlook` | Forecast, level and warning per province |
| POST | `/regional/forecast` | Fit and run the forecast for one province |
| GET | `/regional/series` | Weekly cases and weather of one region |
| GET | `/regional/evaluation` | Back-test and warning record of one province |
| GET | `/regional/districts` | Reported cases by district for one week |
| GET | `/regional/environment` | Observed, usual and forecast weather |
| GET | `/regional/quality` | Data quality of the bulletins |
| GET | `/data/cases` | Weekly cases; optional `region`, `start_date`, `end_date` |
| GET | `/data/weather` | Weekly temperature, rainfall, humidity; optional `region` and date range |
| GET | `/data/quality` | Data quality report (gaps, interpolation, NOAA cross-check) |
| POST | `/simulate` | Run the ODE model for given parameters |
| GET | `/solver-study` | Stored Euler vs RK4 convergence study |
| POST | `/solver-study/run` | Re-run the solver study |
| GET | `/calibration/{run_id}` | Stored calibration run |
| GET | `/calibration/{run_id}/trace` | Golden Section iterations of that run |
| POST | `/thresholds` | Critical temperatures (Newton vs Bisection) |
| POST | `/peak` | Peak week and size from a calibrated hindcast |
| POST | `/burden` | Total cases (trapezoid, Simpson, ODE) and time above capacity |
| GET | `/forecast/latest` | Latest stored forecast |
| POST | `/forecast` | Live forecast from any origin |
| POST | `/scenario` | Temperature and rainfall what-if |
| GET | `/backtest/summary` | Back-test metrics, verdict and warning skill |
| GET | `/backtest/origins` | Origins available for comparison |
| GET | `/backtest/compare` | Forecast vs baselines vs actual for one origin |
| GET | `/backtest/runs/{run_id}` | Stored back-test run |
| GET | `/risk/current` | Current heuristic risk level |
| POST | `/methods/golden-section` | Golden Section on a test function |
| POST | `/methods/bisection` | Bisection on a test function |
| POST | `/methods/newton` | Newton–Raphson on a test function |
| POST | `/methods/interpolation` | Linear and Newton divided-difference interpolation |
| POST | `/methods/integration` | Trapezoid and Simpson on a test function |
| POST | `/methods/interpolation/dengue` | Gap filling on the real weekly data |
| POST | `/methods/ode-compare` | Euler vs RK4 on the dengue model |
| POST | `/methods/golden-section/dengue` | Golden Section calibration trace on real data |
| POST | `/methods/thresholds-demo` | Threshold root finding with full traces |
| POST | `/methods/peak-bisection` | Peak detection with bisection traces; when the incidence peak falls on a week boundary (`peak_at_knot`), the `prevalence` block carries the dI/dt = 0 bisection trace |
| POST | `/methods/integration/dengue` | Burden integration on a calibrated hindcast |
| GET | `/methods/errors-worked` | MAE, RMSE and relative error worked example |
| GET | `/methods/map` | Which numerical method powers which feature |

Request and response fields for every endpoint are listed in [`openapi.json`](openapi.json).
Regenerate it after changing the API:

```bash
python -c "from dengue_ews.api.app import export_openapi_schema; export_openapi_schema()"
cd frontend && npm run gen:api
```
