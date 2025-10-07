from __future__ import annotations

import os
import time
from typing import Dict

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import JSONResponse, Response


class TokenBucket:
    def __init__(self, rps: float, burst: int) -> None:
        self.rps = rps
        self.capacity = burst
        self.tokens = burst
        self.updated_at = time.monotonic()

    def allow(self) -> bool:
        now = time.monotonic()
        delta = now - self.updated_at
        self.updated_at = now
        self.tokens = min(self.capacity, self.tokens + delta * self.rps)
        if self.tokens >= 1:
            self.tokens -= 1
            return True
        return False


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app) -> None:
        super().__init__(app)
        self.default_rps = float(os.getenv("RATE_LIMIT_RPS", "50"))
        self.default_burst = int(os.getenv("RATE_LIMIT_BURST", "100"))
        self.rps = self.default_rps
        self.burst = self.default_burst
        self.buckets: Dict[str, TokenBucket] = {}

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        # поддержка динамической настройки в тестах/dev
        env_rps = float(os.getenv("RATE_LIMIT_RPS") or self.default_rps)
        env_burst = int(os.getenv("RATE_LIMIT_BURST") or self.default_burst)
        if env_rps != self.rps or env_burst != self.burst:
            self.rps = env_rps
            self.burst = env_burst
            self.buckets.clear()
        # Пропускаем health/metrics и публичный каталог
        path = request.url.path
        if path in ("/healthz", "/readyz", "/metrics") or path.startswith("/api/v1/catalog/"):
            return await call_next(request)

        # учитываем путь в ключе, чтобы насытить токены на конкретный маршрут
        client_id = request.client.host if request.client else "local"
        key = f"{client_id}:{request.url.path}"
        bucket = self.buckets.get(key)
        if not bucket:
            bucket = self.buckets.setdefault(key, TokenBucket(self.rps, self.burst))
        if not bucket.allow():
            return JSONResponse(status_code=429, content={"error": {"code": "rate_limited", "message": "too_many_requests"}})
        return await call_next(request)


