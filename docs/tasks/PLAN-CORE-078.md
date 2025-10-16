---
id: PLAN-CORE-078
repo: 1sell-platform
title: Демоданные: импорт товаров/цен/картинок из fakestoreapi.com
type: chore
priority: P1
size: M
plan_ref: PLAN-CORE-078
spec_refs:
  - specs/10_1sell-platform.md
acceptance:
  - Скрипт/Make цель загружает товары/оферы и заполняет цены/медиа (URL)
  - Карты полей задокументированы; идемпотентность по external_id/SKU
  - Не требует изменений на фронте; витрина потребляет стандартный API
checklist:
  - [ ] Импорт продуктов/оферов
  - [ ] Привязка изображений (URL) и генерация primary
  - [ ] Простейшие цены (retail)
status: backlog
---
