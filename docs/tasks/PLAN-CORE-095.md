---
id: PLAN-CORE-095
repo: 1sell-platform
title: Address autocomplete (DaData) — конфиг и прокси эндпоинт
type: feature
priority: P0
size: M
plan_ref: PLAN-CORE-095
spec_refs:
  - specs/10_1sell-platform.md
contracts:
  - contracts/http/core.openapi.yaml#/paths/~1meta~1address-config/get
  - contracts/http/core.openapi.yaml#/paths/~1utils~1address~1suggest/get
acceptance:
  - GET /meta/address-config возвращает enabled/provider/country из конфигурации (по умолчанию enabled=true, provider=dadata, country=RU)
  - GET /utils/address/suggest проксирует запросы к DaData Suggest с маппингом в AddressSuggestion[], без утечки ключей на клиент
  - Секреты в .env: DADATA_API_KEY, DADATA_SECRET; тайм-ауты/ретраи/лимиты конфигурируемые
  - Встроенный rate-limit per-IP/tenant; заголовки RateLimit-* выставляются по контракту
  - Кэширование LRU (q+country) 60 сек; защита от abuse (min length, QPS)
  - Логи/метрики: счётчики запросов/ошибок/429, p95; не логировать PII
  - Тесты: unit (маппинг), интеграция (таймаут/ретрай), e2e (сквозной happy‑path)
checklist:
  - [ ] Конфиг: ADDRESS_AUTOCOMPLETE_ENABLED, ADDRESS_AUTOCOMPLETE_PROVIDER=dadata, ADDRESS_DEFAULT_COUNTRY=RU
  - [ ] Секреты: DADATA_API_KEY, DADATA_SECRET (+ DADATA_TIMEOUT_MS, DADATA_BASE_URL)
  - [ ] Эндпоинт GET /meta/address-config
  - [ ] Эндпоинт GET /utils/address/suggest (валидация q, limit, country)
  - [ ] Клиент DaData + маппинг ответа в AddressSuggestion
  - [ ] Rate limit + заголовки RateLimit-*
  - [ ] Кэширование LRU и защита от бурстов (debounce server-side)
  - [ ] Логи/метрики; трейсинг
  - [ ] Тесты unit/integration/e2e
status: backlog
---


