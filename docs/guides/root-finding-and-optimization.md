# Root-Finding & Optimization Engines (`numerics/roots.py`, `numerics/optimize.py`)

All algorithms are implemented from scratch using Labs 4, 5, and 13 of the Bahria University Numerical Analysis Lab Manual (`NA.pdf`), hardened with explicit bracketing, derivative, divergence, and NaN guards.

---

## 1. Bisection Method (`roots.bisection`, Lab 4)

### Intermediate Value Theorem & Error Bound
If $f$ is continuous on $[a_0, b_0]$ and $f(a_0)f(b_0) < 0$, the Intermediate Value Theorem guarantees at least one root $r \in (a_0, b_0)$. At each iteration $k \ge 1$, the midpoint $m_k = \frac{a_{k-1} + b_{k-1}}{2}$ halves the bracket width:
$$b_k - a_k = \frac{b_0 - a_0}{2^k}, \qquad |m_k - r| \le \frac{b_0 - a_0}{2^k}$$
To guarantee width $\le \text{tol}$, the theoretical iteration count is:
$$n \ge \left\lceil \log_2\!\left(\frac{b_0 - a_0}{\text{tol}}\right) \right\rceil$$
(`bisection_required_iterations`). Endpoints ($f(a)=0$ or $f(b)=0$) and exact midpoints ($f(m_k)=0$) terminate immediately.

---

## 2. Newton–Raphson Method (`roots.newton_raphson`, Lab 5)

### Derivation from Taylor Expansion
Expanding $f(x_k + \Delta x)$ around $x_k$:
$$f(x_k + \Delta x) = f(x_k) + f'(x_k)\Delta x + \frac{1}{2}f''(\xi)(\Delta x)^2$$
Setting the linear approximation to zero yields $\Delta x = -f(x_k)/f'(x_k)$, so:
$$x_{k+1} = x_k - \frac{f(x_k)}{f'(x_k)}$$
Near a simple root $r$ ($f'(r) \neq 0$), the error satisfies **quadratic convergence**:
$$e_{k+1} \approx \frac{|f''(r)|}{2|f'(r)|}\,e_k^2 \quad \Longrightarrow \quad \frac{e_{k+1}}{e_k^2} \text{ stays bounded}$$

### Hardening & Explicit Failure Statuses
- Optional central finite-difference derivative when `df=None`.
- Explicit non-silent statuses: `"converged"`, `"zero_derivative"` ($|f'| \le 10^{-14}$), `"diverged"` (step or iterate exceeds bounds), `"nan_encountered"`, and `"max_iter_exceeded"`.

---

## 3. Golden Section Search (`optimize.golden_section_search`, Lab 13, D3)

### Derivation of the Golden Ratio from Interior-Point Reuse
To minimize a unimodal function on $[a, b]$ using **only one new function evaluation per iteration**, place two symmetric interior points $c = b - \rho(b - a)$ and $d = a + \rho(b - a)$ with $\rho \in (0.5, 1)$. If $f(c) < f(d)$, the new bracket is $[a, d]$ of length $\rho(b - a)$, and we require the old point $c$ to coincide with the new right interior point $a + \rho(d - a)$:
$$b - \rho(b - a) = a + \rho^2(b - a) \implies 1 - \rho = \rho^2 \implies \rho^2 + \rho - 1 = 0$$
The positive root is the golden ratio conjugate:
$$\rho = \frac{\sqrt{5} - 1}{2} \approx 0.6180339887498949$$
Each iteration shrinks the bracket by $\rho \approx 0.618$ and performs **1** new evaluation, so $N$ iterations use exactly **$N + 2$** total function evaluations. Prior to optimization, `unimodality_scan` performs a coarse grid check counting local minima/maxima (`M4`).

---

## 4. Real Convergence Plots

![Root-Finding and Golden Section Convergence](../images/root_opt_convergence.png)

- **Bisection on $x^2 - 2 = 0$ on $[1, 2]$ ($\text{tol}=10^{-12}$):** `40` iterations (`theoretical_iterations = 40`), halving error linearly by $0.5$ per step.
- **Newton–Raphson on $x^2 - 2 = 0$ from $x_0 = 1.5$:** `5` iterations to $10^{-12}$ (quadratic convergence).
- **Golden Section on $e^x - 4x$ on $[0, 3]$ ($\text{tol}=10^{-10}$):** `51` iterations, `53` evaluations (`iterations + 2`), shrinking bracket width by $0.618$ per step.
