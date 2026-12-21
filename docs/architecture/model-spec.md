# Host–Vector Dengue Epidemic Model Specification

## 1. State Variables & Governing ODEs (Time in Weeks, D5, D13)

The system models human hosts as **SIR** fractions ($s + i + r = 1$) and adult female *Aedes aegypti* mosquitoes as **SI** fractions ($y$ = infected mosquito fraction, $1 - y$ = susceptible fraction, assuming a constant effective vector-to-host ratio absorbed into $\beta_0$), plus an auxiliary cumulative incidence state $C(t)$ for quadrature cross-checking (`D10`):

$$\begin{aligned}
\frac{ds}{dt} &= -\beta_h(t)\,s\,y \\
\frac{di}{dt} &= \beta_h(t)\,s\,y - \gamma\,i \\
\frac{dr}{dt} &= \gamma\,i \\
\frac{dy}{dt} &= \beta_v(t)\,(1 - y)\,i - \mu(t)\,y \\
\frac{dC}{dt} &= \beta_h(t)\,s\,y
\end{aligned}$$

### Transmission & Environmental Forcing Terms
- **Mosquito-to-human transmission rate ($\text{week}^{-1}$):**
  $$\beta_h(t) = \beta_0\,a(T(t))\,b(T(t))\,M\bigl(R_{\text{lag}}(t)\bigr)$$
  where $\beta_0$ is the single fitted transmission scale (`D3`, absorbing vector-to-host density), $a(T)$ is the biting rate ($\text{week}^{-1}$), $b(T)$ is the probability an infectious mosquito transmits DENV per bite, and $M(R_{\text{lag}})$ is the lagged saturating rainfall multiplier (`D6`).
- **Human-to-mosquito effective transmission rate ($\text{week}^{-1}$):**
  $$\beta_v(t) = a(T(t))\,c(T(t))\,\exp\bigl(-\mu(T(t))\,\tau(T(t))\bigr)$$
  where $c(T)$ is the probability a mosquito acquires infection from a viremic human, $\tau(T) = 1 / \text{PDR}(T)$ is the extrinsic incubation period (weeks), $\mu(T) = 1 / \text{lf}(T)$ is the adult mosquito mortality rate ($\text{week}^{-1}$), and $\exp(-\mu\tau)$ is the probability a newly infected mosquito survives the extrinsic incubation period (`D5`).
- **Saturating rainfall multiplier (`D6`):**
  $$M(R_{\text{lag}}) = 1 + \kappa_r\,\frac{R_{\text{lag}}}{R_{\text{lag}} + R_{\text{half}}}, \qquad \kappa_r = 0 \text{ (default OFF)}$$
- **Conservation:** $\frac{d}{dt}(s + i + r) = -\beta_h s y + (\beta_h s y - \gamma i) + \gamma i = 0$.

---

## 2. Next-Generation Matrix Derivation of $R_0(T)$

Linearizing the infected subsystem $(i, y)$ around the disease-free equilibrium $(s^*, i^*, r^*, y^*) = (1, 0, 0, 0)$ at constant temperature $T$ (with $M(R) = 1$):

$$\mathbf{J}_{\text{inf}} = \begin{pmatrix} -\gamma & \beta_h \\ \beta_v & -\mu \end{pmatrix} = \mathbf{F} - \mathbf{V}, \qquad
\mathbf{F} = \begin{pmatrix} 0 & \beta_h \\ \beta_v & 0 \end{pmatrix}, \qquad
\mathbf{V} = \begin{pmatrix} \gamma & 0 \\ 0 & \mu \end{pmatrix}$$

The Next-Generation Matrix is:
$$\mathbf{K} = \mathbf{F}\mathbf{V}^{-1} = \begin{pmatrix} 0 & \beta_h/\mu \\ \beta_v/\gamma & 0 \end{pmatrix}$$

Its eigenvalues satisfy $\lambda^2 - \frac{\beta_h \beta_v}{\gamma \mu} = 0$, giving the spectral radius (basic reproduction number):
$$R_0(T) = \rho(\mathbf{K}) = \sqrt{\frac{\beta_h(T)\,\beta_v(T)}{\gamma\,\mu(T)}} \quad \Longrightarrow \quad R_0^2(T) = \frac{\beta_h(T)\,\beta_v(T)}{\gamma\,\mu(T)}$$

Furthermore, $\det(\mathbf{J}_{\text{inf}}) = \gamma\mu - \beta_h\beta_v = \gamma\mu\bigl(1 - R_0^2\bigr)$ and $\text{tr}(\mathbf{J}_{\text{inf}}) = -(\gamma + \mu) < 0$, so the disease-free Jacobian has a positive dominant eigenvalue **if and only if** $R_0^2(T) > 1$.

---

## 3. Thermal Trait Functions (Mordecai et al., 2017)

From *Mordecai et al. (2017), PLOS Neglected Tropical Diseases, S2 Text Table B* (DOI: `10.1371/journal.pntd.0005568`):
- **Brière curve** (for $T_0 < T < T_m$, else $0$):
  $$B(T) = c\,T\,(T - T_0)\sqrt{T_m - T}, \qquad B'(T) = c\left[(2T - T_0)\sqrt{T_m - T} - \frac{T(T - T_0)}{2\sqrt{T_m - T}}\right]$$
- **Quadratic curve** (for $T_0 < T < T_m$, else $0$, $c < 0$):
  $$Q(T) = c\,(T - T_0)(T - T_m), \qquad Q'(T) = c\,(2T - T_0 - T_m)$$

---

## 4. Parameter Table (Matches `src/dengue_ews/model/params.yaml`)

| Symbol | Meaning | Units | Value | Source / DOI | Fixed / Fitted | Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| $N_h$ | Pakistan population | persons | `241,499,431` | PBS 7th Census 2023 | Fixed | Verified |
| $i_0$ | Initial infected fraction | dimensionless | `1e-6` | Standard small seed | Fixed | `proxy` |
| $\gamma_{\text{day}}$ | Human recovery rate | $\text{day}^{-1}$ | `0.2` ($1/5\text{ d}$) | WHO / Gubler / Nishiura | Fixed | Verified |
| $a(T)$ | *Ae. aegypti* biting rate | $\text{day}^{-1}$ | Brière: $c=2.02\times10^{-4}, T_0=13.35, T_m=40.08$ | DOI:`10.1371/journal.pntd.0005568` | Fixed | Verified |
| $b(T)$ | Vector-to-host transmission prob. | dimensionless | Brière: $c=8.49\times10^{-4}, T_0=17.05, T_m=35.83$ | DOI:`10.1371/journal.pntd.0005568` | Fixed | Verified |
| $c(T)$ | Host-to-vector infection prob. | dimensionless | Brière: $c=4.91\times10^{-4}, T_0=12.22, T_m=37.46$ | DOI:`10.1371/journal.pntd.0005568` | Fixed | Verified |
| $\text{PDR}(T)$ | Extrinsic incubation rate ($1/\tau$) | $\text{day}^{-1}$ | Brière: $c=6.65\times10^{-5}, T_0=10.68, T_m=45.90$ | DOI:`10.1371/journal.pntd.0005568` | Fixed | Verified |
| $\text{lf}(T)$ | Adult mosquito lifespan ($1/\mu$) | days | Quad: $c=-0.148, T_0=9.16, T_m=37.73$ | DOI:`10.1371/journal.pntd.0005568` | Fixed | Verified |
| $\kappa_r$ | Rainfall multiplier amplitude | dimensionless | `0.0` (OFF default) | Decision `D6` | Fixed | Verified |
| $R_{\text{half}}$ | Rainfall half-saturation | mm/week | `25.0` | Comparable semi-arid scale | Fixed | `proxy` |
| $\text{lag}_R$ | Rainfall lag | weeks | `2` | Breeding-to-adult lag | Fixed | `proxy` |
| $\beta_0$ | Transmission scale | dimensionless | `1.0` (nominal) | Fitted via Golden Section (`D3`) | Fitted | Pending |

---

## 5. Equation-to-Function Traceability Table

| Documented Equation / Quantity | Module & Function |
| :--- | :--- |
| Per-day $\to$ per-week conversion ($\times 7$) | `model.units.per_day_to_per_week`, `days_to_weeks` |
| $B(T), B'(T)$ and $Q(T), Q'(T)$ | `model.traits.briere_and_deriv`, `quadratic_and_deriv` |
| $a(T), b(T), c(T), \tau(T), \mu(T)$ | `model.traits.biting_rate_a`, `transmission_prob_b`, `infection_prob_c`, `extrinsic_incubation_tau`, `mosquito_mortality_mu` |
| $M(R_{\text{lag}})$ | `model.traits.rainfall_multiplier` |
| $R_0^2(T)$ and $d(R_0^2)/dT$ | `model.traits.r0_squared` |
| $T(t)$ and $R_{\text{lag}}(t)$ | `model.forcing.WeatherForcing.temperature`, `lagged_rainfall` |
| $\beta_h(t), \beta_v(t), \mu(t)$ | `model.rhs.transmission_rates` |
| $ds/dt, di/dt, dr/dt, dy/dt, dC/dt$ | `model.rhs.rhs` |

---

## 6. Model Scope & Limitations

What this model intentionally **leaves out** (`D5` and Scientific Note):
- **Serotype-specific immunity & cross-protection** (DENV-1–4 are aggregated into a single pathogen).
- **Human intrinsic incubation compartment ($E_h$)** (only infectious viremia $i$ is tracked; mosquito EIP is represented via survival factor $\exp(-\mu\tau)$).
- **Age structure, spatial heterogeneity, and case importation** (single well-mixed population).
- **Negligible susceptible depletion:** In a population of $241.5\text{M}$ (or Karachi ~15–20M), reported cases are a tiny fraction of $N_h$, so $s(t) \approx 1$ throughout a season and epidemic peaks are driven primarily by **weather forcing** rather than herd immunity.
