.PHONY: all up down seed test lint evals help

all: up

help:
	@echo "QueryMind Operations:"
	@echo "  make up      - Build and start all containers (postgres, backend, frontend)"
	@echo "  make down    - Stop and remove all containers"
	@echo "  make seed    - Seed demo retail database with realistic rows and planted facts"
	@echo "  make test    - Run backend pytest and frontend vitest test suites"
	@echo "  make lint    - Run ruff check on backend and typescript build on frontend"
	@echo "  make evals   - Run evaluation accuracy and ablation benchmark suite"

up:
	docker compose up -d --build

down:
	docker compose down

seed:
	docker compose exec -T backend python db/demo/generate_data.py || python db/demo/generate_data.py

test:
	pytest backend/tests
	cd frontend && npm test -- --run

lint:
	ruff check backend
	cd frontend && npm run build

evals:
	python -m app.evals.runner --config all
