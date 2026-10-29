COMPOSE := docker compose -f infra/docker-compose.yml

.PHONY: up down logs ps dev migrate check backend-check web-check test seed board fmt

up: ## postgres, redis, minio
	$(COMPOSE) up -d --wait

down:
	$(COMPOSE) down

logs:
	$(COMPOSE) logs -f --tail=100

ps:
	$(COMPOSE) ps

dev: ## backend с автоперезагрузкой
	cd backend && uv run uvicorn app.main:app --reload --port 8000 --no-access-log

migrate:
	cd backend && uv run alembic upgrade head

backend-check:
	cd backend && uv run ruff check . && uv run ruff format --check . && uv run mypy app && uv run pytest -q

web-check:
	npm --prefix web run lint
	npm --prefix web run typecheck
	npm --prefix web run test

check: backend-check web-check

test: check

seed:
	cd backend && uv run python -m app.scripts.seed

seed-aurum:
	cd backend && uv run python -m app.scripts.seed_tenant --file ../tenants/aurum/tenant.json

board:
	python3 scripts/board.py

fmt:
	cd backend && uv run ruff format . && uv run ruff check --fix .
