# Deployment

The system has two parts that deploy separately:

| Part | Host | What it runs |
| :--- | :--- | :--- |
| Backend | Render (web service + PostgreSQL) | FastAPI app in `src/dengue_ews`, started by `python -m dengue_ews.cli bootstrap` then `uvicorn` |
| Frontend | Vercel | Static React build from `frontend/` |

The frontend calls the backend directly from the browser, so the backend must allow the
frontend's origin (CORS) and the frontend must know the backend's URL at build time.

## 1. Backend on Render

### 1.1 Create the services with the Blueprint

1. Push the repository to GitHub.
2. In Render choose **New → Blueprint** and select the repository. Render reads
   [`render.yaml`](../../render.yaml) and creates:
   - `dengue-ews-db`: PostgreSQL 16 (free plan).
   - `dengue-ews-api`: Python web service connected to the database through `DATABASE_URL`.
3. When asked for the variables marked `sync: false`, enter:
   - `FRONTEND_ORIGIN`: your Vercel production URL, e.g. `https://dengue-ews.vercel.app`
     (no trailing slash; several origins can be comma separated).
   - `FRONTEND_ORIGIN_REGEX` (optional): a pattern for Vercel preview URLs, e.g.
     `https://dengue-ews(-[a-z0-9-]+)?\.vercel\.app`. Leave it empty if you do not use previews.
4. Deploy. The first start runs `bootstrap`, which is safe to repeat on every start:
   1. Alembic migrations to the latest schema.
   2. Loads the tracked processed CSVs (`data/processed/weekly_pakistan_national.csv`,
      `data/processed/weekly_weather_karachi.csv`) into PostgreSQL with upserts.
   3. Calibrates $\beta_0$ at the latest data week (under a second).
   4. Loads the tracked default back-test cache from `data/processed/backtests/`. If the cache
      does not match the data or code version it recomputes it (about 40 s on one fast core,
      several minutes on the free plan; `BACKTEST_WORKERS=1` keeps memory low).
   5. Stores the latest forecast and risk level.
5. Check `https://<your-service>.onrender.com/api/v1/health`. It should return
   `{"status": "ok", "database": "connected", "code_version": "1.0.0"}`.

The raw source files in `data/raw/` are not in git and are **not** needed in production.

### 1.2 Manual setup (without the Blueprint)

| Setting | Value |
| :--- | :--- |
| Runtime | Python 3 (`PYTHON_VERSION=3.12.8`) |
| Build command | `pip install --upgrade pip && pip install -e .` |
| Start command | `python -m dengue_ews.cli bootstrap && uvicorn dengue_ews.api.app:app --host 0.0.0.0 --port $PORT --proxy-headers --forwarded-allow-ips='*'` |
| Health check path | `/api/v1/health` |

The package is installed in editable mode on purpose: data paths are resolved relative to the
repository root, so the code must run from the checkout.

Render's connection string starts with `postgres://`. The app converts it to the
`postgresql+psycopg://` driver form automatically.

### 1.3 Free plan behaviour

- The service sleeps after about 15 minutes without traffic. The first request after that takes
  30–60 s while it wakes; the dashboard shows a "waking up the server" message meanwhile.
- Render's free PostgreSQL databases expire after a limited period. Re-create the database and
  redeploy; `bootstrap` reloads everything from the repository.

### 1.4 Docker instead

The [`Dockerfile`](../../Dockerfile) builds the same backend. Any container host works:

```bash
docker build -t dengue-ews-api .
docker run -p 8000:8000 \
  -e DATABASE_URL=postgresql+psycopg://user:pass@host:5432/dengue_ews \
  -e FRONTEND_ORIGIN=https://dengue-ews.vercel.app \
  dengue-ews-api
```

For a local stack with PostgreSQL use `docker compose up --build`.

## 2. Frontend on Vercel

1. In Vercel choose **Add New → Project** and import the repository.
2. Set **Root Directory** to `frontend`. Vercel picks up
   [`frontend/vercel.json`](../../frontend/vercel.json) (Vite preset, SPA rewrites, cache headers).
3. Add the environment variable for **Production** (and **Preview** if used):

   | Variable | Example |
   | :--- | :--- |
   | `VITE_API_BASE_URL` | `https://dengue-ews-api.onrender.com` |

   Use the backend's base URL **without** `/api/v1` and without a trailing slash. Vite inlines
   the value at build time, so redeploy the frontend after changing it.
4. Deploy, then add the resulting Vercel URL to `FRONTEND_ORIGIN` on Render (step 1.1.3) and
   let Render redeploy.

## 3. Environment variables

| Variable | Where | Required | Default | Description |
| :--- | :--- | :---: | :--- | :--- |
| `DATABASE_URL` | Backend | Yes | `postgresql+psycopg://postgres:postgres@localhost:5432/dengue_ews` | PostgreSQL connection string |
| `FRONTEND_ORIGIN` | Backend | Yes in production | `http://localhost:5173` | Comma-separated browser origins allowed by CORS |
| `FRONTEND_ORIGIN_REGEX` | Backend | No | – | Extra allowed origins as a regular expression |
| `LOG_LEVEL` | Backend | No | `INFO` | Python log level |
| `REQUEST_TIMEOUT_SECONDS` | Backend | No | `30` | Time limit for one API request |
| `RATE_LIMIT_PER_MINUTE` | Backend | No | `600` | Requests per minute per client IP |
| `BACKTEST_WORKERS` | Backend | No | CPU count − 1 | Processes used if the back-test must be recomputed |
| `PORT` | Backend | Set by host | `8000` (Docker) | Port uvicorn listens on |
| `TEST_DATABASE_URL` | Tests | For DB tests | – | Separate database used by `pytest` |
| `VITE_API_BASE_URL` | Frontend | Yes in production | empty (Vite dev proxy) | Backend base URL |

## 4. Post-deploy checklist

- [ ] `GET /api/v1/health` returns `"database": "connected"`.
- [ ] `GET /api/v1/risk/current` returns a `run_id` (bootstrap finished).
- [ ] The Vercel site loads every page without a CORS error in the browser console.
- [ ] Refreshing a deep link such as `/methods/newton` works (SPA rewrite).

See [troubleshooting](../troubleshooting/troubleshooting.md) if a step fails.
