# План реализации

Ниже — атомарные шаги (≤ 2–3 часа каждый). Выполняем сверху вниз.

```yaml
step:
  id: PLAN-CORE-001
  task_ref: TASK-1001
  title: "products:batch — приём каталога"
  depends_on: []
  produces:
    - src/core/api/products_batch.py
    - tests/test_products_batch.py
  contracts:
    - contracts/http/core.openapi.yaml#/paths/~1products:batch/post
  acceptance:
    - Принимает массив Product; идемпотентность, частичные успехи
  checklist:
    - Уточнить/подтвердить OpenAPI при необходимости
    - Реализовать эндпоинт и тесты
```

```yaml
step:
  id: PLAN-CORE-002
  task_ref: TASK-1002
  title: "offers:batch — SKU"
  depends_on: [PLAN-CORE-001]
  produces:
    - src/core/api/offers_batch.py
    - tests/test_offers_batch.py
  contracts:
    - contracts/http/core.openapi.yaml#/paths/~1offers:batch/post
  acceptance:
    - Offer с product_id и sku; идемпотентность
  checklist:
    - Реализация и тесты
```

```yaml
step:
  id: PLAN-CORE-003
  task_ref: TASK-1003
  title: "prices:batch — цены"
  depends_on: [PLAN-CORE-002]
  produces:
    - src/core/api/prices_batch.py
    - tests/test_prices_batch.py
  contracts:
    - contracts/http/core.openapi.yaml#/paths/~1prices:batch/post
  acceptance:
    - price_type/amount валидны; частичные успехи
```

```yaml
step:
  id: PLAN-CORE-004
  task_ref: TASK-1004
  title: "stocks:batch — остатки"
  depends_on: [PLAN-CORE-003]
  produces:
    - src/core/api/stocks_batch.py
    - tests/test_stocks_batch.py
  contracts:
    - contracts/http/core.openapi.yaml#/paths/~1stocks:batch/post
```

```yaml
step:
  id: PLAN-CORE-005
  task_ref: TASK-1005
  title: "GET /orders — дельта updated_since"
  depends_on: []
  produces:
    - src/core/api/orders_list.py
    - tests/test_orders_list.py
  contracts:
    - contracts/http/core.openapi.yaml#/paths/~1orders/get
  acceptance:
    - Возвращает дельту; X-Next-Updated-Since; фильтры status/channel
```

```yaml
step:
  id: PLAN-CORE-006
  task_ref: TASK-1013
  title: "Middleware идемпотентности (Idempotency-Key, 72ч)"
  depends_on: []
  produces:
    - src/core/mw/idempotency.py
    - tests/test_idempotency_mw.py
  contracts:
    - specs/15_platform-core-api.md#Идемпотентность
  acceptance:
    - Повтор с тем же ключом/телом → прежний ответ; иначе 409
```
