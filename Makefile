PYTHON ?= python3
VENV := $(CURDIR)/.venv
.PHONY: dev dev-stop setup backend frontend test build

BACKEND := "$(VENV)/bin/python" -m uvicorn app.main:app --reload --port 8000
FRONTEND := node node_modules/vite/bin/vite.js

dev:
	+$(PYTHON) scripts/dev.py

dev-stop:
	$(PYTHON) scripts/dev.py stop

setup: .venv/.setup frontend/node_modules/.setup

.venv/.setup: backend/requirements.txt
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
