---
id: PLAN-CORE-094
repo: 1sell-platform
title: Guest UX: magic-link/OTP после оплаты, гостевая ссылка на заказ
type: feature
priority: P2
size: M
plan_ref: PLAN-CORE-094
spec_refs:
  - contracts/http/core.openapi.yaml#/paths/~1orders
contracts:
  - contracts/http/core.openapi.yaml#v0.1.29
acceptance:
  - После оплаты: отправка magic-link на email или OTP на телефон для создания аккаунта
  - Подпись гостевой ссылки на заказ (signed-link, TTL), просмотр статуса без кабинета
  - Распознавание повторной покупки по email/телефону (rate-limit, privacy)
checklist:
  - [ ] Сервис links/tokens с TTL и подписями (JWTS/JWE)
  - [ ] Встроенные уведомления (email/SMS) dev-режим
  - [ ] Тесты
status: backlog
---


