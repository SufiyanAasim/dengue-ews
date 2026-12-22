# Provincial forecast and outbreak warnings

How the forecasts on the Overview, Predictions, Risk Map and Early Warnings pages are made.
Measured results are in the [evaluation report](regional-evaluation.md), the data in the
[research report](../architecture/data-research.md).

## What is forecast

Suspected dengue cases per week, 1 to 12 weeks ahead. Sindh, Khyber Pakhtunkhwa, Balochistan and
Islamabad have reported every week since 29 May 2023.

| Area | What is shown | Reason |
| :--- | :--- | :--- |
| Sindh, Khyber Pakhtunkhwa, Balochistan | Forecast, level and warnings | Complete series with enough cases to test the model |
| Islamabad | The same, marked as a **trial** | 146 of 182 weeks had no case. Expecting no cases at all was closer than the forecast in the back-test |
| Punjab | The counts of the same weeks in its last full season (2024–25), without level, warning or forecast | 50 of 182 weeks reported, none since the week of 31 March 2025 |
| Karachi and other districts | No | District figures exist in few weeks (11 for Karachi). The observed counts are shown on the Risk Map; nothing is estimated from the provincial total |

## Method

Let $y_t = \log(1 + \text{cases}_t)$. For every province and every number of weeks ahead $h$, a
separate ridge regression predicts the growth $y_{t+h} - y_t$ from nine inputs:

| Input | Why |
| :--- | :--- |
| $y_t$ | High levels tend to fall, low levels to rise |
| $y_t - y_{t-1}$, $y_t - y_{t-2}$, $y_t - y_{t-4}$ | Recent growth |
| $y_t$ minus its mean over the last nine weeks | Where the current week stands in the recent past |
| Change of $\sin$ and $\cos$ of the time of year (yearly and half-yearly) from week $t$ to $t+h$ | The usual course of the season |

The inputs are standardised and the coefficients solve the normal equations
$(X^\top X + 0.1\,n I)\,b = X^\top z$ by
[Gaussian elimination with partial pivoting](../../src/dengue_ews/numerics/linear.py), written
for this project. The forecast growth is limited to a factor of $e^{3}$, about 20.

At every week only data up to that week is used, both for the coefficients and for the levels.

### Changes that were tried

Forecasts have been too low in outbreaks. Six variants were compared with the model: blends with
the same week last year and corrections by the median past error. The rules were fixed first and
only weeks before 24 November 2025 decided. None passed, so the model stayed as it was. The learned
blend did better in the test season, which could not count, because that season had been seen
already. Weeks from 23 November 2026 on are the blind test for all of them. Figures: evaluation
report, *Changes that were tested*.

### Range

For a horizon $h$ the range runs from the 10th to the 90th percentile of the errors that earlier
forecasts made $h$ weeks ahead, added to the forecast on the log scale. Only errors already known
at the time count, and at least 20 are needed. It is a measured spread, not a probability
derived from a model. How often it held is in the evaluation report.

### Models that were compared

| Candidate | Result |
| :--- | :--- |
| Seasonal growth regression | **Used** |
| The same with temperature, rainfall and humidity of 3 to 6 weeks before the target week | No gain over the three provinces together, so left out |
| Same week last year | Worse overall. Better for Khyber Pakhtunkhwa beyond four weeks |
| No change | The reference for skill |
| Host–vector model of this project | Less accurate on the same weeks |

The numerical methods of the host–vector model stay in use for the national study, the critical
temperatures, the temperature suitability on the Weather page and the scenarios. A scenario is a
simulation; it is never shown as a forecast.

## Risk levels

A province is compared with its own weekly counts from May 2023 up to the start week.

| Level | Rule |
| :--- | :--- |
| Normal | Below the 75th percentile |
| Elevated | At or above the 75th percentile |
| High | At or above the 90th percentile |
| Critical | At or above the 97.5th percentile |

A level also needs at least 5, 10 or 20 cases a week. This only matters for Islamabad, where the 90th
percentile is 2.

The 75th percentile is the usual upper line of an endemic channel, a common way to mark unusual
weeks in dengue surveillance ([study of dengue outbreak definitions](https://pmc.ncbi.nlm.nih.gov/articles/PMC4429239/)).
The two higher levels are this project's choice. No official Pakistani limits were found.

The levels are relative. They say that a week is unusual for that province, not how severe the
disease is or how full the hospitals are.

## Warnings

| Signal | Rule, for the next four weeks |
| :--- | :--- |
| Warning | The expected number of cases reaches the High limit |
| Alert | The expected number stays below it, but the chance of reaching it is at least 50% |
| Watch | Only the upper end of the range reaches it |
| No warning | None of these |

**The chance** is counted, not modelled. Every earlier forecast has a set of four errors, one for
each of the next four weeks. Each set is added to the current forecast; the chance is the share of
sets that lift at least one week to High. Only forecasts whose four weeks had passed are used, and
at least 20 are needed.

**Why 50%.** Of 30, 40 and 50%, only 50% had at least half of its signals right in weeks that were
not yet High. On the earlier weeks it caught 7 of 8 such weeks before a High week, the warning alone
3. In the test season it was 11 against 4 of 17. The choice rests on 14 signals, so it is rough.

- **Outbreak timing**: the first week in which the expected cases reach the High limit.
- **Peak week**: given only when the forecast rises to at least 1.2 times the current level and
  turns down again within the 12 weeks.
- **Direction**: increasing or decreasing when the mean of the next four weeks differs from the
  current week by a factor of 1.2 or more, otherwise stable.

Every warning is written out as what changed, where, what is expected, when, why, how reliable
such signals were, and what to consider. The preparedness lines are general suggestions. They
are not medical or official advice.

## Run it

```bash
curl -X POST http://localhost:8000/api/v1/regional/forecast \
  -H "Content-Type: application/json" \
  -d '{"region": "sindh", "horizon_weeks": 8}'
```

| Command | Purpose |
| :--- | :--- |
| `python scripts/refresh_data.py` | Look for new bulletins, rebuild the data, repeat the back-test |
| `python -m dengue_ews.cli load-data` | Load the result into the database |
| `python -m dengue_ews.cli evaluate-regional` | Repeat only the back-test |

Code: [`forecast/regional.py`](../../src/dengue_ews/forecast/regional.py) (forecast, levels,
warnings), [`forecast/regional_backtest.py`](../../src/dengue_ews/forecast/regional_backtest.py)
(evaluation), [`api/regional_routes.py`](../../src/dengue_ews/api/regional_routes.py) (API).

## Limits

- Suspected cases, not confirmed infections. A change in reporting looks like a change in disease.
- Four seasons of data. A year unlike all of them will be forecast badly.
- Forecasts have been too low in outbreak weeks. Read the upper end of the range.
- A full warning often comes only when cases are already high. An alert comes earlier but is wrong
  more often, and it caught few of the outbreak weeks in Balochistan. A watch misses little but is
  often a false alarm.
- Bulletins appear some weeks late, so part of the forecast period has always passed.
