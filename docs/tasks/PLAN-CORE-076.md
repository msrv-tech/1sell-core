---
id: PLAN-CORE-076
repo: 1sell-platform
title: Медиа: attach/delete, GC неиспользуемых, ресайз воркер
type: feature
priority: P1
size: M
plan_ref: PLAN-CORE-076
spec_refs:
  - specs/10_1sell-platform.md
contracts:
  - contracts/http/core.openapi.yaml#v0.1.10
acceptance:
  - POST /admin/media/attach|delete работают по контракту
  - Планировщик удаляет осиротевшие объекты из бакета
  - Ресайз воркер генерирует превью; UI получает primary_image_url
checklist:
  - [ ] Attach/Delete
  - [ ] GC неиспользуемых
  - [ ] Ресайз (миниатюры)
status: backlog
---
