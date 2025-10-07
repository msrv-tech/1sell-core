from __future__ import annotations

import secrets
from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException

from ..db import session_scope
from ..repositories.api_keys import ApiKeysRepository


router = APIRouter(prefix="/internal/api-keys")


def _require_internal(header: Optional[str] = Header(default=None, alias="X-Internal-Token")) -> None:
    expected = (header or "").strip()
    allow = (expected and expected == "dev-internal") or False
    if not allow:
        raise HTTPException(status_code=401, detail="unauthorized")


@router.get("", dependencies=[Depends(_require_internal)])
def list_keys():
    with session_scope() as s:
        repo = ApiKeysRepository(s)
        return repo.list_all()


@router.post("", dependencies=[Depends(_require_internal)])
def create_key(role: str):
    key = secrets.token_urlsafe(24)
    with session_scope() as s:
        repo = ApiKeysRepository(s)
        repo.create(key, role)
        s.commit()
    return {"key": key, "role": role}


@router.patch("/{key}/disable", dependencies=[Depends(_require_internal)])
def disable_key(key: str):
    with session_scope() as s:
        repo = ApiKeysRepository(s)
        updated = repo.set_enabled(key, False)
        s.commit()
    if not updated:
        raise HTTPException(status_code=404, detail="not_found")
    return {"ok": True}


