.PHONY: plan.next verify lint test contracts-validate docker.build docker.verify

plan.next:
	docker compose run --rm app python3 scripts/continue_by_plan.py

verify: docker.verify

lint:
	docker compose run --rm app ruff check .

test:
	# Allow exit code 5 (no tests collected) without failing CI
	docker compose run --rm app sh -lc 'pytest -q || { ec=$$?; [ $$ec -eq 5 ] || exit $$ec; }'

contracts-validate:
	docker compose run --rm app python3 scripts/validate_openapi.py contracts/http/core.openapi.yaml

docker.build:
	docker compose build --pull

docker.verify: docker.build
	docker compose run --rm app make lint
	docker compose run --rm app make test
	docker compose run --rm app make contracts-validate