from __future__ import annotations

from fastapi import Request, HTTPException
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response
from typing import Callable

from ..repositories.access_tokens import AccessTokensRepository
from ..db import session_scope


class UserIdMiddleware(BaseHTTPMiddleware):
    """Middleware для установки заголовка X-User-Id на основе access токена"""
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        # Проверяем, есть ли Authorization заголовок
        auth_header = request.headers.get("Authorization")
        if auth_header and auth_header.startswith("Bearer "):
            token = auth_header.replace("Bearer ", "")
            
            try:
                with session_scope() as s:
                    access_tokens = AccessTokensRepository(s)
                    token_data = access_tokens.get_valid(token)
                    
                    if token_data:
                        # Устанавливаем заголовок X-User-Id
                        request.headers.__dict__["_list"].append(
                            (b"x-user-id", str(token_data["user_id"]).encode())
                        )
            except Exception:
                # Игнорируем ошибки - возможно, токен невалидный
                pass
        
        response = await call_next(request)
        return response
