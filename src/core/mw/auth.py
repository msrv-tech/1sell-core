from __future__ import annotations

import os

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import JSONResponse, Response


def _load_keys() -> dict[str, str]:
    # формат: API_KEYS="key1:read,key2:write,key3:readwrite"
    raw = os.getenv("API_KEYS", "")
    result: dict[str, str] = {}
    for part in raw.split(","):
        part = part.strip()
        if not part:
            continue
        if ":" in part:
            k, role = part.split(":", 1)
        else:
            k, role = part, "read"
        result[k.strip()] = role.strip()
    return result


def _required_role_for_path(method: str, path: str) -> str:
    # простое правило: всё, что не GET — требует write
    return "read" if method.upper() == "GET" else "write"


class AuthMiddleware(BaseHTTPMiddleware):
    def __init__(self, app) -> None:
        super().__init__(app)
        self.keys = _load_keys()

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        # перечитываем ключи на каждый запрос в dev, чтобы тесты могли менять переменную окружения
        self.keys = _load_keys()
        # если ключи не настроены — пропускаем (dev/тестовый режим)
        if not self.keys:
            return await call_next(request)

        path = request.url.path
        # публичные/health и внутренние эндпоинты доступны без API-ключа
        if (
            path in ("/healthz", "/readyz", "/metrics", "/docs", "/redoc", "/openapi.json", "/favicon.ico")
            or path.startswith("/docs/")
            or path.startswith("/api/v1/catalog/")
            or path.startswith("/api/v1/auth/")
            or path.startswith("/api/v1/cart")
            or path.startswith("/api/v1/meta/")
            or path.startswith("/api/v1/utils/address/")
            or path.startswith("/internal/")
        ):
            return await call_next(request)

        required = _required_role_for_path(request.method, path)
        auth = request.headers.get("Authorization", "")
        if not auth.startswith("Bearer "):
            return JSONResponse(status_code=401, content={"error": {"code": "unauthorized", "message": "missing_bearer"}})
        token = auth[7:]
        role = self.keys.get(token)
        if not role:
            return JSONResponse(status_code=401, content={"error": {"code": "unauthorized", "message": "invalid_token"}})
        if required == "write" and role not in ("write", "readwrite"):
            return JSONResponse(status_code=403, content={"error": {"code": "forbidden", "message": "insufficient_role"}})
        return await call_next(request)


