# Troubleshooting

## Deployment

### The dashboard shows "Waking up the server…" for a long time

The Render free plan puts the API to sleep after about 15 minutes without traffic. The first
request then waits 30–60 s. If it takes much longer, open the Render logs: a start that is
recomputing the back-test logs `Back-test completed ... origins` instead of `Loading cached back-test`
(see "Back-test recomputed on every start" below).

### Browser console: "blocked by CORS policy"

- `FRONTEND_ORIGIN` on Render must match the site's origin exactly: scheme, host, no trailing
  slash, e.g. `https://dengue-ews.vercel.app`.
- Vercel preview URLs differ per deployment; allow them with `FRONTEND_ORIGIN_REGEX`.
- Redeploy the API after changing either variable.

### The frontend calls `/api/v1/...` on the Vercel domain and gets 404

`VITE_API_BASE_URL` was not set when the frontend was built. Set it in Vercel (base URL of the
API, without `/api/v1`) and redeploy: Vite inlines it at build time.

### Refreshing a page such as `/methods/newton` returns 404 on Vercel

The project's root directory in Vercel must be `frontend`, so that `frontend/vercel.json` and
its SPA rewrite are used.

### `could not translate host name` or `connection refused` at start

`DATABASE_URL` is wrong or the database is not reachable. On Render use the database's
**internal** connection string (the Blueprint sets it automatically).

### Back-test recomputed on every start

The tracked cache in `data/processed/backtests/` no longer matches the data or the code
version. Regenerate it locally with `python scripts/run_backtest.py`, update the cache file name
in `.gitignore`, and commit the new file.

### Out of memory on a small instance

Set `BACKTEST_WORKERS=1` so a back-test recomputation uses a single process.

## Local development

### `ModuleNotFoundError: No module named 'dengue_ews'`

Install the package in editable mode from the repository root: `pip install -e ".[dev,data]"`.

### `requires a different Python`

The project supports Python 3.12 and 3.13.

### API returns 409 "Database Not Loaded"

Run `python -m dengue_ews.cli bootstrap`.

### A script hangs on Windows

Scripts that use multiprocessing must keep their work inside `main()` behind
`if __name__ == "__main__":`. Windows starts worker processes by re-importing the script.

### `tests/test_docs_consistency.py` fails after re-running the studies

`docs/results.json` changed. Update the numbers quoted in
`docs/architecture/system-and-data.md`, `docs/architecture/model-and-methods.md` and
`docs/guides/results-and-limits.md` to match.

### Database tests are skipped

Set `TEST_DATABASE_URL` to a separate database, e.g.
`postgresql+psycopg://postgres:postgres@localhost:5432/dengue_ews_test`.

## Model results

### `/thresholds` says "no sustained transmission"

This is a valid result. Critical temperatures depend on the calibrated transmission scale
$\beta_0$. Late in a season the recent cases fall, the fitted $\beta_0$ is small, and
$R_0^2(T)$ stays below 1 at every temperature. Pick an origin during an outbreak, or pass a
larger `beta0`, to see the threshold window.

### Peak week equals the last forecast week

The curve is still rising at the end of the horizon (`peak_status = "peak_beyond_horizon"`): the
true peak is later than the forecast can see.

### Forecasts miss the start of an outbreak

Known limitation: the model is fitted to the last 8 weeks, so it cannot anticipate a sudden
onset before it shows in the data. See
[results and limits](../guides/results-and-limits.md).
