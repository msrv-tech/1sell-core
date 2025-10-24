---
id: PLAN-CORE-092
repo: 1sell-platform
title: Checkout: POST /orders (гостевой + авторизованный), серверные валидации
type: feature
priority: P0
size: L
plan_ref: PLAN-CORE-092
spec_refs:
  - contracts/http/core.openapi.yaml#/paths/~1orders
  - contracts/http/core.openapi.yaml#/components/schemas/Order
contracts:
  - contracts/http/core.openapi.yaml#v0.1.29
acceptance:
  - Создание заказа из серверной корзины: валидируем адрес, email, phone
  - Поддержка гостя (guest_token) и авторизованного пользователя (merge корзины)
  - Пошаговые статусы: draft -> created -> payment_pending -> paid/failed -> canceled
  - Возврат Order с totals, позицией, статусом, ссылками на оплату (если нужно)
checklist:
  - [ ] DTO заказа и маппинг из Cart
  - [ ] Валидации и консистентность остатков/цен (ETag/version)
  - [ ] Hooks на смену статуса (email, webhooks далее)
  - [ ] Тесты e2e на создание в dev-режиме
status: backlog
---


