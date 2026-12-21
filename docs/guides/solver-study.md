# ODE Solver Accuracy, Stability & Convergence Study

## 1. Mathematical Formulation (Labs 11 & 12)

### 1.1 Forward Euler Method (Taylor Expansion)
Expanding the exact solution $\mathbf{y}(t + h)$ in a Taylor series around $t$:
$$\mathbf{y}(t + h) = \mathbf{y}(t) + h\,\mathbf{y}'(t) + \frac{h^2}{2}\mathbf{y}''(\xi) = \mathbf{y}(t) + h\,\mathbf{f}(t, \mathbf{y}(t)) + O(h^2)$$
Dropping the $O(h^2)$ remainder gives Forward Euler:
$$\mathbf{y}_{k+1} = \mathbf{y}_k + h\,\mathbf{f}(t_k, \mathbf{y}_k)$$
which has **local truncation error $O(h^2)$** and **global truncation error $O(h)$** (order 1).

### 1.2 Classical 4th-Order Runge–Kutta (RK4)
RK4 evaluates four stages per step of size $h$:
$$\begin{aligned}
\mathbf{k}_1 &= h\,\mathbf{f}(t_k, \mathbf{y}_k) \\
\mathbf{k}_2 &= h\,\mathbf{f}\!\left(t_k + \tfrac{h}{2},\, \mathbf{y}_k + \tfrac{1}{2}\mathbf{k}_1\right) \\
\mathbf{k}_3 &= h\,\mathbf{f}\!\left(t_k + \tfrac{h}{2},\, \mathbf{y}_k + \tfrac{1}{2}\mathbf{k}_2\right) \\
\mathbf{k}_4 &= h\,\mathbf{f}(t_k + h,\, \mathbf{y}_k + \mathbf{k}_3) \\
\mathbf{y}_{k+1} &= \mathbf{y}_k + \frac{1}{6}(\mathbf{k}_1 + 2\mathbf{k}_2 + 2\mathbf{k}_3 + \mathbf{k}_4)
\end{aligned}$$
For $C^4$-smooth $\mathbf{f}$, RK4 has **local truncation error $O(h^5)$** and **global error $O(h^4)$** (order 4).

Step counts are computed as $n = \text{round}\bigl((t_1 - t_0)/h\bigr)$ with strict divisibility validation (never `int((t1 - t0)/h)`, which can drop a step due to floating-point representation).

---

## 2. Dengue Model Solver Study (2013 Real Weather Forcing, D9)

Using fixed 2013 weekly Karachi NASA POWER weather forcing ($t \in [0, 51]$ weeks) and initial seed $i_0 = 10^{-6}$, both solvers were evaluated at $h \in \{1, 1/2, 1/4, 1/8, 1/16, 1/32\}$ weeks against an RK4 reference at $h = 1/256$ (cross-checked against `scipy.integrate.solve_ivp(method="DOP853", rtol=1e-12, atol=1e-14)` in automated tests).

![Solver Convergence and Error vs Cost](../images/solver_convergence.png)

### 2.1 Sub-Threshold Regime ($\beta_0 = 0.05$, $R_0^2 \in [0.000, 0.268]$)

| Method | $h$ (weeks) | Evals | Max Abs Error | Final Error | Min State |
| :--- | ---: | ---: | ---: | ---: | ---: |
| Euler | `1.0` | 51 | `6.431e-07` | `5.32e-08` | `-3.897e-07` *(negative)* |
| Euler | `0.5` | 102 | `1.567e-07` | `2.83e-08` | `0.000e+00` |
| Euler | `0.25` | 204 | `6.827e-08` | `1.39e-08` | `0.000e+00` |
| Euler | `0.125` | 408 | `3.210e-08` | `6.91e-09` | `0.000e+00` |
| Euler | `0.0625` | 816 | `1.560e-08` | `3.45e-09` | `0.000e+00` |
| Euler | `0.03125` | 1632 | `7.689e-09` | `1.72e-09` | `0.000e+00` |
| RK4 | `1.0` | 204 | `3.580e-08` | `1.13e-09` | `0.000e+00` |
| RK4 | `0.5` | 408 | `1.234e-09` | `4.95e-11` | `0.000e+00` |
| RK4 | `0.25` | 816 | `5.738e-11` | `2.65e-12` | `0.000e+00` |
| RK4 | `0.125` | 1632 | `3.097e-12` | `1.59e-13` | `0.000e+00` |
| RK4 | `0.0625` | 3264 | `1.799e-13` | `9.82e-15` | `0.000e+00` |
| RK4 | `0.03125` | 6528 | `1.084e-14` | `5.55e-16` | `0.000e+00` |

- **Observed log-log slopes:** Euler $p = 1.229$ ($R^2 = 0.9811$), RK4 $p = 4.306$ ($R^2 = 0.9989$).

### 2.2 Super-Threshold Regime ($\beta_0 = 0.40$, $R_0^2 \in [0.000, 2.148]$)

| Method | $h$ (weeks) | Evals | Max Abs Error | Final Error | Min State |
| :--- | ---: | ---: | ---: | ---: | ---: |
| Euler | `1.0` | 51 | `1.095e-04` | `6.14e-05` | `-3.180e-07` *(negative)* |
| Euler | `0.5` | 102 | `6.535e-05` | `3.21e-05` | `0.000e+00` |
| Euler | `0.25` | 204 | `3.646e-05` | `1.64e-05` | `0.000e+00` |
| Euler | `0.125` | 408 | `1.931e-05` | `8.29e-06` | `0.000e+00` |
| Euler | `0.0625` | 816 | `9.946e-06` | `4.16e-06` | `0.000e+00` |
| Euler | `0.03125` | 1632 | `5.048e-06` | `2.08e-06` | `0.000e+00` |
| RK4 | `1.0` | 204 | `8.546e-08` | `6.37e-08` | `0.000e+00` |
| RK4 | `0.5` | 408 | `4.086e-09` | `1.97e-09` | `0.000e+00` |
| RK4 | `0.25` | 816 | `3.069e-10` | `1.09e-10` | `0.000e+00` |
| RK4 | `0.125` | 1632 | `5.252e-11` | `4.81e-11` | `0.000e+00` |
| RK4 | `0.0625` | 3264 | `1.429e-11` | `1.39e-11` | `0.000e+00` |
| RK4 | `0.03125` | 6528 | `4.998e-13` | `4.64e-13` | `0.000e+00` |

- **Observed log-log slopes:** Euler $p = 0.893$ ($R^2 = 0.9976$), RK4 $p = 3.256$ ($R^2 = 0.9836$).

---

## 3. Stability, Conservation & Order Deviations

1. **Euler Instability / Positivity Violation at $h = 1$ week:**
   - Human recovery rate is $\gamma = 1.4\,\text{week}^{-1}$, so $1 - h\gamma = -0.4 < 0$ at $h = 1$. Moreover, in the super-threshold regime the maximum Jacobian rate sum reaches $\max|h \mathbf{J}| = 2.163 > 2.0$, violating Forward Euler's linear stability bound $|1 + h\lambda| \le 1$.
   - Consequently, Euler at $h = 1$ overshoots into negative states (`-3.897e-07` and `-3.180e-07`). For $h \le 0.5$, all states remain $\ge 0$.
2. **Conservation:**
   - Across all step sizes and both solvers, $|(s + i + r) - 1|$ remains $\le 10^{-12}$.
3. **Why RK4's Observed Slope Is `3.256` (Not `4.0`) in the Super-Threshold Regime:**
   - `WeatherForcing` is piecewise-linear between weekly knots ($C^0$, with discontinuous first derivatives at integer weeks $t \in \mathbb{Z}$), and during winter weeks $T(t)$ crosses $b(T)$'s lower thermal threshold $T_0 = 17.05^\circ\text{C}$ (a piecewise Brière kink). Because classical RK4 assumes $C^4$ smoothness of the RHS, crossing non-smoothness reduces the asymptotic order on the forced dengue system to $\sim 3.26$ (still $>3$ orders of magnitude more accurate than Euler at equal evaluation count).

---

## 4. Solver Choice

**RK4 with $h = 0.25$ weeks** (4 sub-steps per week) is selected as the primary solver for calibration and forecasting: it preserves non-negativity, achieves $\sim 3 \times 10^{-10}$ max state error (`~58×`–`16,000×` more accurate than Euler at $h = 1/32$), and requires only `4` evaluations per sub-step.
