.PHONY: setup test run build up down lint format check

setup:
	pip install hatch
	pip install -e ".[dev]"

run:
	uvicorn resume_ingestion.main:app --reload

test:
	pytest tests/ -v --cov=resume_ingestion

build:
	docker build -t resume-ingestion-agent .

up:
	docker-compose up -d

down:
	docker-compose down

lint:
	ruff check .

format:
	ruff format .

check: lint test
