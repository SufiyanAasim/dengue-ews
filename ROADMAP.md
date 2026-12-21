# Roadmap

Planned work, roughly in priority order. Dates are targets, not promises.

## v1.1 — data

- Add district-level series for Karachi and Sindh as more weekly seasons become public, and
  re-evaluate whether a city-level model beats the national proxy (decision D1).
- Automate the NASA POWER update so the climatology includes the newest year.

## v1.2 — model

- Calibrate the window length, decay and prior weight with nested cross-validation across more
  seasons; the current out-of-sample check only matches persistence.
- Add an extrinsic-incubation delay compartment and compare it with the current analytic
  survival term.
- Probabilistic forecasts (ensemble over the $\beta_0$ profile) to replace empirical error ranges.

## v1.3 — product

- Downloadable PDF situation report for a selected week.
- Urdu translation of the planner pages.
- Accessibility audit (WCAG 2.2 AA).

## Not planned

- Clinical decision support or individual risk scores.
