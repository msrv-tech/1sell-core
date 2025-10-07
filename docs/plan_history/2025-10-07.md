# План реализации

Ниже — атомарные шаги (≤ 2–3 часа каждый). Выполняем сверху вниз.

```yaml
step:
  id: PLAN-CORE-017
  title: Репозитории каталога (products/offers/prices/stocks)
  task_ref: TASK-2012
  depends_on: []
  produces: []
  acceptance: []
```

```yaml
step:
  id: PLAN-CORE-018
  title: API: GET /api/v1/products (delta)
  task_ref: TASK-2013
  depends_on: []
  produces: []
  acceptance: []
```

```yaml
step:
  id: PLAN-CORE-019
  title: API: GET /api/v1/orders — фильтры и пагинация
  task_ref: TASK-2014
  depends_on: []
  produces: []
  acceptance: []
```

```yaml
step:
  id: PLAN-CORE-020
  title: Синхронизация контрактов (OpenAPI/DTO) с реализованным API
  task_ref: TASK-2015
  depends_on: []
  produces: []
  acceptance: []
```

```yaml
step:
  id: PLAN-CORE-021
  title: Нагрузочные smoke‑тесты для батчей
  task_ref: TASK-2016
  depends_on: []
  produces: []
  acceptance: []
```

```yaml
step:
  id: PLAN-CORE-022
  title: CI: Postgres service + alembic upgrade head
  task_ref: TASK-2017
  depends_on: []
  produces: []
  acceptance: []
```

```yaml
step:
  id: PLAN-CORE-023
  title: POST /api/v1/orders — создание заказа
  depends_on: []
  produces: []
  acceptance: []
```

```yaml
step:
  id: PLAN-CORE-024
  title: PATCH /api/v1/orders/statuses:batch — обновление статусов
  depends_on: []
  produces: []
  acceptance: []
```

```yaml
step:
  id: PLAN-CORE-025
  title: API-ключи/роли: auth middleware
  depends_on: []
  produces: []
  acceptance: []
```

```yaml
step:
  id: PLAN-CORE-026
  title: Rate limiting и защита от бурста
  depends_on: []
  produces: []
  acceptance: []
```

```yaml
step:
  id: PLAN-CORE-027
  title: Метрики/трейсинг по ключевым эндпоинтам
  depends_on: []
  produces: []
  acceptance: []
```

```yaml
step:
  id: PLAN-CORE-028
  title: Курсорная пагинация для orders
  depends_on: []
  produces: []
  acceptance: []
```
