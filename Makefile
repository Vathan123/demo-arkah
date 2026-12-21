.PHONY: help build up down logs test lint migrate worker

help:
	@echo "build    Build API image"
	@echo "up       Start API and PostgreSQL in the background"
	@echo "down     Stop containers (keeps database volume)"
	@echo "logs     Follow API and database logs"
	@echo "test     Run tests in Docker"
	@echo "lint     Run Ruff in Docker"
	@echo "migrate  Apply existing manually written migrations"
	@echo "worker   Start the extraction worker"

build:
	docker compose build api

up:
	docker compose up --build -d api extraction-worker

down:
	docker compose down

logs:
	docker compose logs -f api db extraction-worker

worker:
	docker compose up --build -d extraction-worker

test:
	docker compose run --build --rm test

lint:
	docker compose run --build --rm test ruff check app tests

migrate:
	docker compose run --rm api alembic upgrade head
