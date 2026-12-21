# Backend API image (FastAPI + numerical engine). The frontend is deployed
# separately (see docs/deployment/deployment.md).
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PORT=8000

WORKDIR /app

# Install dependencies first so code changes do not invalidate this layer.
COPY pyproject.toml README.md ./
COPY src/dengue_ews/__init__.py src/dengue_ews/__init__.py
RUN pip install -e .

# The package resolves data paths relative to the repository root (/app), so
# it is installed in editable mode and the data folders are copied alongside.
COPY alembic.ini ./
COPY src ./src
COPY data ./data

RUN useradd --create-home --uid 10001 app && chown -R app:app /app
USER app

EXPOSE 8000

# bootstrap is idempotent: it migrates, loads the processed CSVs, calibrates,
# back-tests (cached) and stores the latest forecast before the API starts.
CMD ["sh", "-c", "python -m dengue_ews.cli bootstrap && exec uvicorn dengue_ews.api.app:app --host 0.0.0.0 --port ${PORT} --proxy-headers --forwarded-allow-ips='*'"]
