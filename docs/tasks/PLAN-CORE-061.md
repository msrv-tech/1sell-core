---
id: PLAN-CORE-061
repo: 1sell-platform
title: Описать все методы Core API в Swagger (OAS)
type: chore
priority: P1
size: M
plan_ref: PLAN-CORE-061
spec_refs:
  - specs/15_platform-core-api.md
contracts:
  - contracts/http/core.openapi.yaml
acceptance:
  - У всех публичных методов `/api/v1/*` заполнены summary/description/tags
  - Параметры/тела/ответы описаны по OAS, включая схемы ошибок `ErrorResponse`
  - Примеры запросов/ответов добавлены для ключевых методов
  - Security/headers задокументированы (bearer, X-Request-Id/Trace-Id)
  - Swagger UI локально отражает актуальную версию OAS (0.1.x)
checklist:
  - [ ] Проставить summary/description/tags ко всем маршрутам FastAPI
  - [ ] Дополнить модели pydantic описаниями/примером where нужно
  - [ ] Указать коды ответов 200/201/204/400/401/403/409/422/429
  - [ ] Добавить примеры (requestBody/response) для batch/orders/auth
  - [ ] Проверить соответствие `contracts/http/core.openapi.yaml`
---


