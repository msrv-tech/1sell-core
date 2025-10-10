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

        # per-tenant/ключ лимиты приоритетнее дефолтных
        # определяем tenant: сначала из заголовка, затем из контекста
        tenant_id = request.headers.get("X-Tenant-Id")
        if not tenant_id:
            try:
                from .tenant import get_tenant_id  # type: ignore

                tenant_id = get_tenant_id()
            except Exception:
                tenant_id = None
        # определяем api-key из Authorization Bearer
        api_key = None
        auth = request.headers.get("Authorization", "")
        if auth.startswith("Bearer "):
            api_key = auth[7:]

        # парсим карту лимитов: TENANT_LIMITS='{"A":{"rps":10,"burst":20}}'
        limits_env = os.getenv("TENANT_LIMITS")
        key_limits_env = os.getenv("KEY_LIMITS")  # KEY_LIMITS='{"k1":{"rps":5,"burst":10}}'
        if limits_env and tenant_id:
            try:
                import json

                limits = json.loads(limits_env)
                cfg = limits.get(tenant_id)
                if cfg:
                    rps = float(cfg.get("rps", self.rps))
                    burst = int(cfg.get("burst", self.burst))
                else:
                    rps, burst = self.rps, self.burst
            except Exception:
                rps, burst = self.rps, self.burst
        else:
            rps, burst = self.rps, self.burst

        # Лимит по ключу имеет самый высокий приоритет
        if key_limits_env and api_key:
            try:
                import json

                kl = json.loads(key_limits_env)
                kcfg = kl.get(api_key)
                if kcfg:
                    rps = float(kcfg.get("rps", rps))
                    burst = int(kcfg.get("burst", burst))
            except Exception:
                pass

        # ужесточаем ключ бакета: per-key/tenant без path
        scope = api_key or (tenant_id or "global")
        key = f"{scope}"
        bucket = self.buckets.get(key)
        if not bucket or bucket.rps != rps or bucket.capacity != burst:
            # пересоздаём бакет при смене конфигурации
            bucket = TokenBucket(rps, burst)
            self.buckets[key] = bucket
        if not bucket.allow():
            try:
                from ..api.health import inc_rate_limit_rejection  # type: ignore

                inc_rate_limit_rejection(tenant_id or "", api_key or "")
            except Exception:
                pass
            return JSONResponse(status_code=429, content={"error": {"code": "rate_limited", "message": "too_many_requests"}})
        return await call_next(request)


