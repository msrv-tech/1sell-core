.PHONY: plan.next verify lint test contracts:validate

plan.next:
	python3 scripts/continue_by_plan.py

verify: lint test contracts:validate

lint:
	ruff check .

test:
	pytest -q

contracts:validate:
	python3 scripts/validate_openapi.py contracts/http/core.openapi.yaml