# Mathematical Verification Report (From-Scratch vs SciPy)

| Method | Test Problem | Our Result | Reference (SciPy) | Abs Diff | Tolerance | Status |
| :--- | :--- | ---: | ---: | ---: | ---: | :---: |
| Linear Interpolation | 4-knot linear interp at 3 midpoints | 2.5 | 2.5 | 0.000e+00 | 1.0e-12 | PASS |
| Composite Simpson 1/3+3/8 | Integral of x^3 + 2x on [0,3] (8 intervals, exact=29.25) | 29.25 | 29.25 | 0.000e+00 | 1.0e-10 | PASS |
| Trapezoidal Rule | Integral of x^3 + 2x on [0,3] (9 intervals) | 29.566406 | 29.566406 | 0.000e+00 | 1.0e-12 | PASS |
| RK4 ODE Solver (h=1/32) | 12-week Dengue SIR/SI cumulative C | 1.2175033e-06 | 1.2175086e-06 | 5.302e-12 | 1.0e-07 | PASS |
| Newton-Raphson Root | Lower critical temp R0^2(T) - 1 = 0 | 23.709595 | 23.709595 | 0.000e+00 | 1.0e-06 | PASS |
| Bisection Root | Lower critical temp R0^2(T) - 1 = 0 | 23.709595 | 23.709595 | 1.104e-09 | 1.0e-06 | PASS |
| Golden Section Search | Minimize (x-3)^2 + 1 on [0, 6] | 2.9999999 | 3 | 8.986e-08 | 1.0e-05 | PASS |
| Model Calibration (beta0) | 2013 Dengue SSE minimization | 0.93378628 | 0.93378673 | 4.423e-07 | 5.0e-03 | PASS |
| Burden (Simpson) | 12w Dengue cumulative reported cases | 0.030455109 | 0.030455109 | 0.000e+00 | 1.0e-06 | PASS |
