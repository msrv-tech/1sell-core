---
id: PLAN-CORE-073
repo: 1sell-platform
title: Celery для фоновых задач и периодиков (TTL/очистка/cart, экспорты)
type: chore
priority: P1
size: M
plan_ref: PLAN-CORE-073
spec_refs:
  - specs/15_platform-core-api.md
contracts:
  - contracts/http/core.openapi.yaml
acceptance:
  - Интеграция Celery + Redis (или RabbitMQ) в compose; healthchecks
  - Beat для периодиков: очистка просроченных корзин/задачи экспорта
  - Логи JSON + метрики задач
checklist:
  - [ ] Docker compose сервисы worker/beat
  - [ ] Конфигурация и стартовые задачи
  - [ ] Документация по локальному запуску
status: backlog
---



