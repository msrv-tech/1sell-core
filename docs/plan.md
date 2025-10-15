# План реализации

Ниже — атомарные шаги (≤ 2–3 часа каждый). Выполняем сверху вниз.

```yaml
step:
  id: PLAN-CORE-070
  title: Купоны: схема БД и базовые индексы
  task_ref: PLAN-CORE-070
  depends_on: []
  produces: []
  acceptance: []
```

```yaml
step:
  id: PLAN-CORE-071
  title: Купоны: бизнес-валидации и правила применения
  task_ref: PLAN-CORE-071
  depends_on: []
  produces: []
  acceptance: []
```

```yaml
step:
  id: PLAN-CORE-072
  title: Купоны: интеграция с /cart/apply-coupon и тесты API
  task_ref: PLAN-CORE-072
  depends_on: []
  produces: []
  acceptance: []
```

```yaml
step:
  id: PLAN-CORE-073
  title: Celery для фоновых задач и периодиков (TTL/очистка/cart, экспорты)
  task_ref: PLAN-CORE-073
  depends_on: []
  produces: []
  acceptance: []
```
