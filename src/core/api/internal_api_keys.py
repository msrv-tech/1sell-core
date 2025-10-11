from __future__ import annotations

import secrets
from typing import Optional

import os
from fastapi import APIRouter, Depends, Header, HTTPException

from ..db import session_scope
from ..repositories.api_keys import ApiKeysRepository


_SHOW_INTERNAL = os.getenv("DOCS_INTERNAL", "0") == "1"
router = APIRouter(prefix="/internal/api-keys", tags=["internal"], include_in_schema=_SHOW_INTERNAL)


def _require_internal(header: Optional[str] = Header(default=None, alias="X-Internal-Token")) -> None:
    expected = (header or "").strip()
    allow = (expected and expected == "dev-internal") or False
    if not allow:
        raise HTTPException(status_code=401, detail="unauthorized")


@router.get(
    "",
    dependencies=[Depends(_require_internal)],
    summary="List API keys / Список API-ключей",
    responses={200: {"description": "OK"}, 401: {"description": "Unauthorized"}},
)
def list_keys():
    with session_scope() as s:
        repo = ApiKeysRepository(s)
        return repo.list_all()


@router.post(
    "",
    dependencies=[Depends(_require_internal)],
    summary="Create API key / Создать API-ключ",
    responses={200: {"description": "Created"}, 401: {"description": "Unauthorized"}},
)
def create_key(role: str):
    key = secrets.token_urlsafe(24)
    with session_scope() as s:
        repo = ApiKeysRepository(s)
        repo.create(key, role)
        s.commit()
    return {"key": key, "role": role}


@router.patch(
    "/{key}/disable",
    dependencies=[Depends(_require_internal)],
    summary="Disable API key / Отключить API-ключ",
    responses={200: {"description": "OK"}, 401: {"description": "Unauthorized"}, 404: {"description": "Not found"}},
)
def disable_key(key: str):
    with session_scope() as s:
        repo = ApiKeysRepository(s)
        updated = repo.set_enabled(key, False)
        s.commit()
    if not updated:
        raise HTTPException(status_code=404, detail="not_found")
    return {"ok": True}


