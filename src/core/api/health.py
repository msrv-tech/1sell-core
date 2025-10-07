from __future__ import annotations

# no additional typing imports required

from fastapi import APIRouter, Response
from prometheus_client import CONTENT_TYPE_LATEST, CollectorRegistry, Counter, generate_latest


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
    # В реальном приложении здесь проверка зависимостей (БД, кэш, очередь)
    return {"ready": True}


@router.get("/metrics")
def metrics() -> Response:
    data = generate_latest(_registry)
    return Response(content=data, media_type=CONTENT_TYPE_LATEST)


def track_request(path: str, method: str, status: int) -> None:
    _http_requests_total.labels(path=path, method=method, status=str(status)).inc()


