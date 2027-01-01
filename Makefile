.PHONY: install dev lint type test build clean

install:
	pip install -e .

dev:
	pip install -e ".[dev,asr,translate]"

lint:
	ruff check src tests
	ruff format --check src tests

type:
	mypy src

test:
	pytest --cov=voicebridge --cov-report=term-missing --cov-fail-under=50

bench:
	python scripts/benchmark_latency.py

build:
	python -m build

clean:
	rm -rf build dist .pytest_cache .mypy_cache .ruff_cache htmlcov .coverage
