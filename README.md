Интеграция плана в рабочее репо

Скопируйте файлы из этого каталога в корень рабочего репозитория:

- docs/plan.md — список шагов (YAML-блоки)
- docs/.planstate.json — состояние выполнения
- scripts/continue_by_plan.py — выбор следующего шага и генерация задачи
- .cursor/rules.md — правила для Cursor (только локальная реализация по шагу)
- Makefile фрагменты — цели plan.next и verify

Далее:
1) В чате Cursor пишите: «продолжай реализацию по плану docs/plan.md»
2) Либо запускайте: make plan.next, затем следуйте docs/tasks/PLAN-XXXX.md

Примеры полезны для быстрой проверки контрактов:

- Пример продуктов: docs/examples/products.json
- Пример заказов: docs/examples/orders.json


