# Same CLI version as the MotherDuck blueprints template.
CLI_VERSION := 0.13.0
VENV := .venv

.PHONY: validate test
validate: ## Validate every blueprint manifest without contacting MotherDuck
	@[ -x $(VENV)/bin/md-blueprints ] || { python3 -m venv $(VENV) && $(VENV)/bin/pip install -q "md-blueprints @ git+https://github.com/motherduckdb/motherduck-blueprints.git@v$(CLI_VERSION)"; }
	PYTHONDONTWRITEBYTECODE=1 $(VENV)/bin/md-blueprints validate

test: ## Model tests and the translation tests (set TESTGEN_DIR for the full translation check)
	python3 flights/gander-model/build_flight.py --check
	python3 flights/gander-model/tests/run_tests.py
	python3 flights/gander-metadata-loader/tests/run_tests.py
	python3 flights/gander-runner/tests/run_tests.py
	python3 setup/test_gander.py
