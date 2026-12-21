# Numerics I: Interpolation, Error Measures & Numerical Integration

All algorithms in `dengue_ews.numerics` are implemented from scratch using only NumPy arrays and elementwise arithmetic (Standing Rule `(a)`).

---

## 1. Interpolation (`numerics/interpolation.py`, Lab 7 & Decision D8)

### 1.1 Piecewise-Linear Interpolation (`linear_interpolate`)
Given strictly increasing nodes $x_0 < x_1 < \dots < x_{n-1}$ and query $x_q \in [x_i, x_{i+1}]$:
$$P_1(x_q) = y_i + \frac{x_q - x_i}{x_{i+1} - x_i}(y_{i+1} - y_i)$$
- **Error term:** $|f(x_q) - P_1(x_q)| \le \frac{h^2}{8} \max_{\xi \in [x_i, x_{i+1}]} |f''(\xi)|$, $O(h^2)$.
- **Out-of-range policy:** Raises `ValueError` by default (`out_of_range="raise"`); optional `"clamp"` clamps to $y_0$ or $y_{n-1}$. Silent extrapolation is forbidden.

### 1.2 Newton Divided Difference (`newton_divided_difference`)
Recursively constructs the divided-difference table:
$$f[x_j] = y_j, \qquad f[x_j, \dots, x_{j+k}] = \frac{f[x_{j+1}, \dots, x_{j+k}] - f[x_j, \dots, x_{j+k-1}]}{x_{j+k} - x_j}$$
Evaluated in $O(n)$ operations via nested (Horner) form:
$$P_{n-1}(x) = c_0 + (x - x_0)\bigl(c_1 + (x - x_1)(c_2 + \dots)\bigr), \quad c_k = f[x_0, \dots, x_k]$$
- **Error term:** $f(x) - P_{n-1}(x) = \frac{f^{(n)}(\xi)}{n!} \prod_{k=0}^{n-1}(x - x_k)$.

### 1.3 Windowed Gap Filling & Runge Phenomenon (`fill_gaps_windowed`, D8)
High-degree polynomial interpolation on equally spaced nodes suffers from **Runge's phenomenon** (exponential boundary oscillation, demonstrated in `test_runge_phenomenon_motivates_degree_cap` on $f(x) = \frac{1}{1+25x^2}$). Accordingly, Decision **D8** caps local Newton divided-difference gap filling at **degree $\le 3$** (at most 4 local nodes) and **gap length $\le 2$ weeks**. Longer gaps remain `NaN`, and `causal=True` restricts the window strictly to prior nodes for back-testing.

---

## 2. Error Measures & Convergence Order (`numerics/errors.py`, Lab 2, D9, D11)

- **Absolute error:** $E_{\text{abs}} = |y_{\text{true}} - y_{\text{approx}}|$.
- **Relative error:** $E_{\text{rel}} = \frac{|y_{\text{true}} - y_{\text{approx}}|}{|y_{\text{true}}|}$ with explicit `zero_policy` (`"nan"` or `"raise"`) and `min_abs` threshold (D11 uses `actual >= 5` cases).
- **MAE & RMSE:** $\text{MAE} = \frac{1}{m}\sum_{i=1}^m |y_i - \hat{y}_i|$, $\text{RMSE} = \sqrt{\frac{1}{m}\sum_{i=1}^m (y_i - \hat{y}_i)^2}$.
- **Observed convergence order (`observed_order`):** Fits $\ln E(h) = p \ln h + c$ via from-scratch ordinary least squares to estimate the empirical convergence order $p$ and $R^2$.

---

## 3. Numerical Integration (`numerics/integration.py`, Labs 9–10 & Decision D10)

### 3.1 Composite Trapezoidal Rule (`trapezoid`)
Supports both uniform and unequal sub-intervals $h_i = x_{i+1} - x_i$:
$$\int_{a}^{b} f(x)\,dx \approx \sum_{i=0}^{n-1} \frac{h_i}{2}\bigl(f(x_i) + f(x_{i+1})\bigr)$$
- **Error term (uniform $h$):** $-\frac{(b - a)}{12} h^2 f''(\xi) = O(h^2)$ (exact for degree $\le 1$).

### 3.2 Simpson's 1/3 Rule (`simpson_one_third`)
Requires uniform spacing and **even** interval count $n \ge 2$:
$$\int_{a}^{b} f(x)\,dx \approx \frac{h}{3}\left[f(x_0) + 4\sum_{i\text{ odd}} f(x_i) + 2\sum_{i\text{ even}} f(x_i) + f(x_n)\right]$$
- **Error term:** $-\frac{(b - a)}{180} h^4 f^{(4)}(\xi) = O(h^4)$ (exact for degree $\le 3$).

### 3.3 Simpson's 3/8 Rule (`simpson_three_eight`) & Composite Rule (`simpson_composite`, D10)
Simpson's 3/8 fits cubic polynomials over 3-interval panels ($n$ divisible by 3):
$$\int_{x_k}^{x_{k+3}} f(x)\,dx \approx \frac{3h}{8}\bigl(f(x_k) + 3f(x_{k+1}) + 3f(x_{k+2}) + f(x_{k+3})\bigr), \quad \text{Error} = -\frac{3h^5}{80}f^{(4)}(\xi)$$
For arbitrary uniform grids ($n \ge 2$), `simpson_composite` applies Simpson 1/3 on the even prefix ($n - 3$ intervals) and Simpson 3/8 on the final 3 intervals whenever $n$ is odd, preserving global $O(h^4)$ accuracy.

### 3.4 Worked Examples (Verified in `test_numerics_integration.py`)
1. **Lab 9 (p. 67):** $\int_0^1 \frac{1}{1+x^2}\,dx$ with $n=6$ Trapezoid $\approx 0.784241$ (exact $\pi/4 \approx 0.785398$).
2. **Lab 9 (p. 69):** $\int_4^{5.2} \ln x\,dx$ with $n=6$ Simpson 1/3 $\approx 1.827847$ (exact $[x\ln x - x]_4^{5.2} \approx 1.827847$).
3. **Lab 10 Task 1 (p. 77):** $\int_0^{0.8} (0.5 + 25x - 200x^2 + 675x^3 - 900x^4 + 400x^5)\,dx$ with $n=3$ Simpson 3/8 $\approx 1.519170$ (exact $1.640533$).
