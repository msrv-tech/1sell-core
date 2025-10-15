---
id: PLAN-CORE-074
repo: 1sell-platform
title: Catalog API: добавить цену в /catalog/offers и min_price в /catalog/products
type: feature
priority: P0
size: M
plan_ref: PLAN-CORE-074
spec_refs:
  - specs/15_platform-core-api.md
contracts:
  - contracts/http/core.openapi.yaml#v0.1.8
acceptance:
  - /catalog/offers возвращает OfferPublic.price по retail на текущую дату
  - /catalog/products возвращает ProductPublic.min_price по оферам
  - Кэш: Cache-Control public,max-age=60; ETag поддержан
checklist:
  - [ ] Репозитории цен: выбор актуальной цены (valid_from/valid_to)
  - [ ] Обогащение DTO и мапперы
  - [ ] Тесты API
status: backlog
---
