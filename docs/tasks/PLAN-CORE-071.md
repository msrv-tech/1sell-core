---
id: PLAN-CORE-071
repo: 1sell-platform
title: Купоны: бизнес-валидации и правила применения
type: feature
priority: P1
size: M
plan_ref: PLAN-CORE-071
spec_refs:
  - specs/15_platform-core-api.md
contracts:
  - contracts/http/core.openapi.yaml
acceptance:
  - Правила: дата начала/окончания, max_uses/global, per_user_limit, min_order_total
  - Поддержка типов: percent/fixed; ограничение по SKU/категориям (каркас)
  - Unit-тесты валидаторов
checklist:
  - [ ] Валидаторы/сервис применения
  - [ ] Тесты позитив/негатив
status: backlog
---



