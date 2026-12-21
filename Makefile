# Cross-platform targets. On Windows run them from Git Bash, or call the
# commands directly (see docs/development/development.md).
.PHONY: install install-frontend bootstrap test lint audit run-api run-frontend docker-up docker-down

ifeq ($(OS),Windows_NT)
VENV_BIN ?= .venv/Scripts
else
VENV_BIN ?= .venv/bin
endif
PYTHON ?= $(VENV_BIN)/python

install:
	$(PYTHON) -m pip install -e ".[dev,data]"

install-frontend:
	cd frontend && npm ci

bootstrap:
	$(PYTHON) -m dengue_ews.cli bootstrap

test:
	$(PYTHON) -m pytest --cov=dengue_ews.numerics --cov-fail-under=90

lint:
	$(PYTHON) -m ruff check src tests scripts
	$(PYTHON) -m mypy src
	cd frontend && npm run lint && npm run typecheck

audit:
	$(PYTHON) scripts/audit_authenticity.py
	$(PYTHON) scripts/audit_math.py
	$(PYTHON) scripts/audit_static.py

run-api:
	$(PYTHON) -m uvicorn dengue_ews.api.app:app --host 127.0.0.1 --port 8000 --reload

run-frontend:
	cd frontend && npm run dev -- --host 127.0.0.1 --port 5173

docker-up:
	docker compose up --build -d

docker-down:
	docker compose down
