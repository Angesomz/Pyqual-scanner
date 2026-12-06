.PHONY: install dev test test-unit test-integration run ci
install:
	python -m pip install -e ".[dashboard]"
dev:
	python -m pip install -e ".[dev]"
test:
	python -m pytest -q
test-unit:
	python -m pytest tests/unit
test-integration:
	python -m pytest tests/integration
run:
	python -m streamlit run run_dashboard.py
ci: test
	python -m pyqualescan.cli scan src
