from __future__ import annotations

import os

import os as _os
from fastapi import APIRouter, HTTPException
from prometheus_client import CollectorRegistry
from prometheus_client import exposition


_SHOW_INTERNAL = _os.getenv("DOCS_INTERNAL", "0") == "1"
router = APIRouter(prefix="/internal/metrics", tags=["internal"], include_in_schema=_SHOW_INTERNAL)


@router.post(
    "/push",
    summary="Push metrics / Отправить метрики",
    description=(
        "English: Pushes metrics to Prometheus Pushgateway (requires PUSHGATEWAY_URL).\n\n"
        "Русский: Отправляет метрики в Prometheus Pushgateway (требуется PUSHGATEWAY_URL)."
    ),
    responses={200: {"description": "OK"}, 400: {"description": "Not configured"}},
)
def push_metrics():
    url = os.getenv("PUSHGATEWAY_URL")
    if not url:
        raise HTTPException(status_code=400, detail="pushgateway_not_configured")
    registry = CollectorRegistry()  # пустой — для примера; можно собрать кастомные метрики
    # вызываем функцию из модуля, чтобы её было проще замокать в тестах
    exposition.push_to_gateway(url, job="core-api", registry=registry)
    return {"ok": True}


