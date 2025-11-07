---
id: PLAN-CORE-096
repo: 1sell-platform
title: Адресная книга пользователя — хранение и CRUD API
type: feature
priority: P0
size: M
plan_ref: PLAN-CORE-096
spec_refs:
  - specs/10_1sell-platform.md
contracts:
  - contracts/http/core.openapi.yaml (расширить новыми схемами/эндпоинтами)
acceptance:
  - В БД создана таблица user_addresses со связью на user_id/tenant_id и полями адреса
  - Реализован CRUD API для авторизованного пользователя: GET /account/addresses, POST, PATCH/PUT, DELETE
  - Поля адреса включают display и структурированные: country, postal_code, region, city, street, house, block, apartment + meta (fias_id, kladr_id, geo_lat, geo_lon)
  - Флаг default (по одному дефолтному адресу на пользователя), last_used_at автообновляется при выборе в чекауте
  - Валидация входа; анти‑абьюз (лимит адресов на пользователя, например 50)
  - Совместимость с автоподсказками: при наличии fias/kladr сохраняются в meta; без утечки секретов
  - Тесты: миграция, unit на валидации, интеграция CRUD, права доступа (только владелец)
checklist:
  - [ ] Миграция БД: таблица user_addresses (id, user_id, tenant_id, display, country, postal_code, region, city, street, house, block, apartment, meta jsonb, is_default, last_used_at, created_at, updated_at) + индексы
  - [ ] OAS: схемы Address, UserAddress, UserAddressCreate, UserAddressUpdate
  - [ ] OAS: эндпоинты GET/POST /account/addresses, PATCH/DELETE /account/addresses/{id}
  - [ ] Backend: реализация CRUD, проверки владения, лимит на количество
  - [ ] Обновление last_used_at при создании заказа (hook/endpoint интеграция)
  - [ ] Тесты unit/integration, миграции
status: backlog
---


