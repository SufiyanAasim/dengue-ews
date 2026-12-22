# Viva Preparation: 42 Questions & Model Answers

All numerical values cited below come from `docs/results.json`.

## A. Data, Decisions D1–D15 & Epidemiological Assumptions

1. **Why does the study use Pakistan national weekly data instead of Karachi-only data?**
   Per Decision **D1**, we require at least 3 distinct outbreak seasons of real weekly data. Public Karachi (`Admin2`) and Sindh (`Admin1`) weekly archives span fewer than 3 seasons, so the fallback rule selected **Pakistan (National)** (`106` observed case weeks across `2013`, `2014`, `2017`) paired with Karachi NASA POWER daily weather (`24.86 N, 67.01 E`) as a stated spatial proxy.
2. **How was the Karachi weather proxy validated?**
   Against NOAA GHCN-Daily station `PKM00041780` (Jinnah International Airport, Karachi), yielding Pearson $r = 0.987$ for weekly mean temperature and $r = 0.8085$ for weekly rainfall.
3. **Why is susceptible depletion negligible in this model?**
   With $N_h = 241,499,431$, the largest season (about 25,000 reported cases in 2017) touches a tiny fraction of the population, so $s(t) \approx 1$ within a season. Forecasts therefore run the model in its linear regime and the trend is driven by temperature. The old whole-history fit broke this assumption (it left $s = 0.06$ after 2013), which is why it was replaced (D16).
4. **Why are there no `E` (exposed) compartments for humans or mosquitoes (D5)?**
   Decision D5 keeps the proposed SIR human / SI mosquito structure without extra compartments, representing mosquito extrinsic incubation survival analytically via $\exp(-\mu(T)\tau(T))$ in $\beta_v(T)$ and $R_0^2(T)$.
5. **How are time units handled in the ODE solver (D13)?**
   The solver clock $t$ is in **weeks**. All per-day entomological rates from Mordecai et al. (2017) and human $\gamma$ are multiplied by $7$ in a single unit-tested function (`per_day_to_per_week` in `model/units.py`).
6. **What does the model leave out?**
   Multi-serotype immunity/ADE, human intrinsic incubation period, age structure, spatial heterogeneity across provinces, vector control interventions, and case importation.
7. **Why are gaps > 2 weeks left missing instead of interpolated (D8)?**
   Interpolating across multi-month gaps (such as 2015–2016) would fabricate epidemic waves; only gaps $\le 2$ weeks are filled causally and flagged `is_interpolated = True`.
8. **Why is `climatology` the headline future-weather mode (D4)?**
   `observed` uses actual future weather (strictly a retrospective **hindcast**), and `persistence` freezes the origin week's weather. `climatology` averages the same ISO week over the 10 full years before the origin year from the NASA POWER 1981+ record, a realistic operational forecast without look-ahead.
9. **What happened in the D6 rainfall and humidity ablations?**
   With the recent-window calibration, enabling rainfall (`kappa_r=0.5, lag=2w`) raised mean climatology MAE from `574.86` to `589.09`, and enabling humidity (`kappa_h=0.5`) raised it to `646.18`. Both therefore stay off by default.
10. **Why do heavy jobs run offline via CLI while light jobs run live (D15)?**
    Rolling-origin back-testing (`82` origins, 3 weather modes) takes a few seconds with multiprocessing, and the season hold-out study takes minutes; running it offline via `python -m dengue_ews.cli` and persisting results to PostgreSQL keeps API latency sub-second for planners.

## B. Interpolation (Labs 6–7)

11. **What is the formula for Newton's divided-difference polynomial?**
    $P_n(x) = f[x_0] + \sum_{k=1}^n f[x_0,\dots,x_k]\prod_{j=0}^{k-1}(x-x_j)$, evaluated via Horner-like nested multiplication.
12. **Why do we cap Newton interpolation at degree $\le 3$ on a local window?**
    High-degree polynomial interpolation on equispaced nodes exhibits the **Runge phenomenon** (large boundary oscillations, demonstrated on $1/(1+25x^2)$ in `/methods/interpolation`).
13. **What is the error term of linear interpolation?**
    $\frac{1}{2} f''(\xi)(x - x_0)(x - x_1)$, bounded by $\frac{h^2}{8}\max |f''|$ on $[x_0, x_1]$.
14. **How does `linear_interpolate` handle out-of-range queries?**
    It raises `ValueError` by default (optional explicit `clamp`), never silently extrapolating.

## C. ODE Solvers: Euler vs. RK4 (Labs 11–12, D9)

15. **Write the Euler and classical RK4 update rules.**
    Euler: $y_{n+1} = y_n + h f(t_n, y_n)$. RK4: $y_{n+1} = y_n + \frac{h}{6}(k_1 + 2k_2 + 2k_3 + k_4)$ with midpoint/endpoint slopes $k_1,\dots,k_4$.
16. **Why did we replace `int((b-a)/h)` from the lab manual with `round((t1-t0)/h)`?**
    Binary floating-point truncation (e.g. `12.0 / 0.1` or `3.0 / 0.3` yielding `9.999999999999998`) causes `int()` to silently drop the final step; `round()` plus a divisibility check prevents step loss.
17. **What convergence orders did Euler and RK4 achieve on the dengue model vs. exact problems?**
    On smooth exact ODEs, Euler achieved $\approx 1$ and RK4 $\approx 4$. On the dengue model against $h=1/256$ RK4, Euler achieved `1.2288` (sub-threshold) and `0.8931` (super-threshold); RK4 achieved `4.3062` (sub-threshold) and `3.2555` (super-threshold).
18. **Why is RK4's observed order `3.2555` (< 4) in the super-threshold dengue run?**
    Weekly weather forcing is piecewise-linear with derivative jumps (kinks) at integer week knots $t = 0, 1, 2, \dots$; when $f(t, y)$ is only $C^0$ at knots, RK4's $\mathcal{O}(h^4)$ assumption of $C^4$ smoothness degrades slightly unless step boundaries align with knots.
19. **Why is Euler at $h = 1$ week conditionally unstable or inaccurate for mosquito dynamics?**
    Mosquito mortality $\mu$ per week is $\mathcal{O}(0.5\text{--}1.0)$, so $|1 - h\mu|$ approaches the stability boundary or produces large phase/amplitude errors; RK4 has a much wider stability region.
20. **How was the $h = 1/256$ RK4 reference independently verified?**
    Against `scipy.integrate.solve_ivp(..., method="DOP853", rtol=1e-10)`, agreeing to `< 1e-7` (`5.302e-12` on 12-week cumulative $C$ in `docs/development/verification-report.md`).

## D. Optimization & Calibration (Lab 13, D3)

21. **How does Golden Section Search reuse function evaluations?**
    Choosing $\phi = \frac{\sqrt{5}-1}{2} \approx 0.618034$ ensures $c = b - \phi(b-a)$ and $d = a + \phi(b-a)$ satisfy $c_{\text{new}} = d_{\text{old}}$ (or vice versa), costing **1 new evaluation per iteration** ($N + 2$ total) instead of 2 as in the basic lab manual version.
22. **Why do we optimize over $\log(\beta_0)$ and solve $\kappa$ in closed form?**
    $\beta_0 > 0$ spans orders of magnitude, so $\log(\beta_0)$ is well-scaled; for any fixed $\beta_0$, $\kappa = \rho N_h$ enters linearly in $\hat{\kappa} Q_w$, giving exact OLS $\hat{\kappa} = \frac{\sum Q_w y_w}{\sum Q_w^2}$ and reducing 2D optimization to 1D.
23. **Why run `unimodality_scan` before Golden Section Search?**
    Golden Section assumes unimodality on $[a, b]$. Scanning a coarse grid first detects multiple local minima and brackets the global minimum basin.
24. **What were the calibrated parameters and why is $\rho$ not reported?**
    At the latest data week (2017-11-20) the 8-week window fit gives `beta0 = 0.047355` (`rmse_train = 570.39`) after `21` Golden Section iterations (`48` evaluations). The model starts from a $10^{-12}$ seed in its linear regime, so only $\kappa \times$ seed is identified and $\rho = \kappa / N_h$ has no meaning.
25. **What does the identifiability profile tell us?**
    The objective stays within 5% of its minimum over a width of `0.64` in $\ln\beta_0$, so $\beta_0$ is only loosely pinned by 8 weeks of data; the ridge prior towards $R_0^2(28^\circ\text{C}) = 0.4$ keeps it stable. $\beta_0$ does not depend on the RK4 step size.

## E. Root Finding: Newton-Raphson & Bisection (Labs 4–5, D2, D7)

26. **Derive $R_0^2(T)$ and explain why we solve $R_0^2(T) - 1 = 0$.**
    From the Next-Generation Matrix $K = FV^{-1}$, the spectral radius is $R_0 = \sqrt{\frac{\beta_h \beta_v}{\gamma \mu}}$. Transmission is sustained iff $R_0 > 1 \iff R_0^2(T) - 1 > 0$.
27. **How do we choose initial guesses for Newton-Raphson on $R_0^2(T) - 1 = 0$?**
    First we locate the thermal optimum `t_opt_c = 30.5459` °C (`max_r0_squared = 1.7095` for the showcase $\beta_0$) via Golden Section Search, then start one Newton search below $T_{\text{opt}}$ and one above $T_{\text{opt}}$; if $\max R_0^2 \le 1$, we return `"no sustained transmission"`.
28. **Compare Newton-Raphson and Bisection iteration counts on the threshold problem.**
    At `tol = 1e-8`, Newton-Raphson took `5` iterations (`t_low_c = 26.7643` °C) and `4` iterations (`t_high_c = 33.5521` °C), compared to `24` and `23` iterations for Bisection, demonstrating quadratic vs. linear convergence.
29. **Why use Bisection (not Newton-Raphson) for outbreak peak detection (D2)?**
    $d(\text{incidence})/dt$ has slope kinks at weekly weather knots where $d^2(\text{incidence})/dt^2$ is discontinuous; Newton-Raphson can jump across a kink or fail if curvature is flat, whereas Bisection is guaranteed by the Intermediate Value Theorem whenever $f(a)f(b) < 0$.
30. **What is the difference between the primary peak and the prevalence peak?**
    Primary peak is the root of $d(\text{incidence})/dt = 0$ (showcase hindcast: `primary_peak_week = 8.0`, `977.19` cases/week), measuring new infections per week; prevalence peak is $dI/dt = 0$ (`prevalence_peak_week = 8.157`), which lags slightly because $I$ accumulates infectious humans over $1/\gamma = 5$ days.

## F. Integration & Burden (Labs 9–10, D10)

31. **How does `simpson_composite` handle an odd number of sub-intervals?**
    It applies Simpson's 1/3 rule ($\mathcal{O}(h^4)$) to the even prefix ($n - 3$ intervals) and Simpson's 3/8 rule ($\mathcal{O}(h^4)$) to the final 3 intervals, preserving fourth-order accuracy without falling back to Trapezoid.
32. **How do we cross-check numerical integration independently?**
    By integrating $dC/dt = \beta_h s y$ as a 5th ODE state inside RK4 (`total_cases_ode_cumulative = 8579.86`) and comparing against Trapezoid (`8569.59`) and Simpson (`8541.33`).
33. **How is fractional duration above hospital capacity computed?**
    We locate capacity crossings $\text{incidence}(t) - \text{capacity} = 0$ using Bisection and sum the continuous intervals above capacity (`refined_weeks_above_capacity = 9.462` vs. `9` discrete weeks at `capacity = 500`).

## G. Back-Testing, Leakage Prevention & Risk Rules (Lab 2, D11, D12)

34. **What are the 4 leakage safeguards in `forecast()` and `run_backtest()`?**
    (1) Slice `table` strictly to `week_start <= origin` before gap filling and calibration; (2) `climatology` uses only the 10 full years before the origin year (never the origin year itself); (3) `back-test error range` uses only residuals with `r_origin < origin` and `r_target_week <= origin`; (4) automated leakage tests in `test_forecast.py` verify bitwise invariance when future data is corrupted.
35. **Why is relative error restricted to `actual >= 5` cases (D11)?**
    When actual weekly cases are `0`, `1`, or `2`, dividing by `actual` blows up (`inf` or hundreds of percent) and distorts aggregate metrics.
36. **What is the honest back-test verdict and why?**
    Across `82` origins (`[2013, 2014, 2017]`), the verdict is **`moderate skill (not yet accurate)`**: `climatology` beats both baselines in a majority of seasons on `11/12` horizons, with mean MAE skill `+0.116` vs. persistence and `+0.400` vs. seasonal naive. With settings chosen on held-out seasons the skill is `-0.064` vs. persistence and `+0.337` vs. seasonal naive, so out of sample it only matches persistence.
37. **Why did the original model lose to baselines, and what changed?**
    It simulated the whole history from a tiny seed: the 2013 epidemic used up almost all susceptibles, so 2014 and 2017 could only be fitted with an impossible reporting fraction, and forecasts after 2013 were near zero. The current model re-fits $\beta_0$ on the last 8 weeks at each origin, starting on the growth eigenvector, and uses a 10-year climatology from the 1981+ weather record. It still cannot see a sudden onset coming, and Karachi weather is only a proxy for national totals.
38. **Are the `Low`/`Moderate`/`High`/`Critical` risk levels probabilistic?**
    No — per D12 they are explicit **heuristic** rules in `risk_rules.yaml` combining forecast growth ratio, predicted peak vs. capacity, and temperature vs. $[T_{\text{low}}, T_{\text{high}}]$.
39. **What is the difference between a confidence interval and our `back-test error range`?**
    A confidence interval assumes parametric sampling distributions; our `back-test error range` is a non-parametric empirical quantile band of realized out-of-sample residuals from strictly earlier origins.

## H. Engineering, Database & Testing

40. **How is the "from-scratch algorithms" rule enforced automatically?**
    `tests/test_rules_imports.py` and `scripts/audit_static.py` parse the Python AST of `numerics/`, `model/`, and `forecast/` and fail if `scipy`, `sklearn`, `statsmodels`, or `np.interp`/`polyfit`/`trapz`/`gradient` appear.
41. **Why is `scipy` allowed in `verification/scipy_checks.py` and `tests/`?**
    Decision/Rule (b) restricts SciPy strictly to independent verification and automated tests so every from-scratch algorithm has an external numerical oracle.
42. **What happens if the database is stopped or an invalid step size is sent to `/api/v1/simulate`?**
    A stopped DB returns `503 application/problem+json` without stack traces; a step size not dividing 1 week returns `422 application/problem+json` from Pydantic v2 validation.

## I. Provincial Forecast & Data (D17)

43. **Where does the current case data come from, and is it live?**
    From the weekly PDF bulletins of NIH, Islamabad: 209 files, with an unbroken weekly run since 29 May 2023. It is not live. A bulletin appears some weeks after its week, and `scripts/refresh_data.py` loads new ones.
44. **Why is there no forecast for Karachi?**
    The bulletins list Karachi's districts in only 11 weeks, most of them in one season. A forecast needs several seasons to learn from and others to be tested on. Splitting the Sindh total would invent numbers.
45. **Why is the main forecast a regression and not the host–vector model?**
    Both were run on the same provinces and weeks, and the regression had smaller log errors in every case. The host–vector model still explains the mechanism and carries the numerical methods.
46. **Which numerical method does the provincial forecast use?**
    Gaussian elimination with partial pivoting, to solve the normal equations of the ridge regression. The ridge term also keeps the matrix well conditioned.
47. **Why does the forecast not use weather, although weather drives dengue?**
    It was tested. Over the three provinces together it gave no gain, most likely because the season terms already carry the usual weather. It helped in Khyber Pakhtunkhwa at 1–4 weeks, so it should be tested again with more seasons.
48. **How do you make sure that the back-test does not see the future?**
    Every past forecast gets the series cut at its start week, and the levels and error ranges are built from the same cut. A test changes later values and checks that the forecast stays the same.
49. **What is an alert, and how was its 50% threshold chosen?**
    Past forecast errors are added to the current forecast; the alert is given when at least half of them lift one of the next four weeks to High. The rule for choosing was fixed first, and only weeks before the test season decided.
50. **Why did you not use the blended forecast, although it was better in the test season?**
    It was worse on the weeks reserved for choosing. Picking it because of the test season would turn the test into part of the training. It is scored again on weeks that did not exist yet.
51. **Why does Punjab have no forecast although it is the largest province?**
    It reported 50 of 182 weeks, none since March 2025. The app shows its last full season for the same weeks and says that this is no forecast.
