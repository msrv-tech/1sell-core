---
id: PLAN-CORE-075
repo: 1sell-platform
title: Медиа: S3/MinIO бакет, presigned upload и публичные URL
type: feature
priority: P1
size: M
plan_ref: PLAN-CORE-075
spec_refs:
  - specs/10_1sell-platform.md#медиа-изображения-s3-minio-и-локальный-режим
acceptance:
  - Конфиг `MEDIA_BACKEND={s3|local}`, `MEDIA_BASE_URL` задокументирован
  - POST /admin/media/upload-url выдаёт presigned PUT (5 мин TTL)
  - Product.images[] возвращает абсолютные публичные URL
checklist:
  - [ ] Инициализация бакета/папки
  - [ ] Presigned URL endpoint
  - [ ] Маппинг URL в DTO
status: backlog
---
