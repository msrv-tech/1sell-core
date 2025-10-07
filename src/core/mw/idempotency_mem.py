from __future__ import annotations

import hashlib
import threading
import time
from typing import Dict, Tuple

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import JSONResponse, Response


class IdempotencyMemoryMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, ttl_seconds: int = 72 * 3600) -> None:
        super().__init__(app)
        self.ttl_seconds = ttl_seconds
        self._store: Dict[str, Tuple[float, str, int, Dict[str, str], bytes]] = {}
        self._lock = threading.Lock()

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        if request.method not in {"POST", "PUT", "PATCH", "DELETE"}:
            return await call_next(request)

        key = request.headers.get("Idempotency-Key")
        if not key:
            return await call_next(request)

        body = await request.body()

        async def receive() -> dict:
            return {"type": "http.request", "body": body, "more_body": False}

        request = Request(request.scope, receive)  # type: ignore[assignment]

        now = time.time()
        body_hash = hashlib.sha256(body).hexdigest()

        with self._lock:
            expired = [k for k, (ts, *_r) in self._store.items() if ts + self.ttl_seconds < now]
            for k in expired:
                self._store.pop(k, None)

            if key in self._store:
                ts, stored_hash, status_code, headers, content = self._store[key]
                if stored_hash == body_hash:
                    return Response(content=content, status_code=status_code, headers=headers)
                return JSONResponse(status_code=409, content={"detail": "Idempotency key conflict"})

        resp = await call_next(request)

        chunks = []
        async for part in resp.body_iterator:  # type: ignore[attr-defined]
            chunks.append(part)
        content = b"".join(chunks)

        new_resp = Response(content=content, status_code=resp.status_code, headers=dict(resp.headers), media_type=getattr(resp, "media_type", None))

        with self._lock:
            self._store[key] = (now, body_hash, new_resp.status_code, dict(new_resp.headers), content)

        return new_resp


