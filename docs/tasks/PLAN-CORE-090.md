---
id: PLAN-CORE-090
repo: 1sell-platform
title: PDP — GET /catalog/products/{id} и Markdown→HTML для товаров/оферов
type: feature
priority: P0
size: M
plan_ref: PLAN-CORE-090
spec_refs:
  - specs/10_1sell-platform.md
  - specs/00_source/huge_tz.md
contracts:
  - contracts/http/core.openapi.yaml#v0.1.28
acceptance:
  - Доступен эндпоинт GET /catalog/products/{id}, возвращающий ProductDetail
  - У товара хранится description_md; сервер генерирует и отдаёт description_html (sanitize)
  - У оферов поддержаны description_md/description_html (опционально)
  - Производительность: один запрос к БД без N+1 для медиа/атрибутов (prefetch/joins)
  - Тесты (юнит/интеграция): корректная генерация HTML, XSS-фильтрация, 404
checklist:
  - [ ] Модель/миграции: поля description_md для products и offers
  - [ ] Сервис рендера Markdown→HTML с sanitize (допускаемые теги/атрибуты)
  - [ ] Реализация GET /catalog/products/{id} (ProductDetail)
  - [ ] Медиа и атрибуты подключены без N+1; покрыть индексацией
  - [ ] Обновить сиды/демо-данные (пример описаний)
  - [ ] Тесты и документация
status: backlog
---


