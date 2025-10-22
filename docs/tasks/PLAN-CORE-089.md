---
id: PLAN-CORE-089
repo: 1sell-platform
title: Фильтры и кириллица — канонизация значений, слаги и фасеты
type: tech
priority: P0
size: M
plan_ref: PLAN-CORE-089
spec_refs:
  - specs/10_1sell-platform.md
  - specs/00_source/huge_tz.md
contracts:
  - contracts/http/core.openapi.yaml#v0.1.23
acceptance:
  - Фильтрация и фасеты работают по стабильным идентификаторам или ASCII-slug, не по label
  - В БД канонические атрибуты (JSONB) хранят value_id/или value_slug + value_label_ru для отображения
  - Есть GIN-индекс(ы) по каноническим атрибутам для быстрой фильтрации/фасетов
  - /catalog/facets возвращает для бакетов: value_slug и value_label_ru (и count)
  - Эндпоинты принимают фильтры по slug/id; label не принимается, вход валидируется
  - Поисковый параметр q использует pg_trgm или FTS со словарём russian_morphology
  - Сортировка по RU корректна (ICU-collation ru_RU или отдельное поле для сортировки)
  - Тест-кейсы на кириллицу (например: «чёрный/черный» → slug "chernyi"), URL кодирование/декодирование
  - Демо-данные обновлены: значения атрибутов содержат slug и label_ru
checklist:
  - [ ] Контракты: расширить FacetBucket полями value_slug, value_label_ru (обратная совместимость по value обсудить)
  - [ ] Данные: ввести canonical attributes (JSONB) со slug/id и label_ru; миграции
  - [ ] Индексы: добавить GIN для canonical attributes; проверить планы запросов фасетов
  - [ ] API: принимать filters[*] как slug/id; отказаться от label
  - [ ] Фасеты: агрегировать по slug, возвращать slug+label_ru+count
  - [ ] Поиск q: включить pg_trgm или FTS (russian_morphology), покрыть тестами
  - [ ] Сортировка RU: применить ICU-collation или поле сортировки; покрыть тестами
  - [ ] Нормализация: генерация slug (lower, NFC/NFKC), при необходимости unaccent; единый helper
  - [ ] Демо-данные/сиды: добавить slug/label_ru для значений; обновить e2e-фикстуры
  - [ ] Нагрузочные проверки фасетов/фильтров с кириллицей
status: backlog
---


