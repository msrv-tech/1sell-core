from __future__ import annotations

import hashlib
import os
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter
from pydantic import BaseModel, EmailStr

from ..db import session_scope
from ..repositories.users import UsersRepository
from ..repositories.email_verifications import EmailVerificationsRepository
from .health import Counter, _registry  # reuse prometheus registry


router = APIRouter()


_signup_total = Counter("auth_signup_total", "Total signups", registry=_registry)
_confirm_total = Counter("auth_confirm_total", "Total confirmations", registry=_registry)


def _hash_password(pw: str) -> str:
    salt = os.getenv("AUTH_PW_SALT", "dev-salt")
    return hashlib.sha256((salt + ":" + pw).encode("utf-8")).hexdigest()


class SignupRequest(BaseModel):
    email: EmailStr
    password: str


class ConfirmRequest(BaseModel):
    email: EmailStr
    code: str


@router.post("/auth/signup")
def signup(req: SignupRequest):
    with session_scope() as s:
        users = UsersRepository(s)
        existing = users.get_by_email(str(req.email))
        ver_repo = EmailVerificationsRepository(s)
        if existing:
            # Идемпотентность: если пользователь уже существует, при EXPOSE_CONFIRM_CODE выдаём новый код
            if os.getenv("EXPOSE_CONFIRM_CODE") == "1":
                code = hashlib.sha1((str(req.email) + str(datetime.now().timestamp())).encode("utf-8")).hexdigest()[:6]
                ver_repo.create(int(existing["id"]), code, datetime.now(timezone.utc) + timedelta(minutes=30))
                s.commit()
                return {"status": "ok", "code": code}
            return {"status": "ok"}
        uid = users.create(str(req.email), _hash_password(req.password))
        # создаём верификацию
        code = hashlib.sha1((str(req.email) + str(datetime.now().timestamp())).encode("utf-8")).hexdigest()[:6]
        ver_repo.create(uid, code, datetime.now(timezone.utc) + timedelta(minutes=30))
        s.commit()
        _signup_total.inc()
        # в реальности тут отправили бы письмо; для тестов вернём code, если включено
        if os.getenv("EXPOSE_CONFIRM_CODE") == "1":
            return {"status": "ok", "code": code}
        return {"status": "ok"}


@router.post("/auth/confirm")
def confirm(req: ConfirmRequest):
    with session_scope() as s:
        users = UsersRepository(s)
        u = users.get_by_email(str(req.email))
        if not u:
            return {"status": "not_found"}
        ver_repo = EmailVerificationsRepository(s)
        ver = ver_repo.get_valid(int(u["id"]), req.code)
        if not ver:
            return {"status": "invalid"}
        users.confirm(int(u["id"]))
        ver_repo.consume(int(ver["id"]))
        s.commit()
        _confirm_total.inc()
        return {"status": "confirmed"}


