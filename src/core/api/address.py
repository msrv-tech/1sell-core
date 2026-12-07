from __future__ import annotations

import time
import logging
from collections import OrderedDict
from typing import Optional, Dict, Tuple
from datetime import datetime, timedelta

import httpx
from fastapi import APIRouter, Query, Request, Response, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from .. import address_config as address_config_module
from ..services import dadata_client as dadata_client_module
from ..mw.ratelimit import TokenBucket
from ..mw.tenant import get_tenant_id


router = APIRouter(tags=["utils"])

logger = logging.getLogger(__name__)

# Метрики для Prometheus
try:
    from prometheus_client import Counter, Histogram

    _address_requests_total = Counter(
        "address_requests_total",
        "Total address suggestion requests",
        ["status"],
    )
    _address_errors_total = Counter(
        "address_errors_total",
        "Total address suggestion errors",
        ["error_type"],
    )
    _address_request_duration_seconds = Histogram(
        "address_request_duration_seconds",
        "Address suggestion request duration",
        buckets=[0.01, 0.05, 0.1, 0.5, 1.0, 2.0, 5.0],
    )
    _address_rate_limit_rejections_total = Counter(
        "address_rate_limit_rejections_total",
        "Total address requests rejected by rate limiter",
    )
except ImportError:
    # Если prometheus_client недоступен, создаём заглушки
    class _Counter:
        def labels(self, **kwargs):
            return self

        def inc(self, value=1):
            pass

    class _Histogram:
        def labels(self, **kwargs):
            return self

        def observe(self, value):
            pass

    _address_requests_total = _Counter()
    _address_errors_total = _Counter()
    _address_request_duration_seconds = _Histogram()
    _address_rate_limit_rejections_total = _Counter()


class LRUCache:
    """Простой LRU кэш с TTL"""

    def __init__(self, max_size: int = 1000, ttl_seconds: int = 60):
        self.max_size = max_size
        self.ttl_seconds = ttl_seconds
        self.cache: OrderedDict[tuple[str, str, str, int], Tuple[datetime, list[dict]]] = OrderedDict()

    def _make_key(self, query: str, country: str, limit: int) -> tuple[str, str, str, int]:
        """Создаёт ключ кэша"""
        normalized_query = query.strip().lower()
        return get_tenant_id(), normalized_query, country, limit

    def get(self, query: str, country: str, limit: int) -> Optional[list[dict]]:
        """Получает значение из кэша"""
        key = self._make_key(query, country, limit)
        if key not in self.cache:
            return None

        cached_at, value = self.cache[key]
        if datetime.utcnow() - cached_at > timedelta(seconds=self.ttl_seconds):
            # Истёкший элемент удаляем
            del self.cache[key]
            return None

        # Перемещаем в конец (недавно использованный)
        self.cache.move_to_end(key)
        return value

    def set(self, query: str, country: str, limit: int, value: list[dict]) -> None:
        """Сохраняет значение в кэш"""
        key = self._make_key(query, country, limit)

        # Если достигнут лимит, удаляем самый старый элемент
        if len(self.cache) >= self.max_size and key not in self.cache:
            self.cache.popitem(last=False)

        self.cache[key] = (datetime.utcnow(), value)
        self.cache.move_to_end(key)

    def clear(self) -> None:
        """Очищает кэш"""
        self.cache.clear()


# Глобальный кэш
_address_cache = LRUCache(max_size=1000, ttl_seconds=address_config_module.address_config.cache_ttl_seconds)

# Rate limiting per IP для адресов (дополнительно к глобальному)
_address_rate_limiters: Dict[str, TokenBucket] = {}


def _get_client_ip(request: Request) -> str:
    """Получает IP клиента из запроса"""
    # Проверяем заголовки прокси
    forwarded_for = request.headers.get("X-Forwarded-For")
    if forwarded_for:
        return forwarded_for.split(",")[0].strip()
    real_ip = request.headers.get("X-Real-IP")
    if real_ip:
        return real_ip
    if request.client:
        return request.client.host
    return "unknown"


class AddressSuggestionResponse(BaseModel):
    """Модель подсказки адреса для API"""

    display: str
    country: str
    postal_code: Optional[str] = None
    region: Optional[str] = None
    city: Optional[str] = None
    street: Optional[str] = None
    house: Optional[str] = None
    block: Optional[str] = None
    apartment: Optional[str] = None
    fias_id: Optional[str] = None
    kladr_id: Optional[str] = None
    geo_lat: Optional[float] = None
    geo_lon: Optional[float] = None


@router.get(
    "/utils/address/suggest",
    response_model=list[AddressSuggestionResponse],
    summary="Подсказки адресов",
    description="Получает подсказки адресов через DaData API",
    responses={
        200: {"description": "Список подсказок адресов"},
        400: {"description": "Неверные параметры запроса"},
        429: {"description": "Превышен лимит запросов"},
        503: {"description": "Автодополнение адресов отключено или недоступно"},
    },
)
async def suggest_address(
    q: str = Query(..., min_length=2, max_length=256, description="Строка адреса для подсказки"),
    country: str = Query(default="RU", description="ISO-код страны (по умолчанию RU)"),
    limit: int = Query(default=10, ge=1, le=20, description="Максимум результатов"),
    *,
    request: Request,
    response: Response,
) -> list[AddressSuggestionResponse]:
    """
    Получает подсказки адресов через DaData API с кэшированием и rate limiting
    """
    start_time = time.perf_counter()

    # Проверяем, включено ли автодополнение
    config = address_config_module.address_config

    if not config.is_enabled():
        _address_errors_total.labels(error_type="disabled").inc()
        response.headers["RateLimit-Limit"] = str(int(config.max_qps_per_ip))
        response.headers["RateLimit-Remaining"] = "0"
        response.headers["RateLimit-Reset"] = "60"
        return JSONResponse(
            status_code=503,
            content={
                "detail": "address_autocomplete_disabled",
                "error": {
                    "code": "address_autocomplete_disabled",
                    "message": "address_autocomplete_disabled",
                },
            },
        )

    # Проверяем минимальную длину запроса
    if len(q) < config.min_query_length:
        _address_errors_total.labels(error_type="invalid_query").inc()
        response.headers["RateLimit-Limit"] = str(int(config.max_qps_per_ip))
        response.headers["RateLimit-Remaining"] = "0"
        response.headers["RateLimit-Reset"] = "60"
        return JSONResponse(
            status_code=400,
            content={
                "detail": f"query_too_short: minimum_length_is_{config.min_query_length}",
                "error": {
                    "code": "query_too_short",
                    "message": f"minimum_length_is_{config.min_query_length}",
                },
            },
        )

    # Rate limiting per IP для адресов
    client_ip = _get_client_ip(request)
    rate_limit_key = f"address:{client_ip}"
    if rate_limit_key not in _address_rate_limiters:
        _address_rate_limiters[rate_limit_key] = TokenBucket(
            rps=config.max_qps_per_ip,
            burst=max(1, int(config.max_qps_per_ip)),
        )
    else:
        # Обновляем параметры rate limiter, если они изменились
        bucket = _address_rate_limiters[rate_limit_key]
        if bucket.rps != config.max_qps_per_ip:
            _address_rate_limiters[rate_limit_key] = TokenBucket(
                rps=config.max_qps_per_ip,
                burst=max(1, int(config.max_qps_per_ip)),
            )

    bucket = _address_rate_limiters[rate_limit_key]
    if not bucket.allow():
        _address_rate_limit_rejections_total.inc()
        _address_requests_total.labels(status="429").inc()
        response.headers["RateLimit-Limit"] = str(int(config.max_qps_per_ip))
        response.headers["RateLimit-Remaining"] = "0"
        response.headers["RateLimit-Reset"] = "60"
        return JSONResponse(
            status_code=429,
            content={
                "detail": "rate_limit_exceeded",
                "error": {
                    "code": "rate_limit_exceeded",
                    "message": "rate_limit_exceeded",
                },
            },
        )

    # Устанавливаем заголовки rate limit
    response.headers["RateLimit-Limit"] = str(int(config.max_qps_per_ip))
    response.headers["RateLimit-Remaining"] = str(max(0, int(bucket.tokens)))
    response.headers["RateLimit-Reset"] = "60"

    # Проверяем кэш
    cached_result = _address_cache.get(q, country, limit)
    if cached_result is not None:
        duration = time.perf_counter() - start_time
        _address_request_duration_seconds.observe(duration)
        _address_requests_total.labels(status="200").inc()
        logger.info(
            "address_suggestion_cache_hit",
            extra={
                "query_length": len(q),
                "country": country,
                "duration_ms": int(duration * 1000),
            },
        )
        result = [AddressSuggestionResponse(**item) for item in cached_result]
        return result

    # Запрос к DaData
    try:
        client = dadata_client_module.get_dadata_client()
        suggestions = await client.suggest_address(query=q, country=country, limit=limit)

        # Преобразуем в формат ответа
        result = [
            AddressSuggestionResponse(
                display=s.display,
                country=s.country,
                postal_code=s.postal_code,
                region=s.region,
                city=s.city,
                street=s.street,
                house=s.house,
                block=s.block,
                apartment=s.apartment,
                fias_id=s.fias_id,
                kladr_id=s.kladr_id,
                geo_lat=s.geo_lat,
                geo_lon=s.geo_lon,
            )
            for s in suggestions
        ]

        # Сохраняем в кэш
        result_data = [item.model_dump() for item in result]
        _address_cache.set(q, country, limit, result_data)

        duration = time.perf_counter() - start_time
        _address_request_duration_seconds.observe(duration)
        _address_requests_total.labels(status="200").inc()

        logger.info(
            "address_suggestion_success",
            extra={
                "query_length": len(q),
                "country": country,
                "limit": limit,
                "results_count": len(result),
                "duration_ms": int(duration * 1000),
            },
        )

        # Возвращаем результат (заголовки RateLimit будут установлены через middleware или заголовки ответа)
        return result

    except ValueError as e:
        _address_errors_total.labels(error_type="validation_error").inc()
        _address_requests_total.labels(status="400").inc()
        raise HTTPException(status_code=400, detail=str(e))
    except httpx.RequestError as e:
        _address_errors_total.labels(error_type="provider_unavailable").inc()
        _address_requests_total.labels(status="503").inc()
        logger.warning(
            "address_suggestion_provider_unavailable",
            extra={
                "error": str(e),
                "query_length": len(q),
                "country": country,
            },
        )
        return JSONResponse(
            status_code=503,
            content={
                "detail": "address_provider_unavailable",
                "error": {
                    "code": "address_provider_unavailable",
                    "message": "Unable to reach address provider",
                },
            },
        )
    except Exception as e:
        _address_errors_total.labels(error_type="internal_error").inc()
        _address_requests_total.labels(status="500").inc()
        logger.error(
            "address_suggestion_error",
            extra={
                "error": str(e),
                "query_length": len(q),
                "country": country,
            },
            exc_info=True,
        )
        raise HTTPException(status_code=500, detail="internal_server_error")

