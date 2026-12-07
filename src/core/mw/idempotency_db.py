from __future__ import annotations

import hashlib
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response, JSONResponse

from ..db import session_scope


class IdempotencyDBMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, ttl_hours: int = 72) -> None:
        super().__init__(app)
        self.ttl_hours = ttl_hours

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        if request.method not in {"POST", "PUT", "PATCH", "DELETE"}:
            return await call_next(request)

        key = request.headers.get("Idempotency-Key")
        if not key:
            return await call_next(request)

        body = await request.body()
        body_hash = hashlib.sha256(body).hexdigest()
        tenant = func.current_setting("app.tenant_id", True)

        # Повторяем ответ, если запись найдена и хэш совпадает
        with session_scope() as s:
            cached = select(
                _Idem.c.body_hash, _Idem.c.status_code, _Idem.c.headers, _Idem.c.content,
            ).where(_Idem.c.tenant_id == tenant, _Idem.c.key == key)
            row = s.execute(cached).first()
            if row:
                stored_hash, status_code, headers, content = row
                if stored_hash == body_hash:
                    return Response(content=content, status_code=status_code, headers=headers)
                return JSONResponse(status_code=409, content={"detail": "Idempotency key conflict"})

        # Прокси-запрос далее и сохраняем ответ
        async def receive() -> dict:
            return {"type": "http.request", "body": body, "more_body": False}

        request = Request(request.scope, receive)  # type: ignore[assignment]
        resp = await call_next(request)

        chunks = []
        async for part in resp.body_iterator:  # type: ignore[attr-defined]
            chunks.append(part)
        content = b"".join(chunks)

        new_resp = Response(content=content, status_code=resp.status_code, headers=dict(resp.headers), media_type=getattr(resp, "media_type", None))

        expires_at = datetime.now(timezone.utc) + timedelta(hours=self.ttl_hours)
        record = {
            "tenant_id": tenant,
            "key": key,
            "body_hash": body_hash,
            "status_code": new_resp.status_code,
            "headers": dict(new_resp.headers),
            "content": content,
            "expires_at": expires_at,
        }
        with session_scope() as s:
            stmt = (
                pg_insert(_Idem)
                .values(**record)
                .on_conflict_do_nothing(index_elements=[_Idem.c.tenant_id, _Idem.c.key])
            )
            s.execute(stmt)

        return new_resp


# Таблица через SQLAlchemy Table, чтобы не тащить ORM модели
from sqlalchemy import MetaData, Table, Column, String, Integer, LargeBinary, DateTime, JSON  # noqa: E402

_meta = MetaData()
_Idem = Table(
    "idempotency",
    _meta,
    Column("tenant_id", String, primary_key=True),
    Column("key", String(128), primary_key=True),
    Column("body_hash", String(64), nullable=False),
    Column("status_code", Integer, nullable=False),
    Column("headers", JSON, nullable=True),
    Column("content", LargeBinary, nullable=False),
    Column("created_at", DateTime(timezone=True)),
    Column("expires_at", DateTime(timezone=True)),
)


