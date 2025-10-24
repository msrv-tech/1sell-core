# План реализации

Ниже — атомарные шаги (≤ 2–3 часа каждый). Выполняем сверху вниз.

```yaml
step:
  id: PLAN-CORE-092
  title: Checkout: POST /orders (гостевой + авторизованный), серверные валидации
  task_ref: PLAN-CORE-092
  depends_on: []
  produces: []
  acceptance: []
```

```yaml
step:
  id: PLAN-CORE-093
  title: Платёжный эмулятор и статусы оплат, Idempotency-Key
  task_ref: PLAN-CORE-093
  depends_on: []
  produces: []
  acceptance: []
```

```yaml
step:
  id: PLAN-CORE-094
  title: Guest UX: magic-link/OTP после оплаты, гостевая ссылка на заказ
  task_ref: PLAN-CORE-094
  depends_on: []
  produces: []
  acceptance: []
```
