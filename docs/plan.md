# План реализации

Ниже — атомарные шаги (≤ 2–3 часа каждый). Выполняем сверху вниз.

```yaml
step:
  id: PLAN-CORE-007
  title: Подготовить health/ready/metrics endpoints
  depends_on: []
  produces:
    - src/core/api/health.py
    - tests/test_health.py
  contracts:
    - specs/15_platform-core-api.md
  acceptance:
    - GET /healthz → 200; /readyz учитывает БД; /metrics отдаёт Prometheus
```

```yaml
step:
  id: PLAN-CORE-008
  title: Логирование JSON + trace_id
  depends_on: []
  produces:
    - src/core/logging.py
    - tests/test_logging.py
  contracts:
    - specs/15_platform-core-api.md
  acceptance:
    - Все запросы логируются с trace_id; ошибки → уровень error
```

```yaml
step:
  id: PLAN-CORE-009
  title: Ошибки API (единый формат)
  depends_on: []
  produces:
    - src/core/api/errors.py
    - tests/test_errors.py
  contracts:
    - contracts/http/core.openapi.yaml
  acceptance:
    - Формат {error:{code,message,details,trace_id}} на 4xx/5xx
```

```yaml
step:
  id: PLAN-CORE-010
  title: Временный in-memory idempotency storage
  depends_on: []
  produces:
    - src/core/mw/idempotency_mem.py
    - tests/test_idempotency_mem.py
  contracts:
    - specs/15_platform-core-api.md#Идемпотентность
  acceptance:
    - Повторные запросы с тем же ключом возвращают сохранённый ответ
```

```yaml
step:
  id: PLAN-CORE-011
  title: Обновить документацию и примеры DTO
  depends_on: []
  produces:
    - docs/examples/products.json
    - docs/examples/orders.json
  contracts:
    - contracts/schemas/dto/*.yaml
  acceptance:
    - Примеры валидируются схемами; ссылки добавлены в README
```

```yaml
step:
  id: PLAN-CORE-012
  title: Smoke docker target (make docker.verify)
  depends_on: []
  produces:
    - Makefile
    - .github/workflows/ci.yml
  contracts:
    - specs/15_platform-core-api.md
  acceptance:
    - make docker.verify проходит локально и в CI
```

```yaml
step:
  id: PLAN-CORE-013
  title: Docker Postgres (service pg + volume + healthcheck)
  depends_on: []
  produces:
    - docker-compose.yml
    - .env.example
  contracts:
    - specs/15_platform-core-api.md
  acceptance:
    - docker compose up -d поднимает pg:16 с volume и healthcheck=healthy
```

```yaml
step:
  id: PLAN-CORE-014
  title: Alembic и базовая схема
  depends_on: [PLAN-CORE-013]
  produces:
    - alembic.ini
    - alembic/versions/*.py
  contracts:
    - specs/07_модель_данных_уточнённо.md
  acceptance:
    - alembic upgrade head создаёт таблицы (products/offers/prices/stocks/orders/order_items)
```

```yaml
step:
  id: PLAN-CORE-015
  title: Подключение SQLAlchemy в приложении
  depends_on: [PLAN-CORE-014]
  produces:
    - src/core/db.py
    - src/core/repositories/__init__.py
  contracts:
    - specs/15_platform-core-api.md
  acceptance:
    - health/ready учитывают соединение к БД; сессия создаётся через единый провайдер
```

```yaml
step:
  id: PLAN-CORE-016
  title: Идемпотентность: таблица idempotency
  depends_on: [PLAN-CORE-015]
  produces:
    - alembic/versions/*_idempotency.py
    - src/core/mw/idempotency_db.py
    - tests/test_idempotency_db.py
  contracts:
    - specs/15_platform-core-api.md#Идемпотентность
  acceptance:
    - Повтор с тем же ключом и телом возвращает сохранённый ответ из БД; с другим телом → 409
```
