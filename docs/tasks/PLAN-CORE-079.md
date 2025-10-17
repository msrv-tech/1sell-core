---
id: PLAN-CORE-079
repo: 1sell-platform
title: Типы продуктов, атрибуты и фасеты каталога
type: feature
priority: P0
size: L
plan_ref: PLAN-CORE-079
spec_refs:
  - specs/15_platform-core-api.md
contracts:
  - contracts/http/core.openapi.yaml#v0.1.13
acceptance:
  - Сущности: product_types, attribute_definitions, variant_axes
  - Валидация записей по JSON Schema, уникальность вариантов по осям
  - GET /catalog/facets возвращает корректные бакеты
checklist:
  - [ ] Миграции и модели
  - [ ] Валидация на запись
  - [ ] Фасеты и индексы
status: backlog
---
