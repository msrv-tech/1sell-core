# План реализации

Ниже — атомарные шаги (≤ 2–3 часа каждый). Выполняем сверху вниз.

```yaml
step:
  id: PLAN-001
  title: Базовый каркас API /v1/orders
  depends_on: []
  produces:
    - src/app/orders/__init__.py
    - src/app/orders/routes.py
    - tests/test_orders_routes.py
  contracts:
    - contracts/http/repo-a.openapi.yaml#/paths/~1v1~1orders/get
  acceptance:
    - GET /v1/orders возвращает 200 и пустой массив []
    - Линтеры и тесты проходят
  checklist:
    - Сгенерировать маршруты из OpenAPI или набросать вручную
    - Добавить пустую реализацию и тест на 200/[]
```

```yaml
step:
  id: PLAN-002
  title: POST /v1/orders (создание)
  depends_on: [PLAN-001]
  produces:
    - src/app/orders/usecases/create_order.py
    - tests/test_create_order.py
  contracts:
    - contracts/http/repo-a.openapi.yaml#/paths/~1v1~1orders/post
  acceptance:
    - 201 + JSON по dto/order.yaml
    - Валидация обязательных полей; 400 для ошибок
  checklist:
    - Реализовать use-case
    - Добавить тесты на 201 и 400
```


