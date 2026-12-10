.PHONY: install dev test lint format

install:
	uv sync

dev:
	uv run uvicorn fx_desk.api:app --reload --port 8000

test:
	uv run pytest -q

lint:
	uv run ruff check .
	uv run ruff format --check .

format:
	uv run ruff check --fix .
	uv run ruff format .
