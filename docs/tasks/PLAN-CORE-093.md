---
id: PLAN-CORE-093
repo: 1sell-platform
title: Платёжный эмулятор и статусы оплат, Idempotency-Key
type: feature
priority: P1
size: M
plan_ref: PLAN-CORE-093
spec_refs:
  - contracts/http/core.openapi.yaml#/paths/~1orders
contracts:
  - contracts/http/core.openapi.yaml#v0.1.29
acceptance:
  - Эмуляция платёжного провайдера: create_payment, confirm, fail
  - Идемпотентность запросов на оплату (Idempotency-Key)
  - Обновление статусов Order и Payment; webhooks-псевдо-коллбеки
checklist:
  - [ ] API внутреннее /dev/payments/*
  - [ ] Статусы оплат и транзакции
  - [ ] Тесты e2e
status: backlog
---


