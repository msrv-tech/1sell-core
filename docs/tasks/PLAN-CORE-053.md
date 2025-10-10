---
id: PLAN-CORE-053
repo: 1sell-platform
title: Регистрация по email: API и подтверждение
type: feature
priority: P1
size: M
plan_ref: PLAN-CORE-053
spec_refs:
  - specs/16_platform-identity-auth.md
contracts:
  - specs/15_platform-core-api.md
acceptance:
  - Эндпоинт signup(email,password); письмо с кодом; подтверждение; метрики
checklist:
  - [ ] Таблицы users/email_verifications
  - [ ] POST /auth/signup, POST /auth/confirm
---


