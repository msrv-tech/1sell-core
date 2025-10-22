---
id: PLAN-CORE-088
repo: 1sell-platform
title: Удалить поле brand из модели и фасетов; перейти на attributes
type: tech
priority: P0
size: M
plan_ref: PLAN-CORE-088
spec_refs:
  - specs/10_1sell-platform.md
  - specs/00_source/huge_tz.md
contracts:
  - contracts/http/core.openapi.yaml#v0.1.22
acceptance:
  - В БД и ORM нет поля brand у продукта; миграция применена
  - Эндпоинты соответствуют OAS v0.1.22 (brand не возвращается/не принимается)
  - /catalog/facets не принимает brand; фильтрация возможна через attributes.brand
  - JSONB-индекс на attributes обеспечивает быстрые фильтры/фасеты
  - Тесты обновлены и проходят (юнит/интеграционные)
checklist:
  - [ ] Миграция БД: удалить колонку brand и связанные индексы/констрейнты
  - [ ] Обновить ORM-модель продукта и маппинги
  - [ ] Рефакторинг /catalog/facets: убрать параметр brand, опора на attributes
  - [ ] Добавить/переиспользовать GIN-индекс по attributes (jsonb_path_ops/ops)
  - [ ] Обновить сиды/демо-данные (brand → attributes.brand при необходимости)
  - [ ] Тесты: обновить фикстуры и проверки контрактов
status: backlog
---


