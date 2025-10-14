---
id: PLAN-CORE-068
repo: 1sell-platform
title: Серверная корзина: промокоды/скидки (каркас)
type: feature
priority: P2
size: M
plan_ref: PLAN-CORE-068
spec_refs:
  - specs/15_platform-core-api.md
contracts:
  - contracts/http/core.openapi.yaml
acceptance:
  - Эндпоинт POST /cart/apply-coupon применяет купон и пересчитывает сумму
  - Валидации ошибок (истёк, не найден, условия не выполнены)
  - Тесты позитив/негатив
checklist:
  - [ ] Контракты
  - [ ] Реализация и тесты
status: backlog
---



