---
id: PLAN-CORE-070
repo: 1sell-platform
title: Купоны: схема БД и базовые индексы
type: feature
priority: P1
size: S
plan_ref: PLAN-CORE-070
spec_refs:
  - specs/15_platform-core-api.md
contracts:
  - contracts/http/core.openapi.yaml
acceptance:
  - Alembic миграция: таблица coupons (code unique per tenant), поля validity/usage limits
  - Индексы по (tenant_id, code), TTL/даты
  - Тесты миграции проходят
checklist:
  - [ ] Alembic миграция и модели
  - [ ] Индексы/констрейнты
  - [ ] Тесты миграции
status: backlog
---



