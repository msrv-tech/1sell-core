from __future__ import annotations

# no additional typing imports required

from fastapi import APIRouter, Response
from prometheus_client import CONTENT_TYPE_LATEST, CollectorRegistry, Counter, Histogram, generate_latest
from ..db import session_scope
from sqlalchemy import text


router = APIRouter(tags=["infra"])  # служебные ручки


_registry = CollectorRegistry()
_http_requests_total = Counter(
    "http_requests_total",
    "Total HTTP requests",
    ["path", "method", "status"],
    registry=_registry,
)

_http_request_latency_seconds = Histogram(
    "http_request_latency_seconds",
    "HTTP request latency by path and method",
    ["path", "method"],
    registry=_registry,
)
_http_request_errors_total = Counter(
    "http_request_errors_total",
    "Total HTTP request errors (5xx)",
    ["path", "method"],
    registry=_registry,
)

# Rate limit rejections per tenant/key
_rate_limit_rejections_total = Counter(
    "rate_limit_rejections_total",
    "Total requests rejected by rate limiter",
    ["tenant", "key"],
    registry=_registry,
)


@router.get(
    "/healthz",
    summary="Liveness / Проверка живости",
    responses={200: {"description": "OK"}},
)
def healthz():
    return {"status": "ok"}


@router.get(
    "/readyz",
    summary="Readiness / Готовность",
    responses={200: {"description": "OK"}},
)
def readyz():
    # Проверяем соединение с БД: простой SELECT 1
    try:
        with session_scope() as s:  # noqa: F841 - побочный эффект подключения
            s.execute(text("SELECT 1"))
        db = True
    except Exception:
        db = False
    return {"ready": db}


@router.get(
    "/metrics",
    summary="Prometheus metrics / Метрики Prometheus",
    responses={200: {"description": "OK"}},
)
def metrics() -> Response:
    data = generate_latest(_registry)
    return Response(content=data, media_type=CONTENT_TYPE_LATEST)


def track_request(path: str, method: str, status: int) -> None:
    _http_requests_total.labels(path=path, method=method, status=str(status)).inc()
    if status >= 500:
        _http_request_errors_total.labels(path=path, method=method).inc()


def observe_latency(path: str, method: str, seconds: float) -> None:
    _http_request_latency_seconds.labels(path=path, method=method).observe(seconds)


def inc_rate_limit_rejection(tenant: str, key: str) -> None:
    _rate_limit_rejections_total.labels(tenant=tenant, key=key).inc()


