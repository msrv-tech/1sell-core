---
id: PLAN-CORE-065
repo: 1sell-platform
title: Серверная корзина: схема БД (draft orders)
type: feature
priority: P1
size: M
plan_ref: PLAN-CORE-065
spec_refs:
  - specs/15_platform-core-api.md
  - specs/16_platform-identity-auth.md
contracts:
  - contracts/http/core.openapi.yaml
acceptance:
  - Созданы таблицы carts (или orders со status=draft) и cart_items с RLS
  - Поля: cart(id,user_id?,guest_token?,version,tenant_id,created_at,updated_at)
  - Поля: cart_items(cart_id,offer_id,qty,price_snapshot?,tenant_id)
  - Alembic миграции, индексы, FK; тесты миграций проходят
checklist:
  - [ ] Alembic миграция
  - [ ] Индексы и ограничения
  - [ ] Тесты миграций
status: backlog
---



