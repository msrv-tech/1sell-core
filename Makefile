.PHONY: plan.next verify lint test contracts:validate

plan.next:
	python3 scripts/continue_by_plan.py

verify: lint test contracts:validate

lint:
	ruff check .

test:
	# Allow exit code 5 (no tests collected) without failing CI
	pytest -q || { ec=$$?; [ $$ec -eq 5 ] || exit $$ec; }

contracts:validate:
	python3 scripts/validate_openapi.py contracts/http/core.openapi.yaml