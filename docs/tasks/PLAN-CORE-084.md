---
id: PLAN-CORE-084
repo: 1sell-platform
title: CORE — OAuth Google/VK без заглушек
plan_ref: PLAN-CORE-084
status: completed
---

### Задача
Реализовать полный OAuth‑поток для Google и VK: `/auth/oauth/{provider}/start|callback`.

### Требования
- Провайдеры: google, vk. Конфиг: client_id/secret, redirect_uri.
- Создание/линкование аккаунта: по подтверждённому email, иначе — запрос подтверждения.
- Защита от CSRF (state), обработка ошибок провайдера.

### Acceptance
- Успешный вход/линковка для обоих провайдеров; возврат в витрину с сессией.

