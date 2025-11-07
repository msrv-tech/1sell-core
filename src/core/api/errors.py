from __future__ import annotations

import logging
from typing import Any, Dict

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.status import (
    HTTP_400_BAD_REQUEST,
    HTTP_422_UNPROCESSABLE_ENTITY,
    HTTP_500_INTERNAL_SERVER_ERROR,
)

from ..logging import get_trace_id


def _error_response(
    status_code: int, code: str, message: str, details: Dict[str, Any] | None = None
) -> JSONResponse:
    payload: Dict[str, Any] = {
        "error": {
            "code": code,
            "message": message,
            "trace_id": get_trace_id(),
        }
    }
    if details is not None:
        payload["error"]["details"] = details
    return JSONResponse(status_code=status_code, content=payload)


def register_error_handlers(app: FastAPI) -> None:
    logger = logging.getLogger("app.http")

    @app.exception_handler(StarletteHTTPException)
    async def http_exc_handler(request: Request, exc: StarletteHTTPException):  # type: ignore[override]
        logger.warning(
            "http_error",
            extra={
                "trace_id": get_trace_id(),
                "path": request.url.path,
                "method": request.method,
                "status": exc.status_code,
            },
        )
        # Деталь может быть str или dict с {code, message, details}
        if isinstance(exc.detail, dict):
            code = exc.detail.get("code", "http_error")
            message = exc.detail.get("message", "http_error")
            details = exc.detail.get("details")
            return _error_response(
                status_code=exc.status_code, code=code, message=message, details=details
            )
        else:
            message = str(exc.detail)
            return _error_response(
                status_code=exc.status_code, code="http_error", message=message
            )

    @app.exception_handler(RequestValidationError)
    async def validation_exc_handler(request: Request, exc: RequestValidationError):  # type: ignore[override]
        logger.info(
            "validation_error",
            extra={
                "trace_id": get_trace_id(),
                "path": request.url.path,
                "method": request.method,
                "status": HTTP_422_UNPROCESSABLE_ENTITY,
            },
        )
        trace_id = get_trace_id()
        return JSONResponse(
            status_code=HTTP_422_UNPROCESSABLE_ENTITY,
            content={
                "detail": exc.errors(),
                "error": {
                    "code": "validation_error",
                    "message": "Request validation failed",
                    "trace_id": trace_id,
                    "details": {"errors": exc.errors()},
                },
            },
        )

    @app.exception_handler(Exception)
    async def unhandled_exc_handler(request: Request, exc: Exception):  # type: ignore[override]
        logger.exception(
            "internal_error",
            extra={
                "trace_id": get_trace_id(),
                "path": request.url.path,
                "method": request.method,
                "status": HTTP_500_INTERNAL_SERVER_ERROR,
            },
        )
        return _error_response(
            HTTP_500_INTERNAL_SERVER_ERROR,
            code="internal_error",
            message="Internal Server Error",
        )
