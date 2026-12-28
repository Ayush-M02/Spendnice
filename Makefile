# Run from the repo root. `make help` lists the targets.

ifeq ($(OS),Windows_NT)
# A bare `bash` can resolve to WSL's WindowsApps\bash.exe, which cannot see uv or
# pnpm, so look for Git Bash first. PROGRA~1 avoids the space in "Program Files".
GIT_BASH := $(firstword $(wildcard C:/PROGRA~1/Git/bin/bash.exe $(subst \,/,$(LOCALAPPDATA))/Programs/Git/bin/bash.exe))
SHELL := $(or $(GIT_BASH),bash)
else
SHELL := bash
endif
.SHELLFLAGS := -eu -o pipefail -c
.DEFAULT_GOAL := help

API := cd apps/api &&
WEB := cd apps/web &&
E2E := cd e2e &&

.PHONY: help setup dev down migrate migration seed api-client lint lint-api lint-web format test test-api test-web load-test e2e check

help: ## List the targets
	@grep -hE '^[a-z0-9-]+:.*##' $(MAKEFILE_LIST) | sed -E 's/:.*## /\t/' | expand -t 16

setup: ## Install everything and create missing .env files
	$(API) uv sync --locked
	$(API) uv run python -m spendnice.scripts.create_env_files
	$(WEB) pnpm install --frozen-lockfile
	$(E2E) pnpm install --frozen-lockfile
	uv run --project apps/api lefthook install

dev: ## Run the whole stack in Docker with live reload (http://localhost:8080)
	docker compose up --build --watch

down: ## Stop the stack (keeps the data)
	docker compose down

migrate: ## Apply all migrations
	$(API) uv run alembic upgrade head

migration: ## Create a migration: make migration m="add budgets"
	@test -n "$(m)" || { echo 'Usage: make migration m="describe change"'; exit 1; }
	$(API) uv run alembic revision --autogenerate -m "$(m)"

# In Docker, so that it always reaches the stack's own database.
seed: ## Create the demo user (local only; categories come from a migration)
	docker compose run --rm --build api python -m spendnice.scripts.seed_demo

api-client: ## Export OpenAPI and regenerate the web client
	$(API) uv run python -m spendnice.scripts.export_openapi ../../openapi.json
	$(WEB) pnpm api:generate

lint: lint-api lint-web ## Lint and type-check both apps

lint-api:
	$(API) uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run lint-imports

lint-web:
	$(WEB) pnpm lint && pnpm format:check && pnpm typecheck
	$(E2E) pnpm typecheck

format: ## Format both apps
	$(API) uv run ruff check --fix . && uv run ruff format .
	$(WEB) pnpm format

test: test-api test-web ## Run the API and web tests (API tests need Docker)

test-api:
	$(API) uv run pytest --cov=spendnice --cov-report=term-missing:skip-covered --cov-fail-under=80

test-web:
	$(WEB) pnpm test

load-test: ## Load test the screens' reads with five years of data, on a throwaway database
	sh apps/api/tests/load/run.sh

e2e: ## Run Playwright against the running stack
	$(E2E) pnpm exec playwright install chromium && pnpm test

check: lint test ## Lint and test; run before saying a task is done
