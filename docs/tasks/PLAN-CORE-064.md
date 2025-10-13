---
id: PLAN-CORE-064
repo: 1sell-platform
title: Dev: наполнение демо‑данными + reset для e2e
type: chore
priority: P1
size: M
plan_ref: PLAN-CORE-064
spec_refs:
  - specs/10_1sell-platform.md
contracts:
  - contracts/http/core.openapi.yaml
acceptance:
  - Есть стабильный набор демо данных (products/offers/prices/stocks, sample orders)
  - Команда `make dev.seed` и публичный dev‑endpoint `POST /dev/seed` (204)
  - Сброс через `POST /dev/reset` (204)
  - В контрактах добавлены примеры DTO (p-100, p-100-s/m) для e2e фронта
checklist:
  - [ ] Реализовать сидер и reset (dev only), защитить от prod
  - [ ] Обновить OpenAPI (`/dev/seed`, `/dev/reset`)
  - [ ] Примеры в схемах Product/Offer/Price/Stock для тестов
---


