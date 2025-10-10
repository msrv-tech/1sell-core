from __future__ import annotations

import os

from fastapi import APIRouter, HTTPException
from prometheus_client import CollectorRegistry
from prometheus_client import exposition


router = APIRouter(prefix="/internal/metrics")


@router.post("/push")
def push_metrics():
    url = os.getenv("PUSHGATEWAY_URL")
    if not url:
        raise HTTPException(status_code=400, detail="pushgateway_not_configured")
    registry = CollectorRegistry()  # пустой — для примера; можно собрать кастомные метрики
    # вызываем функцию из модуля, чтобы её было проще замокать в тестах
    exposition.push_to_gateway(url, job="core-api", registry=registry)
    return {"ok": True}


