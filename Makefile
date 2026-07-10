.PHONY: install dev test lint fmt run clean

install:
	pip install -e .

dev:
	pip install -e ".[dev]"

test:
	pytest -v

lint:
	ruff check src/ tests/
	mypy src/

fmt:
	ruff format src/ tests/
	ruff check --fix src/ tests/

run-sample:
	eval-harness run data/datasets/sample/chatbot-quality.yaml

clean:
	rm -rf __pycache__ .pytest_cache .mypy_cache .ruff_cache
	find src -name "__pycache__" -exec rm -rf {} +
	find src -name "*.pyc" -delete
