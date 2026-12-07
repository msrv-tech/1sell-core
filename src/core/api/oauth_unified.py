from __future__ import annotations

import os
import secrets
from urllib.parse import urlencode
from typing import Dict, Any

from fastapi import APIRouter, Depends, HTTPException, Request

from ..db import session_scope
from ..repositories.users import UsersRepository
from ..repositories.oauth_accounts import OAuthAccountsRepository

from .oauth_demo import require_demo_oauth


router = APIRouter(
    tags=["auth", "oauth"],
    dependencies=[Depends(require_demo_oauth)],
)


def get_oauth_config(provider: str) -> Dict[str, str]:
    """Получает конфигурацию OAuth провайдера"""
    if provider == "google":
        return {
            "client_id": os.getenv("GOOGLE_CLIENT_ID", "dev-client"),
            "client_secret": os.getenv("GOOGLE_CLIENT_SECRET", "dev-secret"),
            "redirect_uri": os.getenv(
                "GOOGLE_REDIRECT_URI",
                "http://localhost:8000/api/v1/auth/oauth/google/callback",
            ),
            "auth_url": "https://accounts.google.com/o/oauth2/v2/auth",
            "token_url": "https://oauth2.googleapis.com/token",
            "userinfo_url": "https://www.googleapis.com/oauth2/v2/userinfo",
            "scope": "openid email profile",
        }
    elif provider == "vk":
        return {
            "client_id": os.getenv("VK_CLIENT_ID", "dev-client"),
            "client_secret": os.getenv("VK_CLIENT_SECRET", "dev-secret"),
            "redirect_uri": os.getenv(
                "VK_REDIRECT_URI", "http://localhost:8000/api/v1/auth/oauth/vk/callback"
            ),
            "auth_url": "https://oauth.vk.com/authorize",
            "token_url": "https://oauth.vk.com/access_token",
            "userinfo_url": "https://api.vk.com/method/users.get",
            "scope": "email",
            "v": "5.199",
        }
    else:
        raise HTTPException(status_code=400, detail=f"Unsupported provider: {provider}")


@router.get("/auth/oauth/{provider}/start")
def oauth_start(provider: str, request: Request) -> Dict[str, str]:
    """Начинает OAuth поток для указанного провайдера"""
    if provider not in ["google", "vk"]:
        raise HTTPException(status_code=400, detail=f"Unsupported provider: {provider}")

    config = get_oauth_config(provider)

    # Генерируем state для CSRF защиты
    state = secrets.token_urlsafe(32)

    # Сохраняем state в сессии (в реальной реализации)
    # Для простоты пока возвращаем в ответе
    params = {
        "client_id": config["client_id"],
        "redirect_uri": config["redirect_uri"],
        "response_type": "code",
        "scope": config["scope"],
        "state": state,
    }

    # Добавляем специфичные для VK параметры
    if provider == "vk":
        params["v"] = config["v"]

    auth_url = config["auth_url"] + "?" + urlencode(params)

    return {
        "auth_url": auth_url,
        "state": state,  # В реальной реализации state не должен возвращаться
    }


@router.get("/auth/oauth/{provider}/callback")
def oauth_callback(
    provider: str,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
) -> Dict[str, Any]:
    """Обрабатывает callback от OAuth провайдера"""
    if provider not in ["google", "vk"]:
        raise HTTPException(status_code=400, detail=f"Unsupported provider: {provider}")

    # Проверяем ошибки от провайдера
    if error:
        raise HTTPException(status_code=400, detail=f"OAuth error: {error}")

    if not code:
        raise HTTPException(status_code=400, detail="Missing authorization code")

    # В реальной реализации здесь была бы проверка state для CSRF защиты
    # и обмен code на access_token

    # Для dev режима используем заглушки
    if code == "dev":
        if provider == "google":
            email = os.getenv("DEV_GOOGLE_EMAIL", "dev@example.com")
            subject = "dev-subject"
        elif provider == "vk":
            email = os.getenv("DEV_VK_EMAIL", "devvk@example.com")
            subject = "dev-vk-subject"
    else:
        # В реальной реализации здесь был бы обмен code на токен
        raise HTTPException(
            status_code=400, detail="Real OAuth flow not implemented yet"
        )

    with session_scope() as s:
        users = UsersRepository(s)
        oauth = OAuthAccountsRepository(s)

        # Проверяем существующего пользователя
        existing_user = users.get_by_email(email)

        if existing_user is None:
            # Создаем нового пользователя (OTP-only)
            uid = users.create(email, None)
            users.confirm(uid)
        else:
            uid = int(existing_user["id"])

        # Проверяем существующую OAuth связь
        existing_oauth = oauth.find(provider, subject)
        if existing_oauth is None:
            oauth.create(provider, subject, email, uid)

        s.commit()

    return {"status": "ok", "email": email, "provider": provider, "user_id": uid}
