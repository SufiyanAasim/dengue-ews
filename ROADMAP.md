# Roadmap

Planned work, roughly in priority order. Dates are targets, not promises.

## Released

| Version | Name | What it delivered |
| --- | --- | --- |
| [v4.0.0](docs/releases/v4.0.0.md) | **Painkiller** | Current provincial data, forecasts and outbreak warnings |
| [v3.0.0](docs/releases/v3.0.0.md) | **Antibiotic** | Dashboard redesigned around the situation, predictions and warnings |
| [v2.0.0](docs/releases/v2.0.0.md) | **Tablet** | Live deployment on Render and Vercel |
| [v1.0.0](docs/releases/v1.0.0.md) | **Syrup** | Model, numerical methods, back-test, API and first dashboard |

## Next: data

- Obtain weekly counts for Karachi for at least three seasons, for example from the Sindh Health
  Department, and add the city as a region with its own forecast.
- Obtain the missing weeks for Punjab from the provincial health department.
- Replace the satellite rainfall with station data where it exists.

## Next: model

- Choose the calibration settings with nested cross-validation over more seasons; out of sample
  the current model only matches persistence.
- Test weather again in the provincial forecast when two more seasons are available.
- Score the tested blends again on weeks after 22 November 2026, and use one only if it passes there.
- Give calibrated prediction intervals instead of the range of past errors.

## Next: product

- Downloadable situation report for a selected week.
- Urdu translation of the main pages.
- Accessibility audit (WCAG 2.2 AA).

## Not planned

- Clinical decision support or individual risk scores.
