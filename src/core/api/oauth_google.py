from __future__ import annotations

import os
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, HTTPException

from ..db import session_scope
from ..repositories.users import UsersRepository
from ..repositories.oauth_accounts import OAuthAccountsRepository

from .oauth_demo import require_demo_oauth


router = APIRouter(
    prefix="/auth/google",
    tags=["auth"],
    dependencies=[Depends(require_demo_oauth)],
)


@router.get(
    "/start",
    summary="OAuth2 Google start / Начало OAuth2 Google",
    description=(
        "English: Returns an authorization URL (dev placeholder).\n\n"
        "Русский: Возвращает ссылку авторизации (заглушка для dev)."
    ),
    responses={200: {"description": "OK"}},
)
def google_start() -> dict:
    # В реальности делали бы state/nonce и редирект на Google. Для dev отдаём URL-заглушку
    client_id = os.getenv("GOOGLE_CLIENT_ID", "dev-client")
    redirect_uri = os.getenv("GOOGLE_REDIRECT_URI", "http://localhost:8000/api/v1/auth/google/callback")
    url = "https://accounts.google.com/o/oauth2/v2/auth?" + urlencode(
        {
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": "openid email profile",
        }
    )
    return {"auth_url": url}


@router.get(
    "/callback",
    summary="OAuth2 Google callback / Callback OAuth2 Google",
    responses={200: {"description": "OK"}, 400: {"description": "Unsupported in tests"}},
)
def google_callback(code: str | None = None) -> dict:
    # Dev режим: code=dev, email берём из переменной окружения
    if code == "dev":
        email = os.getenv("DEV_GOOGLE_EMAIL", "dev@example.com")
        subject = "dev-subject"
    else:
        # В реальности обменивали бы code на токен и запрашивали userinfo; здесь откажем
        raise HTTPException(status_code=400, detail="unsupported_in_tests")

    with session_scope() as s:
        users = UsersRepository(s)
        oauth = OAuthAccountsRepository(s)
        existing = users.get_by_email(email)
        if existing is None:
            # создаём пользователя подтверждённым
            uid = users.create(email, "")
            users.confirm(uid)
        else:
            uid = int(existing["id"])  # type: ignore[assignment]

        if oauth.find("google", subject) is None:
            oauth.create("google", subject, email, uid)
        s.commit()
    return {"status": "ok", "email": email}


