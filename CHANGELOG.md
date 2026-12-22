# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/spec/v2.0.0.html). Release highlights live in
[docs/releases](docs/releases/).

## [Unreleased]

### Fixed

- When the API refused a request (too many requests), stopped one that took too long, or failed,
  the browser hid the answer and the dashboard showed a general network error after retrying for up
  to 90 seconds. These answers now carry the CORS header, and the dashboard shows the reason at once.

### Security

- pytest updated from 8.3.4 to 9.2.0, which fixes its handling of temporary folders
  (GHSA-6w46-j5rx-g56g). It is a test tool and not part of the running app.
- The raw-data manifest no longer keeps the signed part of download links, which held temporary
  access keys of the publishers' file storage. The download scripts now drop it as well.

### Changed

- Dependabot proposes React packages together and leaves new major versions of the build tools to a
  manual upgrade, because the bundled update could not be installed.
- Updated: React 19, Plotly 4, SQLAlchemy 2.1, psycopg 3.3, ruff 0.17, mypy 2.5, Playwright 1.66 and
  the GitHub Actions used by the pipelines.
- The README shows the GitHub profiles of all three authors.

## [4.0.0] - 2026-12-22

Codename **Painkiller** (Provincial Forecasts). The main pages move from the national series that ended in 2017 to provincial data up to
November 2026.

### Added

- Weekly suspected cases for five areas from 209 NIH bulletins (2021–2026), with district counts
  for Sindh and Khyber Pakhtunkhwa, weather for six cities, and population from the 2023 census.
- Forecasts 1–12 weeks ahead for Sindh, Khyber Pakhtunkhwa and Balochistan, with ranges, levels
  and outbreak warnings, chosen by a rolling back-test against four alternatives.
- **Alert** level between watch and warning, given when past errors make a High week at least 50%
  likely.
- Trial forecast for Islamabad, and the last reported season of Punjab for the same weeks.
- Six blends and corrections of the forecast, tested with rules fixed beforehand; none was adopted.
- Seven `/api/v1/regional` endpoints; `region` parameter on `/data/cases` and `/data/weather`.
- Weather and Forecast Validation pages; province and district maps.
- Gaussian elimination with partial pivoting in `numerics/`.
- `scripts/refresh_data.py`, the `evaluate-regional` command and a weekly *Refresh data* workflow.
- Dataset inventory, data dictionary, processing log, data research report, forecast method and
  generated data quality and evaluation reports.

### Changed

- Overview, Dengue Trends, Predictions, Risk Map and Early Warnings use the provincial data.
  *Run forecast* fits the model on the server for the chosen week.
- **Breaking:** the national pages (2013–2017) moved to `/methodology/national`. `/predictions/scenario`
  redirects.

- Back-test cache regenerated for 4.0.0 (`backtest_4.0.0_fcf137703ab8.json`); results match 3.0.0.

### Fixed

- `npm run typecheck` checked no files; it now checks the whole dashboard.
- Date pickers use their visible label as accessible name.

## [3.0.0] - 2026-12-22

Codename **Antibiotic** (Product Redesign). The dashboard is rebuilt around the current
situation, predictions and warnings; the technical work moves into Data & Methodology. The
API, model, numerical methods and back-test results are unchanged.

### Added

- Six-section navigation: Overview, Dengue Trends, Predictions, Risk Map, Early Warnings, and
  Data & Methodology.
- Overview with a generated situation summary, the warning level and its meaning, four key
  figures, reported and predicted cases on one chart, observations, preparedness
  considerations and "About this prediction".
- Historical demonstration mode notice on every main page, and the area and latest data date
  in the top bar.
- Dengue Trends, Risk Map (coverage table, no invented sub-national levels), Early Warnings
  (track record and lead times), Mathematical Models and Technical Parameters pages.
- What, why, implementation and limitations at the top of every numerical method page.

### Changed

- **Breaking:** page addresses moved (Forecast is now Predictions at `/predictions`; data,
  quality, comparison, thresholds, back-test and method pages are under `/methodology`). Old
  addresses redirect.
- Predictions keeps the calibration, peak root and burden integrals in an expandable
  *Technical details* section, and explains that the capacity box does not change the
  warning level.
- Restrained visual style: solid surfaces, no glows, gradients or decorative animation.
- Years on Dengue Trends follow the ISO week-year rule.
- End-to-end tests and screenshots cover the new pages and redirects.
- The end-to-end workflow drops the runner's Microsoft apt source before installing browsers.
- Back-test cache regenerated for 3.0.0 (`backtest_3.0.0_42fe111cddbc.json`); results match
  2.0.0.
- README, release notes, release process and roadmap rewritten. Corrected statements that
  humidity drives the model (only temperature does), old test counts, supported versions and
  references to a `develop` branch that does not exist.

### Removed

- **Breaking:** the animated background, cursor spotlight, run-details pill, and the
  Overview's series toggles, `1`/`2`/`3`/`D` shortcuts and provenance panel.

## [2.0.0] - 2026-12-21

Codename **Tablet** (Live Deployment). The API runs on Render and the dashboard on Vercel.

### Removed

- **Breaking:** the Docker setup (`Dockerfile`, `docker-compose.yml`, `.dockerignore`, the
  Docker build job and the Dependabot Docker entry). Deploy with the Render Blueprint and
  Vercel, or run the API with a local Python virtual environment.

### Added

- `GET /` on the API redirects (307) to the interactive docs at `/docs` instead of returning
  `{"detail": "Not Found"}`.
- `HEAD /api/v1/health` for uptime checks; it is kept out of the OpenAPI schema.
- `Deployments` GitHub workflow that records each push to `main` as a `production`
  deployment (after checking the live API and dashboard answer) and each pull request as a
  `preview` deployment.
- The sidebar footer shows the release name: `Dengue-EWS v2.0.0 'Tablet'`.
- The deployment workflow is split into `Deploy Production` (pushes to `main`) and
  `Deploy Preview` (pull requests), so each run shows only its own job.

### Changed

- FastAPI 0.168.4. Validation errors in the OpenAPI schema now include `input` and `ctx`;
  the frontend types were regenerated.
- SciPy is a runtime dependency, so the SciPy cross-checks on the method endpoints work on
  Render.
- GitHub workflows use `actions/checkout@v6`.
- The canonical weekly parquet file is tracked; the authenticity audit skips raw files that
  are not downloaded.
- The cached back-test is regenerated for 2.0.0 (`backtest_2.0.0_35220cea7408.json`). All
  results are identical to 1.0.0; only the version, hash and runtime differ.

### Fixed

- The end-to-end workflow waits for the API with an HTTP GET and a time limit.
- Duplicate OpenAPI operation id for `/api/v1/health`.

## [1.0.0] - 2026-12-21

### Added

- Host–vector SIR/SI dengue model with Mordecai et al. (2017) thermal traits, solved with
  from-scratch Euler and RK4.
- From-scratch numerical engine: linear and Newton divided-difference interpolation,
  trapezoid and composite Simpson 1/3 + 3/8 integration, Bisection, Newton–Raphson and Golden
  Section Search, error metrics and observed convergence order.
- Recent-window calibration (decision D16): 8-week weighted fit started on the growth
  eigenvector, with a ridge prior on $\log\beta_0$.
- 10-year causal weather climatology from the NASA POWER 1981+ record (new
  `weather_history` table, migration `0002`).
- Rolling-origin back-test over 82 origins with persistence and seasonal-naive baselines,
  empirical error ranges, ablations and a leave-one-season-out check.
- Early-warning skill metrics (hits, false alarms, misses, precision, recall) in
  `GET /api/v1/backtest/summary`.
- `peak_status` in `POST /api/v1/forecast` responses.
- FastAPI service with 34 endpoints, RFC 7807 errors, request ids, rate limiting and time limits.
- React dashboard with 8 planner pages and 8 interactive numerical-method pages: glass
  light and dark themes, collapsible icon sidebar, command bar, keyboard shortcuts, an
  interactive Overview (KPI micro-charts, legend toggles, zoom, provenance dock) and an
  animated host–vector background that respects reduced-motion settings.
- Deployment: Render Blueprint (`render.yaml`) and `frontend/vercel.json`.
- GitHub workflows (lint, test, build, security), issue and pull request templates, Dependabot.
- Documentation: API reference, deployment, development, troubleshooting and user guides.

### Changed

- Repository restructured: Python package at `src/dengue_ews`, tests at `tests/`, documents
  grouped under `docs/architecture`, `docs/guides`, `docs/development`, `docs/api` and
  `docs/images`.
- `/peak`, `/burden`, `/scenario` and the method pages use a calibrated hindcast instead of a
  fixed reporting scale.
- `/thresholds` defaults to the latest calibrated $\beta_0$.
- Settings accept `postgres://` URLs and comma-separated `FRONTEND_ORIGIN` lists; new
  `FRONTEND_ORIGIN_REGEX` and `BACKTEST_WORKERS`.
- Back-test cache keys use only the modelling columns, so CLI and scripts share one cache.

### Fixed

- Peak detection no longer reports a rising curve's horizon end as a peak.
- The incidence derivative now includes the humidity multiplier.
- The API reused one database engine instead of creating one per request.
- The API served the newest back-test file, which could be an ablation run; it now serves
  the default configuration.
- False alarms whose verification window had no data are counted separately.
- Alembic no longer silences application logs after migrations.

### Removed

- Unused `temp_delta_c` and `rain_scale` fields from `POST /api/v1/forecast` (they had no
  effect; use `POST /api/v1/scenario`).

[Unreleased]: https://github.com/SufiyanAasim/dengue-ews/compare/v4.0.0...HEAD
[4.0.0]: https://github.com/SufiyanAasim/dengue-ews/compare/v3.0.0...v4.0.0
[3.0.0]: https://github.com/SufiyanAasim/dengue-ews/compare/v2.0.0...v3.0.0
[2.0.0]: https://github.com/SufiyanAasim/dengue-ews/compare/v1.0.0...v2.0.0
[1.0.0]: https://github.com/SufiyanAasim/dengue-ews/releases/tag/v1.0.0
