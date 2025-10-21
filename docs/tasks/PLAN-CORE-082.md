---
id: PLAN-CORE-082
repo: 1sell-platform
title: CORE — Реализовать мета‑эндпоинт /meta/auth-config
plan_ref: PLAN-CORE-082
status: completed
---

### Задача
Добавить публичный эндпоинт `GET /meta/auth-config` для headless‑витрины. Возвращает режим авторизации и включённые провайдеры.

### Требования
- Схема `AuthConfig` из OAS 0.1.20: `auth_mode`, `oauth_providers[]`, `access_ttl_seconds`, `refresh_ttl_seconds`.
- Кэширование ответа на 60 секунд (HTTP Cache-Control) и быстрый путь в памяти.
- Значения из конфигурации ядра (.env/конфиг сервиса). По умолчанию: auth_mode=otp, providers=[google,vk], access=900, refresh=2592000.

### Acceptance
- `GET /meta/auth-config` возвращает корректный JSON и кэш‑заголовки.
- Изменение конфигурации отражается в ответе.

