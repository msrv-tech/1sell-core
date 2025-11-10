from __future__ import annotations

import json
import logging
import sys
import time
import uuid
from contextvars import ContextVar
from typing import Any, Dict, Optional

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response


trace_id_var: ContextVar[str] = ContextVar("trace_id", default="")


def get_trace_id() -> str:
    return trace_id_var.get() or ""


class JSONFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:  # noqa: D401 - concise
        payload: Dict[str, Any] = {
            "time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(record.created)),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        # Дополнительные поля
        for extra_key in ("trace_id", "path", "method", "status", "duration_ms", "client_ip", "user_agent"):
            if hasattr(record, extra_key):
                payload[extra_key] = getattr(record, extra_key)
        return json.dumps(payload, ensure_ascii=False)


def setup_json_logging(handler: Optional[logging.Handler] = None) -> logging.Logger:
    logger = logging.getLogger()
    logger.setLevel(logging.INFO)
    # Чистим дефолтные хендлеры, чтобы избежать дублирования в тестах
    logger.handlers = []
    if handler is None:
        handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JSONFormatter())
    logger.addHandler(handler)

    # Гарантируем, что прикладные логгеры передают события наверх
    for name in ("app.http", "app.slow"):
        app_logger = logging.getLogger(name)
        app_logger.setLevel(logging.INFO)
        app_logger.propagate = True
        # не навешиваем отдельных хендлеров — достаточно корневого
    return logger


class TraceLoggingMiddleware(BaseHTTPMiddleware):
    def __init__(self, app) -> None:
        super().__init__(app)
        self.logger = logging.getLogger("app.http")

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        # Устанавливаем trace_id
        incoming = request.headers.get("X-Request-Id") or request.headers.get("X-Request-ID")
        trace_id = incoming or str(uuid.uuid4())
        trace_id_var.set(trace_id)

        # Не перехватываем исключения, чтобы их обработали глобальные обработчики
        start = time.perf_counter()
        response = await call_next(request)

        # Логируем результат
        log_level = logging.ERROR if response.status_code >= 500 else logging.INFO
        duration_ms = int((time.perf_counter() - start) * 1000)
        client_ip = request.client.host if request.client else ""
        user_agent = request.headers.get("User-Agent", "")
        self.logger.log(
            log_level,
            "request",
            extra={
                "trace_id": trace_id,
                "path": request.url.path,
                "method": request.method,
                "status": response.status_code,
                "duration_ms": duration_ms,
                "client_ip": client_ip,
                "user_agent": user_agent,
            },
        )

        # Проставляем заголовок трассировки
        response.headers.setdefault("X-Request-Id", trace_id)

        # Отправка метрик, если доступна функция
        try:
            from .api.health import track_request, observe_latency  # lazy import

            track_request(request.url.path, request.method, response.status_code)
            observe_latency(request.url.path, request.method, time.perf_counter() - start)
        except Exception:
            pass

        # Опциональная запись аудита в БД
        try:
            import os
            if os.getenv("AUDIT_TO_DB") == "1":
                from sqlalchemy import MetaData, Table
                from .db import session_scope

                with session_scope() as s:
                    t = Table("audit_logs", MetaData(), autoload_with=s.bind)
                    s.execute(
                        t.insert().values(
                            level="ERROR" if response.status_code >= 500 else "INFO",
                            message="request",
                            trace_id=trace_id,
                            path=request.url.path,
                            method=request.method,
                            status=response.status_code,
                            context=None,
                        )
                    )
                    s.commit()
        except Exception:
            pass

        return response


