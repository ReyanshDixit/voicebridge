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
	pytest --cov=voicebridge --cov-report= --cov-fail-under=0
	coverage combine || true
	coverage report --fail-under=75 --show-missing

bench:
	python scripts/benchmark_latency.py
	python scripts/benchmark_idle.py --seconds 60 --max-cpu 3

build:
	python -m build

clean:
	rm -rf build dist .pytest_cache .mypy_cache .ruff_cache htmlcov .coverage
