.PHONY: install test lint format typecheck check clean run docker exercises check-solutions test-state

install:
	pip install -e ".[dev,all]"

test:
	pytest

lint:
	ruff check .

format:
	ruff format .
	ruff check --fix .

typecheck:
	mypy src

check: lint test

# the exercises are meant to fail until you solve them
exercises:
	pytest exercises

# runs the same tests against the reference solutions, this is what CI does
check-solutions:
	AGENTFORGE_SOLUTIONS=1 pytest exercises

# real redis and postgres tests, needs `docker compose --profile state up -d redis postgres`
test-state:
	AGENTFORGE_TEST_REDIS_URL=redis://localhost:6379/0 AGENTFORGE_TEST_DATABASE_URL=postgresql://postgres:postgres@localhost:5432/agentforge pytest tests/test_state.py advanced_llm_apps/12_scale_out_service

# make run PROJECT=rag_tutorials/01_basic_rag APP=basic_rag_api:app
PROJECT ?= rag_tutorials/01_basic_rag
APP ?= basic_rag_api:app
run:
	agentforge serve $(PROJECT) $(APP)

docker:
	docker compose up --build

clean:
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
	rm -rf .pytest_cache .ruff_cache .mypy_cache
