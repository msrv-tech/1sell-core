---
id: PLAN-CORE-083
repo: 1sell-platform
title: CORE — Email OTP: генерация, хранение, подтверждение
plan_ref: PLAN-CORE-083
status: completed
---

### Задача
Реализовать поток входа/регистрации через одноразовый код (OTP) на email.

### Требования
- Таблица `email_otps`: email, code_hash, expires_at (10 мин), attempts_left (нач. 5), created_at.
- POST `/auth/signup`: отправка кода, rate‑limit по email/IP.
- POST `/auth/confirm`: проверка кода, подтверждение email, создание пользователя при отсутствии.
- Блокировка после исчерпания попыток; повторная отправка — не чаще 1 раза в 60 сек.

### Acceptance
- Успешная регистрация и вход через OTP; неверный/просроченный код даёт 400.

