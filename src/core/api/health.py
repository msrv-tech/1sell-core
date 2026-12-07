from __future__ import annotations

# no additional typing imports required

from fastapi import APIRouter, Response
from prometheus_client import CONTENT_TYPE_LATEST, CollectorRegistry, Counter, Histogram, Gauge, generate_latest
from ..db import session_scope
from sqlalchemy import text, MetaData, Table, func, select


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

# Rate limit rejections by bucket scope
_rate_limit_rejections_total = Counter(
    "rate_limit_rejections_total",
    "Total requests rejected by rate limiter",
    ["scope"],
    registry=_registry,
)

# Carts metrics
_carts_total = Gauge("carts_total", "Total number of carts", registry=_registry)
_carts_active = Gauge("carts_active", "Number of carts with at least 1 item", registry=_registry)
_cart_items_avg = Gauge("cart_items_avg", "Average items per active cart", registry=_registry)
_cart_merges_total = Counter("cart_merges_total", "Total cart merges on login", registry=_registry)
_cart_coupon_apply_total = Counter("cart_coupon_apply_total", "Total coupon apply operations", registry=_registry)
_cart_coupon_errors_total = Counter("cart_coupon_errors_total", "Total coupon apply errors", registry=_registry)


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
    responses={
        200: {"description": "OK"},
        503: {"description": "Database readiness check failed"},
    },
)
def readyz(response: Response):
    try:
        with session_scope() as session:
            session.execute(text("SELECT 1"))
    except Exception:
        response.status_code = 503
        return {"ready": False}
    return {"ready": True}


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


def inc_rate_limit_rejection(scope: str) -> None:
    _rate_limit_rejections_total.labels(scope=scope).inc()


def inc_cart_merge() -> None:
    _cart_merges_total.inc()


def inc_coupon_apply() -> None:
    _cart_coupon_apply_total.inc()


def inc_coupon_error() -> None:
    _cart_coupon_errors_total.inc()


def compute_and_set_cart_gauges() -> None:
    """Recompute and set cart gauges from DB."""
    md = MetaData()
    with session_scope() as s:
        t_carts = Table("carts", md, autoload_with=s.bind)
        t_items = Table("cart_items", md, autoload_with=s.bind)
        total = s.execute(select(func.count()).select_from(t_carts)).scalar() or 0
        active = s.execute(
            select(func.count(func.distinct(t_items.c.cart_id)))
        ).scalar() or 0
        avg = 0.0
        if active:
            total_items = s.execute(select(func.count()).select_from(t_items)).scalar() or 0
            avg = float(total_items) / float(active)
        _carts_total.set(int(total))
        _carts_active.set(int(active))
        _cart_items_avg.set(avg)


