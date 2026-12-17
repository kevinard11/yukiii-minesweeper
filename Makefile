PYTHON ?= $(shell command -v python3.12 || command -v python3.11 || command -v python3)
PYTHON_VERSION := $(shell $(PYTHON) -c "import sys; print(sys.version.split()[0])")
VENV := $(CURDIR)/.venv/$(PYTHON_VERSION)
.PHONY: dev dev-stop dev-logs setup backend frontend test build up down logs python-check

BACKEND := "$(VENV)/bin/python" -m uvicorn app.main:app --reload --port 8000
FRONTEND := node node_modules/vite/bin/vite.js

DEV_DB := docker compose -p minesweeper-dev -f compose.yml -f compose.dev.yml

python-check:
	@$(PYTHON) -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else "Python 3.11+ diperlukan. Contoh: make dev PYTHON=python3.12")'

dev: python-check
	$(DEV_DB) up -d --wait postgres
	@set -a; if [ -f .env ]; then . ./.env; fi; set +a; \
	PGHOST=127.0.0.1 PGPORT=5545 PGDATABASE=minesweeper PGUSER=minesweeper \
	PGPASSWORD="$${MINESWEEPER_DB_PASSWORD:-minesweeper-local-only}" MINESWEEPER_VENV="$(VENV)" $(PYTHON) scripts/dev.py launch

dev-stop:
	$(PYTHON) scripts/dev.py stop
	$(DEV_DB) down

dev-logs:
	tail -f .dev/dev.log

up:
	@docker network inspect yukiii-edge >/dev/null 2>&1 || docker network create yukiii-edge
	docker compose up --build -d --wait

down:
	docker compose down

logs:
	docker compose logs -f

setup: python-check .venv/$(PYTHON_VERSION)/.setup frontend/node_modules/.setup

.venv/$(PYTHON_VERSION)/.setup: backend/requirements.txt
	$(PYTHON) -m venv "$(VENV)"
	"$(VENV)/bin/python" -m pip install -r backend/requirements.txt
	touch "$@"

frontend/node_modules/.setup: frontend/package.json frontend/package-lock.json
	npm --prefix frontend ci
	touch "$@"

backend:
	cd backend && $(BACKEND)

frontend:
	cd frontend && $(FRONTEND)

test:
	cd backend && $(PYTHON) -m unittest discover -s tests -v

build:
	npm --prefix frontend run build
