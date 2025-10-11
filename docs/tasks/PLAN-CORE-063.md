---
id: PLAN-CORE-063
repo: 1sell-platform
title: Эмулятор оплаты: статусы и уведомления для фронта
type: chore
priority: P2
size: S
plan_ref: PLAN-CORE-063
spec_refs:
  - specs/15_platform-core-api.md
contracts:
  - contracts/http/core.openapi.yaml
acceptance:
  - Отдаём статус платежа и уведомляем фронт (polling/webhook/mock)
checklist:
  - [ ] Endpoint статуса оплаты; mock уведомления
---


