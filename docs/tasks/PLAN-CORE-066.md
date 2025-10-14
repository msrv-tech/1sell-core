---
id: PLAN-CORE-066
repo: 1sell-platform
title: Серверная корзина: публичный API (/cart, /cart/items)
type: feature
priority: P1
size: M
plan_ref: PLAN-CORE-066
spec_refs:
  - specs/15_platform-core-api.md
  - specs/16_platform-identity-auth.md
contracts:
  - contracts/http/core.openapi.yaml
acceptance:
  - Реализованы эндпоинты: GET /cart, POST /cart/items (add/update), PATCH /cart/items/{offer_id}, DELETE /cart/items/{offer_id}
  - Идемпотентность: ключ по позиции (cart_id+offer_id) и ETag/If-Match
  - Валидация остатков/цен при каждом изменении, пересчёт итогов
  - Тесты API + negative cases
checklist:
  - [ ] Черновики контрактов (OAS)
  - [ ] Реализация эндпоинтов
  - [ ] Тесты
status: backlog
---



