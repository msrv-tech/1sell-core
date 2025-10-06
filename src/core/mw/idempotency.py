from __future__ import annotations

import hashlib
import threading
import time
from typing import Any, Dict, Optional, Tuple

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import JSONResponse, Response


class IdempotencyMiddleware(BaseHTTPMiddleware):
    """Идемпотентность записей по заголовку Idempotency-Key (72ч по умолчанию).

    Логика:
    - Если заголовка нет — пропускаем запрос как есть
    - Если есть и ключ известен:
      - Хэш тела совпадает → возвращаем сохранённый ответ
      - Хэш тела отличается → 409 Conflict
    - Если ключ новый — выполняем запрос, кешируем ответ и возвращаем его
    """

    def __init__(self, app, ttl_seconds: int = 72 * 3600) -> None:  # 72 часа
        super().__init__(app)
        self.ttl_seconds = ttl_seconds
        self._store: Dict[str, Tuple[float, str, int, Dict[str, str], bytes]] = {}
        self._lock = threading.Lock()

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        # Применяем только к методам, которые модифицируют состояние
        if request.method not in {"POST", "PUT", "PATCH", "DELETE"}:
            return await call_next(request)

        idem_key = request.headers.get("Idempotency-Key")
        if not idem_key:
            return await call_next(request)

        # Читаем тело для сравнения и пробрасываем его дальше
        body = await request.body()

        async def receive() -> dict:
            return {"type": "http.request", "body": body, "more_body": False}

        request = Request(request.scope, receive)  # type: ignore[assignment]

        now = time.time()
        body_hash = hashlib.sha256(body).hexdigest()

        with self._lock:
            # Очистка просроченных ключей
            expired = [k for k, (ts, *_rest) in self._store.items() if ts + self.ttl_seconds < now]
            for k in expired:
                self._store.pop(k, None)

            if idem_key in self._store:
                ts, stored_hash, status_code, headers, content = self._store[idem_key]
                if stored_hash == body_hash:
                    # Возвращаем прежний ответ
                    return Response(content=content, status_code=status_code, headers=headers)
                return JSONResponse(
                    status_code=409,
                    content={"detail": "Idempotency key conflict: different request body"},
                )

        # Новый ключ — выполняем запрос
        response = await call_next(request)

        # Считываем тело ответа
        chunks = []
        async for section in response.body_iterator:  # type: ignore[attr-defined]
            chunks.append(section)
        content_bytes = b"".join(chunks)

        # Подготавливаем новый Response (оригинальный уже итерирован)
        new_response = Response(
            content=content_bytes,
            status_code=response.status_code,
            headers=dict(response.headers),
            media_type=getattr(response, "media_type", None),
        )

        with self._lock:
            self._store[idem_key] = (now, body_hash, new_response.status_code, dict(new_response.headers), content_bytes)

        return new_response


