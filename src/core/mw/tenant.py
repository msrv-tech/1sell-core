from __future__ import annotations

import json
import os
import re
from contextvars import ContextVar

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse, Response


tenant_var: ContextVar[str] = ContextVar("tenant_id", default="default")


def get_tenant_id() -> str:
    return tenant_var.get()


def integration_access_mode() -> str:
    mode = os.getenv("INTEGRATION_ACCESS_MODE", "on-prem")
    if mode not in {"on-prem", "saas"}:
        raise RuntimeError("INTEGRATION_ACCESS_MODE must be on-prem or saas")
    return mode


STOREFRONT_PREFIXES = (
    "/api/v1/catalog/", "/api/v1/auth/", "/api/v1/agent-checkout/",
    "/api/v1/cart", "/api/v1/meta/", "/api/v1/utils/address/",
    "/media/", "/internal/webhooks/", "/api/v1/account/addresses",
)


def is_storefront_checkout(request: Request) -> bool:
    return request.method == "POST" and request.url.path.rstrip("/") == "/api/v1/orders"


def is_storefront_payment(request: Request) -> bool:
    prefix = "/api/v1/orders/"
    path = request.url.path.removesuffix("/")
    order_id, separator, operation = path.removeprefix(prefix).partition("/")
    return (
        request.method in {"GET", "POST"} and path.startswith(prefix)
        and bool(order_id) and bool(separator) and operation == "checkout/payment"
    )


def verified_domains() -> dict[str, str]:
    return json.loads(os.getenv("SAAS_VERIFIED_DOMAINS", "{}"))


def storefront_tenant(request: Request) -> str | None:
    # The ingress validates Host against its TLS virtual host.
    hosts = request.headers.getlist("host")
    if len(hosts) != 1:
        return None
    match = re.fullmatch(r"([a-z0-9.-]+)\.?(?::[0-9]{1,5})?", hosts[0].lower())
    if not match:
        return None
    hostname = match[1].rstrip(".")
    tenant_id = verified_domains().get(hostname)
    if not isinstance(tenant_id, str) or not tenant_id:
        return None

    from ..db import session_scope
    from ..repositories.tenants import TenantsRepository

    with session_scope(tenant_id="") as session:
        return tenant_id if TenantsRepository(session).is_enabled(tenant_id) else None


class TenantMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        tenant_id = getattr(request.state, "integration_tenant_id", None)
        if integration_access_mode() == "on-prem":
            tenant_id = tenant_id or request.headers.get("X-Tenant-Id") or "default"
        elif tenant_id is None:
            from .auth import is_buyer_order_request

            path = request.url.path
            if (
                path.startswith(STOREFRONT_PREFIXES) or is_buyer_order_request(request)
                or is_storefront_checkout(request) or is_storefront_payment(request)
            ):
                tenant_id = await run_in_threadpool(storefront_tenant, request)
                if tenant_id is None:
                    return JSONResponse(
                        status_code=404,
                        headers={"Cache-Control": "no-store"},
                        content={"error": {"code": "storefront_not_found", "message": "Unknown storefront"}},
                    )
            else:
                tenant_id = ""
        scope = tenant_var.set(tenant_id)
        try:
            response = await call_next(request)
            if tenant_id:
                response.headers.setdefault("X-Tenant-Id", tenant_id)
            return response
        finally:
            tenant_var.reset(scope)
