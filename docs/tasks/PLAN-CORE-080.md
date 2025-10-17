---
id: PLAN-CORE-080
repo: 1sell-platform
title: Иерархические категории: схема, дерево и выборка фасетов
type: feature
priority: P0
size: M
plan_ref: PLAN-CORE-080
spec_refs:
  - specs/15_platform-core-api.md
contracts:
  - contracts/http/core.openapi.yaml#v0.1.15
acceptance:
  - Схема категорий с parent_id/slug/path, индексы и миграции
  - GET /catalog/categories и /catalog/categories/tree работают
  - /catalog/facets учитывает category по иерархии
checklist:
  - [ ] Модели и миграции категорий
  - [ ] Построение дерева и кэши
  - [ ] Интеграция с фасетами
status: backlog
---
