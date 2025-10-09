from __future__ import annotations

from contextvars import ContextVar
from typing import Optional

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response


tenant_var: ContextVar[str] = ContextVar("tenant_id", default="default")


def get_tenant_id() -> str:
    return tenant_var.get()


class TenantMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        incoming: Optional[str] = request.headers.get("X-Tenant-Id")
        tenant_var.set(incoming or "default")
        response = await call_next(request)
        response.headers.setdefault("X-Tenant-Id", get_tenant_id())
        return response


