---
id: PLAN-CORE-060
repo: 1sell-platform
title: Эмулятор оплаты: callback статусов + связка заказа
type: feature
priority: P1
size: M
plan_ref: PLAN-CORE-060
spec_refs:
  - specs/15_platform-core-api.md
contracts:
  - contracts/http/core.openapi.yaml
acceptance:
  - Эмулятор отправляет callback; заказ обновляется; UI видит новый статус
checklist:
  - [ ] Endpoint callback и обновление заказа
---


