.PHONY: test lint bench

test:
	PYTHONPATH=src pytest

lint:
	ruff check .

bench:
	PYTHONPATH=src python benchmarks/bench_limiter.py
