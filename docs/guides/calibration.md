# Model calibration and identifiability

## 1. Objective and method (`model/calibration.py`, D3, D16)

For a candidate transmission scale $\beta_0$ the host–vector ODE system is integrated with
`rk4_solve` ($h = 0.25$ weeks) and simulated weekly incidence is

$$Q_w(\beta_0) = C(w + 1) - C(w).$$

Reported cases are modelled as $\hat{y}_w = \kappa\,Q_w(\beta_0)$. For each $\beta_0$ the scale
$\kappa$ has a closed-form weighted least-squares solution over the non-interpolated weeks
$\mathcal{W}_{\text{obs}}$:

$$\hat{\kappa}(\beta_0) = \max\!\left(0,\; \frac{\sum_{w} \omega_w\, Q_w\, y_w}{\sum_{w} \omega_w\, Q_w^2}\right).$$

Interpolated case weeks never enter the fit.

### Forecast calibration (default)

The forecaster fits only the **last 8 weeks** before the origin:

- **Start state.** The run starts on the dominant eigenvector of the linearised infected
  subsystem at the first week's temperature, $y/i = \beta_v/(\lambda + \mu)$, with a seed of
  $10^{-12}$. The model then stays in its linear regime ($s \approx 1$).
- **Weights.** $\omega_w = 0.4^{\,\text{age}_w}$, so the most recent week counts most.
- **Objective.** Normalised weighted error plus a ridge penalty that keeps $\beta_0$ defined
  when the window holds few cases:

  $$E(\beta_0) = \frac{\sum \omega_w(\hat\kappa Q_w - y_w)^2}{\sum \omega_w y_w^2}
  + 0.03\,(\ln\beta_0 - \ln\beta_{\text{ref}})^2,$$

  where $\beta_{\text{ref}}$ gives $R_0^2(28^\circ\text{C}) = 0.4$.
- **Search.** A coarse `unimodality_scan` (25 points) then **Golden Section Search** on
  $\ln\beta_0 \in [\ln\beta_{\text{ref}} - 1.2,\ \ln\beta_{\text{ref}} + 1.2]$
  (`tol = 1e-4`). Each iteration `(a, b, c, d, error_c, error_d)` is stored in
  `calibration_trace`.

Because the model is linear in the seed, only the product $\kappa \times$ seed is identified, so
no reporting fraction $\rho = \kappa / N_h$ is reported in this mode.

### Original whole-history fit (kept for comparison)

`calibrate_beta0(..., window_weeks=None)` simulates the whole history from a $10^{-6}$ seed with
uniform weights and no prior. It was the original design and was replaced because:

- trained to 2013-12-30 it reaches $\beta_0 = 0.934$ but leaves only $s = 0.06$ of the population
  susceptible, so later outbreaks (2014, 2017) become impossible;
- trained to 2017-11-20 it needs $\rho = 2.48$, i.e. more reported cases than people
  (`physically_inconsistent = True`).

---

## 2. Calibration at the latest data week (`2017-11-20`)

- **Window:** 2017-09-25 to 2017-11-20 (8 observed weeks).
- **Coarse scan:** unimodal; the full $\ln\beta_0$ bracket is kept.
- **Result:** $\hat{\beta}_0 = 0.04736$ ($\ln\hat{\beta}_0 = -3.0501$), training
  RMSE `570.39` cases/week, `21` Golden Section iterations, `48` objective evaluations.

![Objective profile, fit vs observed, and Golden Section trace](../images/calibration_diagnostics.png)

---

## 3. Identifiability and sensitivity

The objective stays within 5% of its minimum for $\beta_0 \in [0.0339, 0.0642]$, a width of
`0.64` in $\ln\beta_0$. Re-fitting with perturbed settings at the same origin:

| Scenario | $\hat{\beta}_0$ | Training RMSE |
| :--- | ---: | ---: |
| `baseline` (8 weeks, decay 0.4, prior weight 0.03, $h = 0.25$) | `0.04736` | `570.39` |
| `window_6w` | `0.05196` | `631.76` |
| `window_10w` | `0.04889` | `634.59` |
| `decay_0.6` | `0.05117` | `318.53` |
| `decay_1.0` | `0.06906` | `260.33` |
| `prior_weight_0.01` | `0.02887` | `484.68` |
| `prior_weight_0.1` | `0.06950` | `669.02` |
| `step_h_0.5` | `0.04736` | `570.39` |
| `step_h_0.125` | `0.04736` | `570.39` |

### What is and is not identified

- **Step size:** $\beta_0$ does not depend on the RK4 step for $h \in [0.125, 0.5]$.
- **Settings:** $\beta_0$ moves within a factor of about 2 across window, decay and prior
  settings. A smaller training RMSE (decay 1.0) does not mean better forecasts: the back-test
  chose decay 0.4 because it weights the newest weeks, which matter most for the next ones.
- **Not identified:** the reporting fraction $\rho$, $N_h$ and the seed only enter through
  $\kappa \times \text{seed}$.
- **Search bound:** at outbreak onsets the fit often reaches the upper bound
  ($R_0^2(28^\circ\text{C}) \approx 1.33$; 15 of 82 back-test origins). Widening the range made
  back-test skill much worse (mean skill vs persistence fell from +0.12 to −0.16 at ±1.6 and to
  −2.4 at ±2.0), so the bound acts as needed regularisation.

Regenerate this page's numbers with `python scripts/run_calibration.py`.
