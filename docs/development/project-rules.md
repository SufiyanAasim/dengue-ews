# Standing Project Rules

These rules are binding across all modules, scripts, tests, and documentation in this repository.

## (a) From-Scratch Numerical Algorithms
All numerical algorithms are written from scratch. Inside `dengue_ews/numerics/`, `dengue_ews/model/`, and `dengue_ews/forecast/`, it is **strictly forbidden** to:
- Import `scipy`, `sklearn` (`scikit-learn`), or `statsmodels` (or any submodule thereof).
- Call `numpy.interp`, `numpy.polyfit`, `numpy.polyval`, `numpy.trapz`, `numpy.trapezoid`, `numpy.gradient`, `numpy.linalg.solve`, `numpy.linalg.lstsq`, `numpy.roots`, or any ready-made ODE solver, optimizer, or root finder.

Linear systems are solved with `gaussian_elimination` from `numerics/linear.py`. NumPy arrays (`np.ndarray`, `np.array`, `np.zeros`, `np.linspace`, etc.) and elementwise math (`np.exp`, `np.log`, `np.sqrt`, `np.sum`, etc.) are allowed. This rule is enforced automatically by `tests/test_rules_imports.py` via Python AST inspection.

## (b) SciPy Scope
`scipy` is a development/test dependency only. It may appear **only** in `tests/` and in an explicit independent verification module (e.g. `dengue_ews/verification/`), never in `numerics/`, `model/`, `forecast/`, `data/`, or `api/`.

## (c) Data Provenance & No Fabricated Observations
Never fabricate, simulate, or hand-invent real-world dengue or weather observations. Every external dataset committed or ingested must have a provenance entry recording:
- Source URL
- Retrieval timestamp (UTC)
- Licence
- SHA-256 checksum of the raw file

Synthetic data may exist **only** inside automated tests (e.g. synthetic parameter recovery tests) and must be explicitly labelled `synthetic` in test names, fixtures, and docstrings.

## (d) Strict Causality (No Look-Ahead)
A forecast generated at origin week `t` may use **only** case and weather observations available at or before `t`. Causal gap-filling, calibration, climatology construction, and empirical error-band quantiles inside back-tests must strictly respect the `<= t` cutoff.

## (e) Honest Scientific Claims
Never state that the system predicts dengue outbreaks accurately unless out-of-sample back-test evidence on real data supports the claim. Always report baseline comparisons (persistence and same-week-last-year) and limitations (e.g. spatial proxy if Sindh/national data is used, negligible susceptible depletion in large populations).

## (f) No Mocks, Stubs, or Hardcoded Predictions
No mocked APIs, hardcoded predictions, dummy datasets, or placeholder success messages in application code. Every endpoint and CLI command must execute real computations or serve real stored database/artifact outputs.

## (g) Milestone Closure Discipline
Every development milestone ends with:
1. Automated tests and linters run and passing (`pytest`, `ruff`, `mypy`).
2. Real, unedited command output included in the pull request description.
3. A clean Conventional Commit capturing the verified state.

## (h) Preserve Completed Work
Always inspect existing code and documentation before editing, and preserve completed, tested functionality.

## (i) Error Handling & Failure Resolution
Handle invalid inputs, boundary conditions, missing data, and numerical edge cases explicitly (e.g., non-bracketing intervals, zero derivatives, `max R0^2 <= 1`, gaps longer than 2 weeks). Fix any test or lint failures immediately rather than reporting them as known issues.
