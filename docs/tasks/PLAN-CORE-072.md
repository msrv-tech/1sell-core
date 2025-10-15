---
id: PLAN-CORE-072
repo: 1sell-platform
title: Купоны: интеграция с /cart/apply-coupon и тесты API
type: feature
priority: P1
size: M
plan_ref: PLAN-CORE-072
spec_refs:
  - specs/15_platform-core-api.md
contracts:
  - contracts/http/core.openapi.yaml
acceptance:
  - /cart/apply-coupon читает купон из БД, валидирует, применяет скидку в ответе
  - Ошибки: 404 (не найден), 400 (условия/сроки/лимиты нарушены)
  - Тесты API позитив/негатив
checklist:
  - [ ] Интеграция сервисов купонов в Cart
  - [ ] Тесты API
status: backlog
---



