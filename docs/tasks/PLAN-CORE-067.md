---
id: PLAN-CORE-067
repo: 1sell-platform
title: Серверная корзина: гостевой токен и мердж при логине
type: feature
priority: P1
size: S
plan_ref: PLAN-CORE-067
spec_refs:
  - specs/16_platform-identity-auth.md
contracts:
  - contracts/http/core.openapi.yaml
acceptance:
  - HttpOnly Secure SameSite cookie с guest_token создаётся при первом обращении
  - При логине корзина guest_token мержится с корзиной user_id по правилам (qty суммируется)
  - Тесты на мердж и безопасность cookie
checklist:
  - [ ] Cookie middleware
  - [ ] Merge-сервис и тесты
status: backlog
---



