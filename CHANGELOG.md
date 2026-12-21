# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/spec/v2.0.0.html). Release highlights live in
[docs/releases](docs/releases/).

## [Unreleased]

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
- Deployment: `Dockerfile`, `docker-compose.yml`, Render Blueprint (`render.yaml`) and
  `frontend/vercel.json`.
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

[Unreleased]: https://github.com/OWNER/REPOSITORY/compare/v1.0.0...HEAD
[1.0.0]: https://github.com/OWNER/REPOSITORY/releases/tag/v1.0.0
