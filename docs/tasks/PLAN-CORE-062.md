---
id: PLAN-CORE-062
repo: 1sell-platform
title: /orders фильтры для аккаунта (по user/датам/статусу)
type: feature
priority: P1
size: S
plan_ref: PLAN-CORE-062
spec_refs:
  - specs/15_platform-core-api.md
contracts:
  - contracts/http/core.openapi.yaml#/paths/~1orders/get
acceptance:
  - Фильтры user_id/date_from/date_to/status реализованы и задокументированы
checklist:
  - [x] Репозиторий/хэндлер, контрактные тесты
---


