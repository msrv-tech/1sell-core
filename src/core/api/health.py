from __future__ import annotations

# no additional typing imports required

from fastapi import APIRouter, Response
from prometheus_client import CONTENT_TYPE_LATEST, CollectorRegistry, Counter, generate_latest
from ..db import session_scope
from sqlalchemy import text


router = APIRouter()


_registry = CollectorRegistry()
_http_requests_total = Counter(
    "http_requests_total",
    "Total HTTP requests",
    ["path", "method", "status"],
    registry=_registry,
)


@router.get("/healthz")
def healthz():
    return {"status": "ok"}


@router.get("/readyz")
def readyz():
    # Проверяем соединение с БД: простой SELECT 1
    try:
        with session_scope() as s:  # noqa: F841 - побочный эффект подключения
            s.execute(text("SELECT 1"))
        db = True
    except Exception:
        db = False
    return {"ready": db}


@router.get("/metrics")
def metrics() -> Response:
    data = generate_latest(_registry)
    return Response(content=data, media_type=CONTENT_TYPE_LATEST)


def track_request(path: str, method: str, status: int) -> None:
    _http_requests_total.labels(path=path, method=method, status=str(status)).inc()


