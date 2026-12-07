from __future__ import annotations

import os
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, HTTPException

from ..db import session_scope
from ..repositories.users import UsersRepository
from ..repositories.oauth_accounts import OAuthAccountsRepository

from .oauth_demo import require_demo_oauth


router = APIRouter(
    prefix="/auth/vk",
    tags=["auth"],
    dependencies=[Depends(require_demo_oauth)],
)


@router.get(
    "/start",
    summary="OAuth2 VK start / Начало OAuth2 VK",
    description=(
        "English: Returns an authorization URL (dev placeholder).\n\n"
        "Русский: Возвращает ссылку авторизации (заглушка для dev)."
    ),
    responses={200: {"description": "OK"}},
)
def vk_start() -> dict:
    client_id = os.getenv("VK_CLIENT_ID", "dev-client")
    redirect_uri = os.getenv("VK_REDIRECT_URI", "http://localhost:8000/api/v1/auth/vk/callback")
    url = "https://oauth.vk.com/authorize?" + urlencode(
        {
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": "email",
            "v": "5.199",
        }
    )
    return {"auth_url": url}


@router.get(
    "/callback",
    summary="OAuth2 VK callback / Callback OAuth2 VK",
    responses={200: {"description": "OK"}, 400: {"description": "Unsupported in tests"}},
)
def vk_callback(code: str | None = None) -> dict:
    if code == "dev":
        email = os.getenv("DEV_VK_EMAIL", "devvk@example.com")
        subject = "dev-vk-subject"
    else:
        raise HTTPException(status_code=400, detail="unsupported_in_tests")

    with session_scope() as s:
        users = UsersRepository(s)
        oauth = OAuthAccountsRepository(s)
        existing = users.get_by_email(email)
        if existing is None:
            uid = users.create(email, "")
            users.confirm(uid)
        else:
            uid = int(existing["id"])  # type: ignore[assignment]
        if oauth.find("vk", subject) is None:
            oauth.create("vk", subject, email, uid)
        s.commit()
    return {"status": "ok", "email": email}


