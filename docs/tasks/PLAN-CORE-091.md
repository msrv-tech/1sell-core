---
id: PLAN-CORE-091
repo: 1sell-platform
title: Корзина: cookie-first с HttpOnly, guest_token и fallback cart_id
type: feature
priority: P0
size: M
plan_ref: PLAN-CORE-091
spec_refs:
  - contracts/http/core.openapi.yaml#Cart
  - contracts/http/core.openapi.yaml#/paths/~1cart
  - contracts/http/core.openapi.yaml#/paths/~1cart~1items
contracts:
  - contracts/http/core.openapi.yaml#v0.1.28
acceptance:
  - Ядро выставляет HttpOnly cookie для гостя при создании корзины (SameSite=Lax, Secure)
  - Все cart-ручки поддерживают cart_id как query-параметр (fallback)
  - Мёрдж корзины гостя в пользовательскую при логине; консистентные totals/version
  - Заголовки rate-limit и idempotency соблюдаются
checklist:
  - [x] Cookie middleware/фильтр для guest_token/cart_id
  - [x] Обновить CRUD корзины на поддержку cart_id param
  - [x] Логика merge при логине, конфликты версий
  - [x] Тесты: без cookies, с cookies, merge
status: completed
---


