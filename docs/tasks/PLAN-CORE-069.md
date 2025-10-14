---
id: PLAN-CORE-069
repo: 1sell-platform
title: Серверная корзина: TTL/очистка и наблюдаемость
type: chore
priority: P2
size: S
plan_ref: PLAN-CORE-069
spec_refs:
  - specs/15_platform-core-api.md
contracts:
  - contracts/http/core.openapi.yaml
acceptance:
  - TTL корзин 30 дней; периодическая очистка фоновой задачей
  - Метрики: carts total/active, items avg, merges, coupon apply, errors
  - Логи JSON; алерты по ошибкам API
checklist:
  - [ ] Фоновая задача очистки
  - [ ] Метрики и алерты
status: backlog
---



