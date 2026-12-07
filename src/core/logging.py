from __future__ import annotations

import json
import logging
import os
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


def request_path_template(request: Request) -> str:
    # FastAPI's lazy router inclusion keeps the prefixed path on the effective route.
    effective_route = request.scope.get("fastapi", {}).get("effective_route_context")
    if effective_route is not None and effective_route.path_format:
        return effective_route.path_format
    route = request.scope.get("route")
    return getattr(route, "path_format", None) or "unmatched"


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
    # Один JSON-обработчик для процесса.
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
        app_logger.disabled = False
        # не навешиваем отдельных хендлеров — достаточно корневого
    # Эти журналы доступа включают URL с параметрами запроса.
    for name in ("httpx", "uvicorn.access"):
        logging.getLogger(name).setLevel(logging.WARNING)
    return logger


class TraceLoggingMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, *, log_requests: bool = True, slow_request_ms: int = 0) -> None:
        super().__init__(app)
        self.logger = logging.getLogger("app.http")
        self.slow_logger = logging.getLogger("app.slow")
        self.log_requests = log_requests
        self.slow_request_ms = slow_request_ms

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        # Устанавливаем trace_id
        incoming = request.headers.get("X-Request-Id") or request.headers.get("X-Request-ID")
        trace_id = incoming or str(uuid.uuid4())
        request.state.trace_id = trace_id
        token = trace_id_var.set(trace_id)
        start = time.perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
        finally:
            trace_id_var.reset(token)
            self.record_request(request, trace_id, status, time.perf_counter() - start)

        response.headers.setdefault("X-Request-Id", trace_id)
        return response

    def record_request(self, request: Request, trace_id: str, status: int, elapsed: float) -> None:
        path = request_path_template(request)
        extra = {
            "trace_id": trace_id,
            "path": path,
            "method": request.method,
            "status": status,
            "duration_ms": int(elapsed * 1000),
        }
        if self.log_requests:
            self.logger.log(
                logging.ERROR if status >= 500 else logging.INFO,
                "request",
                extra={
                    **extra,
                    "client_ip": request.client.host if request.client else "",
                    "user_agent": request.headers.get("User-Agent", ""),
                },
            )
        if self.slow_request_ms > 0 and elapsed * 1000 >= self.slow_request_ms:
            self.slow_logger.warning("slow_request", extra=extra)

        # Отправка метрик, если доступна функция
        try:
            from .api.health import track_request, observe_latency  # lazy import

            track_request(path, request.method, status)
            observe_latency(path, request.method, elapsed)
        except Exception:
            pass

        # Опциональная запись аудита в БД
        try:
            if os.getenv("AUDIT_TO_DB") == "1":
                from sqlalchemy import MetaData, Table
                from .db import session_scope

                with session_scope() as s:
                    t = Table("audit_logs", MetaData(), autoload_with=s.bind)
                    s.execute(
                        t.insert().values(
                            level="ERROR" if status >= 500 else "INFO",
                            message="request",
                            trace_id=trace_id,
                            path=path,
                            method=request.method,
                            status=status,
                            context=None,
                        )
                    )
                    s.commit()
        except Exception:
            pass
