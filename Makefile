.PHONY: plan.next verify lint test docker.build docker.verify dev.seed

plan.next:
	docker compose run --rm app python3 scripts/continue_by_plan.py

verify: docker.verify

lint:
	docker compose run --rm app ruff check .

test:
	# Allow exit code 5 (no tests collected) without failing CI
	docker compose run --rm app sh -lc 'pytest -q || { ec=$$?; [ $$ec -eq 5 ] || exit $$ec; }'

# contracts-validate target removed per CI change

docker.build:
	docker compose build --pull

docker.verify: docker.build
	docker compose run --rm app make lint
	docker compose run --rm app make test

dev.seed:
	curl -s -X POST http://localhost:8000/dev/seed -o /dev/null -w '%{http_code}\n'