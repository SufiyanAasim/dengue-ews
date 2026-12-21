# Threshold, Peak & Burden Analyzers (`model/analysis.py`)

All three analyzers use strictly our own from-scratch numerical engines (`golden_section_search`, `newton_raphson`, `bisection`, `trapezoid`, `simpson_composite`, and `rk4_step_trace`). Full traces are saved in [analysis_traces.json](../../data/processed/analysis_traces.json).

---

## 1. Critical Temperature Thresholds (`analyze_thresholds`, M5, D7)

### Formulation
1. Locate the thermal optimum $T_{\text{opt}}$ maximizing $R_0^2(T)$ on $[17.05, 35.83]^\circ\text{C}$ via `golden_section_search`.
2. If $\max R_0^2(T) \le 1$, return `status = "no_sustained_transmission"`.
3. Otherwise solve $g(T) = R_0^2(T) - 1 = 0$ on $[T_{\min}, T_{\text{opt}}]$ (lower root $T_{\text{low}}$) and $[T_{\text{opt}}, T_{\max}]$ (upper root $T_{\text{high}}$) using **Newton–Raphson** with analytic $g'(T) = \frac{d(R_0^2)}{dT}$ and compare against **Bisection**.

> **Important:** Critical temperatures $T_{\text{low}}, T_{\text{high}}$ depend directly on the calibrated transmission scale $\beta_0$.

### Showcase results (origin `2013-08-26`, $\hat{\beta}_0 = 0.31818$, $\text{tol} = 10^{-8}$)
- **Thermal Optimum:** $T_{\text{opt}} = 30.5459^\circ\text{C}$, $\max R_0^2 = 1.7095$
- **Sustained Transmission Window:** $[26.7643^\circ\text{C},\; 33.5521^\circ\text{C}]$ (`9 / 12` forecast weeks within the window)

| Root | Method | Iterations | Root ($^\circ\text{C}$) | Residual progression ($|g(T_k)|$) |
| :--- | :--- | ---: | ---: | :--- |
| Lower | Newton–Raphson | **5** | `26.764254` | `6.68e-1`, `3.19e-1`, `1.70e-2`, `1.79e-5`, `1.67e-11` |
| Lower | Bisection | **24** | `26.764254` | `6.68e-1`, `1.10e-1`, `3.29e-1`, `1.16e-1`, `3.72e-3`, `5.33e-2`, ... |
| Upper | Newton–Raphson | **4** | `33.552069` | `1.53e-1`, `6.73e-3`, `8.39e-6`, `1.33e-11` |
| Upper | Bisection | **23** | `33.552068` | `1.53e-1`, `4.32e-1`, `1.31e-1`, `1.49e-2`, `5.73e-2`, `2.10e-2`, ... |

--- | :--- | ---: | ---: | :--- |
| Lower | Newton–Raphson | **4** | `23.851222` | `5.28e-2`, `4.30e-4`, `2.52e-8`, `2.90e-9` |
| Lower | Bisection | **31** | `23.851222` | `5.28e-2`, `3.32`, `1.63`, `7.91e-1`, `3.69e-1`, `1.58e-1`, ... |
| Upper | Newton–Raphson | **5** | `35.030227` | `1.84`, `1.76e-1`, `4.19e-3`, `2.11e-6`, `4.70e-9` |
| Upper | Bisection | **29** | `35.030227` | `1.84`, `5.22e-1`, `1.38e-1`, `1.92e-1`, `2.67e-2`, `5.58e-2`, ... |

---

## 2. Outbreak Peak Detection (`detect_peaks`, M6, D2)

### Formulation
- **Arbitrary-time state:** `state_at_time(t)` takes one extra `rk4_step_trace` from the nearest earlier solver grid point.
- **Primary peak (`D2`):** Root of $\frac{d(\text{incidence})}{dt} = 0$, where $\text{incidence}(t) = \beta_h(t)\,s(t)\,y(t)$:
  $$\frac{d(\text{incidence})}{dt} = \frac{d\beta_h}{dt}\,s\,y + \beta_h\,\frac{ds}{dt}\,y + \beta_h\,s\,\frac{dy}{dt}$$
  Because `WeatherForcing` is piecewise-linear between weekly knots, $\frac{dT}{dt}$ is constant on each open interval $(k, k+1)$ and has a **kink** at integer knots $t = k$. The scanner bisects smooth sign changes inside each $(k, k+1)$ and explicitly checks for sign flips across knots (`at_knot = True`).
- **Secondary peak:** Root of $\frac{dI}{dt} = \beta_h s y - \gamma i = 0$.
- **Edge cases:** Returns `"peak_beyond_horizon"`, `"already_past_peak"`, or all peaks when multiple local maxima exist.

### Showcase results (12-week hindcast from `2013-08-26` with observed weather)
- **Primary Incidence Peak:** week **`8.0`** after the origin, **`977.19`** reported cases/week (`status = "peak_found"`). The sign change of $\frac{d(\text{incidence})}{dt}$ happens across a weekly temperature knot.
- **Secondary Prevalence Peak:** week **`8.157`**.
- **Reality check:** the observed 2013 peak was **2,184** cases in the week of 2013-09-16, 3 weeks after the origin. The model peaks too late and too low, because the recent window had not yet seen the steepest growth.

---

## 3. Burden & Capacity Duration (`estimate_burden`, M7, D10)

### Formulation
- Integrates weekly reported incidence rate $\hat{\kappa}\,\beta_h(t)\,s(t)\,y(t)$ using both `trapezoid` and `simpson_composite` (1/3 on even prefix + 3/8 on last 3 intervals when odd), compared against the ODE cumulative-incidence state $\hat{\kappa}\bigl(C(t_{\text{end}}) - C(t_0)\bigr)$.
- Counts discrete weekly samples above `capacity` (reported cases/week) and refines fractional duration by bisecting $\hat{\kappa}\,\text{incidence}(t) - \text{capacity} = 0$ at each crossing.

### Showcase results (`capacity = 500` cases/week, `12` weekly intervals = even)
- **ODE Cumulative State:** `8,579.86` cases
- **Trapezoid:** `8,569.59` cases (diff `-10.27`)
- **Simpson Composite:** `8,541.33` cases (diff `-38.53`; weekly knots are $C^0$ piecewise-linear, so cubic panels do not gain $O(h^4)$ across kinks)
- **Weeks Above Capacity:** `9` discrete weeks; **`9.462`** refined fractional weeks.
- **Observed total over the same 12 weeks:** `14,929` cases, so the hindcast under-estimates the burden by about 43%.
