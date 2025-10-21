---
id: PLAN-CORE-085
repo: 1sell-platform
title: CORE — Токены: выдача, ротация refresh, отзыв
plan_ref: PLAN-CORE-085
status: completed
---

### Задача
Внедрить схему access/refresh: JWT 15 мин и refresh 30 дней с ротацией и отзывом.

### Требования
- Таблица `refresh_tokens`: id, user_id, token_hash, family_id, revoked_at, expires_at, created_at.
- /auth/login|confirm — выдача пары; /auth/refresh — ротация с отзывом старого.
- /auth/logout — отзыв текущего refresh; глобальный отзыв по family_id при компрометации.

### Acceptance
- Ротация работает; повторное использование старого refresh даёт 401 и отзыв всей family.

