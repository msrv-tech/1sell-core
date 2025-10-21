---
id: PLAN-CORE-081
repo: 1sell-platform
title: Спринт CORE — Аутентификация и личный кабинет
plan_ref: PLAN-CORE-081
status: completed
---

## Цели
- Реализовать вход/регистрацию по email через одноразовый код (OTP) с доставкой на почту.
- Убрать заглушки/фолбэки OAuth, добавить полноценные провайдеры Google и VK.
- Определить сроки жизни токенов, внедрить refresh-токены и ротацию.
- Подготовить API для кабинета: /auth/signup, /auth/confirm, /auth/login, /auth/refresh, /auth/logout, /auth/me.

## Обязательные требования
- Email: при вводе email отправлять код подтверждения (6 цифр, TTL 10 минут), попытки ограничены, анти-брутфорс (rate-limit, lockout).
- Регистрация завершается только после успешного подтверждения кода.
- Логин по email: если аккаунт существует — запрашивать пароль либо одноразовый код (по флагу конфигурации), текущий релиз — OTP-first.
- OAuth Google/VK: полноценный redirect flow, хранение provider_id, связка с существующим аккаунтом по подтверждённой почте.
- Access токен: JWT, срок жизни 15 минут. Refresh токен: срок жизни 30 дней, ротация, отзыв по списку (token family) в БД.
- Все сроки и параметры в конфиге; по умолчанию в dev как указано выше.

## Эндпоинты (OAS 0.1.19)
- POST /auth/signup — инициировать регистрацию (email), отсылка OTP
- POST /auth/confirm — подтвердить OTP
- POST /auth/login — вход (email+OTP или пароль)
- POST /auth/oauth/{provider}/start, /callback — OAuth Google/VK
- POST /auth/refresh — обновить access токен
- POST /auth/logout — отозвать refresh токен
- GET  /auth/me — профиль текущего пользователя

## Данные и хранение
- Таблица users: id, email, email_confirmed_at, password_hash (nullable при OTP-only), created_at
- Таблица oauth_accounts: user_id, provider (google|vk), provider_user_id, created_at
- Таблица refresh_tokens: id, user_id, token_hash, family_id, revoked_at, expires_at, created_at
- Таблица email_otps: email, code_hash, expires_at, attempts_left, created_at

## Безопасность
- Хранить только хэши (паролей/кодов/токенов) с солью.
- Ограничить количество запросов OTP на email/IP.
- CORS и SameSite для cookie (если cookie-mode), CSRF защита для сессий.

## Acceptance
- Успешная регистрация по email с получением кода и подтверждением.
- Успешный вход через Google и VK без заглушек; аккаунт создаётся/линкуется.
- Access истекает через 15 минут; refresh — через 30 дней; refresh-ротация работает; отзыв делает refresh непригодным.
- /auth/me возвращает данные пользователя; logout завершает сессию (refresh становится недействительным).

## Не входит (отложено)
- MFA TOTP/SMS, устройства, подозрительные логины, CAPTCHA — вне этого спринта.


