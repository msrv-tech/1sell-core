---
id: PLAN-CORE-087
repo: 1sell-platform
title: CORE — Реализовать GET /catalog/categories/tree
plan_ref: PLAN-CORE-087
status: completed
---

### Задача
Серверная реализация эндпоинта `GET /catalog/categories/tree` согласно контракту (лес корневых узлов с рекурсивными children).

### Требования
- Источник: таблица `categories` (id, parent_id, slug, path, title, sort).
- Индексы: `(parent_id)`, GIN по `path` или ltree (если используется) для выборок поддеревьев.
- Ответ: `CategoryTreeNode[]` — рекурсивные узлы; у листьев `children: []`.
- Кэширование: ETag/Last-Modified и/или короткий in-memory кэш.

### Acceptance
- Возвращается корректное дерево; производительность: <50ms на 10k узлов (с тёплым кэшем).
