# 2. Mathematical Model & Numerical Methods

All numerical values below match [docs/results.json](../results.json).

## 2.1 Host–Vector SIR/SI Epidemic Model (D5, D13)
With solver clock $t$ in weeks (all per-day literature rates multiplied by $7$ in [units.py](../../src/dengue_ews/model/units.py)), human fractions $(s, i, r)$ with $s + i + r = 1$, infected mosquito fraction $y$, and cumulative incidence $C$:
$$\frac{ds}{dt} = -\beta_h(t) s y, \quad \frac{di}{dt} = \beta_h(t) s y - \gamma i, \quad \frac{dr}{dt} = \gamma i, \quad \frac{dy}{dt} = \beta_v(t)(1 - y)i - \mu(t)y, \quad \frac{dC}{dt} = \beta_h(t) s y$$
where $\beta_h(t) = \beta_0 a(T) b(T) M_R(R_{\text{lag}}) M_H(H)$ and $\beta_v(t) = a(T) c(T) e^{-\mu(T)\tau(T)}$. The rainfall and humidity multipliers $M_R, M_H$ equal $1$ by default because the ablation in D6 showed both make forecasts worse.
By the Next-Generation Matrix at the disease-free equilibrium $(s, i, r, y) = (1, 0, 0, 0)$:
$$F = \begin{pmatrix} 0 & \beta_h \\ \beta_v & 0 \end{pmatrix}, \quad V = \begin{pmatrix} \gamma & 0 \\ 0 & \mu \end{pmatrix} \implies K = FV^{-1}, \quad R_0^2(T) = \frac{\beta_h(T)\beta_v(T)}{\gamma \mu(T)}.$$

## 2.1.1 Forecast calibration (D16)
Near $s = 1$ the infected subsystem is linear, $\frac{d}{dt}(i, y)^\top = J(i, y)^\top$ with $J = \begin{pmatrix} -\gamma & \beta_h \\ \beta_v & -\mu \end{pmatrix}$. Its dominant eigenvalue
$$\lambda = \tfrac{1}{2}\left(-(\gamma + \mu) + \sqrt{(\gamma - \mu)^2 + 4\beta_h\beta_v}\right)$$
has eigenvector $y/i = \beta_v / (\lambda + \mu)$. At every forecast origin the model starts on this eigenvector with a tiny seed ($10^{-12}$, so $s$ stays $\approx 1$), runs over the last $W = 8$ weeks, and $\log\beta_0$ minimises
$$E(\beta_0) = \frac{\sum_w 0.4^{\,a_w}\,(\hat\kappa Q_w - y_w)^2}{\sum_w 0.4^{\,a_w} y_w^2} + 0.03\,(\log\beta_0 - \log\beta_{\text{ref}})^2,\qquad \hat\kappa = \frac{\sum_w 0.4^{\,a_w} Q_w y_w}{\sum_w 0.4^{\,a_w} Q_w^2},$$
where $a_w$ is the age of week $w$ in weeks and $\beta_{\text{ref}}$ gives $R_0^2(28^\circ\text{C}) = 0.4$. Golden Section Search runs on $\log\beta_0 \in [\log\beta_{\text{ref}} - 1.2,\ \log\beta_{\text{ref}} + 1.2]$. In the linear regime only $\kappa$ times the seed is identified, so no reporting fraction is reported.

## 2.2 Numerical Methods Walkthrough

### 1. Linear & Newton Divided-Difference Interpolation (Labs 6–7, D8)
- **Derivation & Error:** $P_n(x) = f[x_0] + \sum_{k=1}^n f[x_0,\dots,x_k]\prod_{j=0}^{k-1}(x-x_j)$, error $\frac{f^{(n+1)}(\xi)}{(n+1)!}\prod(x-x_j)$. Degree is capped at $\le 3$ on local windows to prevent Runge oscillation.
- **Implementation:** [interpolation.py](../../src/dengue_ews/numerics/interpolation.py) (`linear_interpolate`, `newton_divided_difference`, `fill_gaps_windowed`).

### 2. Euler & Classical RK4 ODE Solvers (Labs 11–12, D9)
- **Derivation & Error:** Euler $y_{n+1} = y_n + h f(t_n, y_n)$ has global error $\mathcal{O}(h)$; RK4 averages 4 slopes with global error $\mathcal{O}(h^4)$.
- **Implementation:** [ode.py](../../src/dengue_ews/numerics/ode.py) (`euler_solve`, `rk4_solve`).
- **Worked Result:** Against RK4 reference at $h = 0.00390625$ (`1/256` weeks), observed convergence orders are `0.8931` (Euler) and `3.2555` (RK4) in the super-threshold regime, and `1.2288` (Euler) and `4.3062` (RK4) in the sub-threshold regime.

### 3. Golden Section Search (Lab 13, D3, D7)
- **Derivation & Error:** Reusing one interior point per step requires $\phi^2 + \phi - 1 = 0 \implies \phi = \frac{\sqrt{5}-1}{2}$, shrinking bracket width by $\phi \approx 0.618$ per evaluation.
- **Implementation:** [optimize.py](../../src/dengue_ews/numerics/optimize.py) (`golden_section_search`, `unimodality_scan`).
- **Worked Result:** At the latest data week (`calibration_train_end = 2017-11-20`) calibration converged in `21` iterations (`48` evaluations including the coarse scan) to `beta0 = 0.047355`. For the showcase origin `2013-08-26` (`showcase_beta0 = 0.318184`) Golden Section also located the thermal optimum `t_opt_c = 30.5459` °C (`max_r0_squared = 1.7095`).

### 4. Newton-Raphson Root Finding (Lab 5, D7)
- **Derivation & Error:** $T_{k+1} = T_k - \frac{f(T_k)}{f'(T_k)}$ from first-order Taylor expansion, quadratic convergence $\mathcal{O}(e_k^2)$.
- **Implementation:** [roots.py](../../src/dengue_ews/numerics/roots.py) (`newton_raphson`).
- **Worked Result:** On $R_0^2(T) - 1 = 0$ with the showcase $\beta_0$, Newton-Raphson found `t_low_c = 26.7643` °C in `5` iterations (vs. `24` for Bisection) and `t_high_c = 33.5521` °C in `4` iterations (vs. `23` for Bisection).

### 5. Bisection Method (Lab 4, D2)
- **Derivation & Error:** Guaranteed by the Intermediate Value Theorem when $f(a)f(b) < 0$; error $|m_k - t^*| \le \frac{b-a}{2^{k+1}}$.
- **Implementation:** [roots.py](../../src/dengue_ews/numerics/roots.py) (`bisection`), [analysis.py](../../src/dengue_ews/model/analysis.py) (`detect_peaks`).
- **Worked Result:** In the 12-week hindcast from `2013-08-26` (observed weather), the incidence peak is at `primary_peak_week = 8.0` weeks after the origin with `primary_peak_cases = 977.19` (prevalence peak at `prevalence_peak_week = 8.157`). The peak sits on a weekly temperature knot, where $d(\text{incidence})/dt$ changes sign through a kink. The real 2013 peak came 3 weeks after this origin with 2184 cases, so the model peaks too late and too low.

### 6. Trapezoidal & Composite Simpson 1/3 + 3/8 Integration (Labs 9–10, D10)
- **Derivation & Error:** Trapezoid ($\mathcal{O}(h^2)$) and Simpson 1/3 ($\mathcal{O}(h^4)$) with Simpson 3/8 ($\mathcal{O}(h^4)$) on the last 3 intervals when interval count is odd.
- **Implementation:** [integration.py](../../src/dengue_ews/numerics/integration.py) (`trapezoid`, `simpson_composite`).
- **Worked Result:** Over the same hindcast, total burden `total_cases_trapezoid = 8569.59` and `total_cases_simpson = 8541.33`, cross-checked against ODE cumulative incidence `total_cases_ode_cumulative = 8579.86`, with `discrete_weeks_above_capacity = 9` (`refined_weeks_above_capacity = 9.462` weeks at `capacity_per_week = 500.0`).

### 7. Numerical Error Analysis (Lab 2, D11)
- **Implementation:** [errors.py](../../src/dengue_ews/numerics/errors.py) (`mae`, `rmse`, `relative_error` with `actual >= 5` policy, `observed_order`).
