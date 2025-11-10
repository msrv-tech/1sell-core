---
id: PLAN-CORE-097
repo: 1sell-platform
title: Платёжный прокси‑шлюз (CORE): API, БД, вебхуки, интерфейс коннекторов
type: feature
priority: P0
size: L
plan_ref: PLAN-CORE-097
spec_refs:
  - specs/10_1sell-platform.md
  - specs/15_platform-core-api.md
contracts:
  - contracts/http/core.openapi.yaml (добавить раздел /payments/*)
acceptance:
  - Реализован серверный платёжный прокси с единым API для витрины/BFF: создание intent, редирект/3DS, подтверждение, webhook, статусы
  - Таблицы БД: payments, payment_events, payment_refunds; хранение provider_payload (JSON), audit/идемпотентность, без PII карточных данных
  - Поддержаны статусы intent: created, pending, requires_action, succeeded, failed, cancelled, refunded
  - Идемпотентность write‑операций по заголовку Idempotency-Key; безопасная повторяемость
  - Вебхуки от провайдеров принимаются на /payments/webhook/{provider}; подпись проверяется, событие коррелируется с intent
  - Эмуляторный коннектор dev для локальной оплаты; реальных провайдеров пока нет
  - Метрики/логирование: количество, p95, ошибки, статусы; алёрты на несоответствия webhook↔intent
  - Тесты: unit (state machine, валидация), интеграция (webhook, идемпотентность), e2e (intent→redirect→webhook→succeeded)
checklist:
  - [ ] Дизайн модели
        - Таблица payments(id, order_id, amount, currency, provider, provider_intent_id, status, client_secret|null, metadata jsonb, provider_payload jsonb, created_at, updated_at)
        - Таблица payment_events(payment_id, event_type, provider_event_id, payload jsonb, created_at)
        - Таблица payment_refunds(id, payment_id, amount, status, provider_refund_id, payload jsonb, created_at, updated_at)
        - Индексы: (order_id), (provider, provider_intent_id), (status), timestamps; FK; ограничения валюты/суммы
  - [ ] Контракты API (/payments/*)
        - POST /payments/intents — создать intent по order_id/amount/currency, вернуть next_action (redirect_url/client_secret)
        - GET  /payments/intents/{id} — получить статус intent
        - POST /payments/intents/{id}/cancel — отменить intent
        - POST /payments/refunds — создать возврат по payment_id/amount
        - GET  /payments/refunds/{id} — получить статус возврата
        - POST /payments/webhook/{provider} — вход для событий провайдеров
        - Cхемы: PaymentIntent{...}, PaymentIntentCreate, PaymentIntentStatus, PaymentRefund, PaymentRefundCreate, NextAction
        - Заголовок Idempotency-Key для write; ошибки по ErrorResponse
  - [ ] Интерфейс коннектора
        - Протокол Python/интерфейс: create_intent, cancel_intent, create_refund, parse_webhook, verify_signature
        - Маппинг статусов провайдера → наши статусы; нормализация валют; округление
        - Dev‑коннектор: redirect мок, succeed/fail через параметр, mock‑webhook
  - [ ] Вебхуки/безопасность
        - Проверка подписи (секрет/сертификат по провайдеру), защита от повторов, дедупликация событий
        - Корреляция webhook→payment по provider_intent_id; идемпотентное применение
  - [ ] Интеграция с заказом
        - Ссылка payment_id в заказе; хук обновляет статус заказа при succeeded/failed/cancelled/refunded
        - Эмулятор оплаты из /checkout использует intent→redirect→webhook сценарий
  - [ ] Наблюдаемость
        - Логи структурированные; метрики (intents_created, succeeded, failed, refunds_*), latency; dashboards/алёрты
  - [ ] Тесты и доки
        - Unit/integration/e2e; README для коннекторов (как реализовать provider)
        - Swagger/OAS обновлён; примеры ответов next_action (redirect/client_secret)
status: backlog
---


