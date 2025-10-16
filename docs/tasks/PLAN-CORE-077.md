---
id: PLAN-CORE-077
repo: 1sell-platform
title: Catalog API: медиа у оферов (images/videos) и primary_image у продуктов
type: feature
priority: P0
size: M
plan_ref: PLAN-CORE-077
spec_refs:
  - specs/15_platform-core-api.md
contracts:
  - contracts/http/core.openapi.yaml#v0.1.12
acceptance:
  - /catalog/offers возвращает images[]/videos[] для каждого варианта
  - /catalog/products возвращает primary_image_url
  - Кеш: Cache-Control public,max-age=60; ETag поддержан
checklist:
  - [ ] Репозитории медиа и выборка
  - [ ] Мапперы DTO
  - [ ] Тесты API
status: backlog
---
