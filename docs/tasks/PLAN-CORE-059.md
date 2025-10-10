---
id: PLAN-CORE-059
repo: 1sell-platform
title: Поддержка фронта: довести POST /orders и ошибки по OAS
type: chore
priority: P1
size: S
plan_ref: PLAN-CORE-059
spec_refs:
  - specs/15_platform-core-api.md
contracts:
  - contracts/http/core.openapi.yaml
acceptance:
  - Корректные коды/схемы ошибок при валидации/конфликтах; контрактные тесты
checklist:
  - [ ] Проверка/исправления хэндлеров; тесты
---


