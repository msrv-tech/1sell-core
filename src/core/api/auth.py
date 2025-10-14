from __future__ import annotations

import hashlib
import os
from datetime import datetime, timedelta, timezone
from typing import Optional  # noqa: F401 - kept for forward compatibility

import secrets

from fastapi import APIRouter, HTTPException, Header, Request, Response
from pydantic import BaseModel, EmailStr

from ..db import session_scope
from ..repositories.users import UsersRepository
from ..repositories.email_verifications import EmailVerificationsRepository
from .health import Counter, _registry  # reuse prometheus registry
from ..repositories.user_sessions import UserSessionsRepository
from ..repositories.email_outbox import EmailOutboxRepository
from ..services.email_templates import render_signup_verification, render_password_reset
from ..repositories.password_resets import PasswordResetsRepository
from sqlalchemy import MetaData, Table, insert, update


router = APIRouter()


_signup_total = Counter("auth_signup_total", "Total signups", registry=_registry)
_confirm_total = Counter("auth_confirm_total", "Total confirmations", registry=_registry)
_token_issued_total = Counter("auth_token_issued_total", "Total auth tokens issued", registry=_registry)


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
def signup(
    req: SignupRequest,
    request: Request,
    accept_language: str | None = Header(default=None, alias="Accept-Language"),
):
    with session_scope() as s:
        users = UsersRepository(s)
        existing = users.get_by_email(str(req.email))
        ver_repo = EmailVerificationsRepository(s)
        if existing:
            # Всегда генерируем новый код и письмо в outbox (идемпотентность на уровне последнего письма)
            code = hashlib.sha1((str(req.email) + str(datetime.now().timestamp())).encode("utf-8")).hexdigest()[:6]
            ver_repo.create(int(existing["id"]), code, datetime.now(timezone.utc) + timedelta(minutes=30))
            # локаль
            hdr = (accept_language or request.headers.get("accept-language") or "").lower()
            if "ru" in hdr:
                loc = "ru"
            elif "en" in hdr:
                loc = "en"
            else:
                loc = accept_language or request.headers.get("accept-language") or "en"
            tpl = render_signup_verification(loc, code)
            EmailOutboxRepository(s).enqueue(
                str(req.email), tpl["subject"], tpl["body"], loc, "signup_verification", {"code": code}
            )
            s.commit()
            if os.getenv("EXPOSE_CONFIRM_CODE") == "1":
                return {"status": "ok", "code": code}
            return {"status": "ok"}
        uid = users.create(str(req.email), _hash_password(req.password))
        # создаём верификацию
        code = hashlib.sha1((str(req.email) + str(datetime.now().timestamp())).encode("utf-8")).hexdigest()[:6]
        ver_repo.create(uid, code, datetime.now(timezone.utc) + timedelta(minutes=30))
        # письмо в исходящие
        hdr = (accept_language or request.headers.get("accept-language") or "").lower()
        if "ru" in hdr:
            loc = "ru"
        elif "en" in hdr:
            loc = "en"
        else:
            loc = accept_language or request.headers.get("accept-language") or "en"
        tpl = render_signup_verification(loc, code)
        EmailOutboxRepository(s).enqueue(str(req.email), tpl["subject"], tpl["body"], loc, "signup_verification", {"code": code})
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


class TokenRequest(BaseModel):
    email: EmailStr
    password: str


@router.post("/auth/token")
def token(req: TokenRequest, request: Request, response: Response):
    with session_scope() as s:
        users = UsersRepository(s)
        u = users.get_by_email(str(req.email))
        if not u or _hash_password(req.password) != u.get("password_hash"):
            raise HTTPException(status_code=401, detail="invalid_credentials")
        # access/refresh
        access = secrets.token_urlsafe(24)
        refresh = secrets.token_urlsafe(32)
        expires = datetime.now(timezone.utc) + timedelta(days=30)
        UserSessionsRepository(s).create(int(u["id"]), refresh, expires)

        # merge guest cart -> user cart if guest_token present
        guest_token = request.cookies.get("guest_token")
        if guest_token:
            md = MetaData()
            t_carts = Table("carts", md, autoload_with=s.bind)
            t_items = Table("cart_items", md, autoload_with=s.bind)

            # найти гостевую и пользовательскую корзины
            guest_cart = s.execute(t_carts.select().where(t_carts.c.guest_token == guest_token)).mappings().first()
            user_cart = s.execute(t_carts.select().where(t_carts.c.user_id == str(u["id"]))).mappings().first()
            if guest_cart and not user_cart:
                # просто привязываем гостевую корзину к пользователю
                s.execute(update(t_carts).where(t_carts.c.id == guest_cart["id"]).values(user_id=str(u["id"])))
                from ..api.health import inc_cart_merge  # local import to avoid cycles
                inc_cart_merge()
            elif guest_cart and user_cart:
                # мержим позиции: qty суммируется
                g_items = s.execute(t_items.select().where(t_items.c.cart_id == guest_cart["id"])).mappings().all()
                for gi in g_items:
                    existing = s.execute(
                        t_items.select().where(t_items.c.cart_id == user_cart["id"], t_items.c.offer_id == gi["offer_id"]).limit(1)
                    ).mappings().first()
                    if existing:
                        s.execute(
                            update(t_items)
                            .where(t_items.c.cart_id == user_cart["id"], t_items.c.offer_id == gi["offer_id"])
                            .values(qty=existing["qty"] + gi["qty"])
                        )
                    else:
                        s.execute(
                            insert(t_items).values(
                                cart_id=user_cart["id"],
                                offer_id=gi["offer_id"],
                                qty=gi["qty"],
                                price_snapshot=gi["price_snapshot"],
                                tenant_id=guest_cart["tenant_id"],
                            )
                        )
                # удаляем гостевую корзину
                s.execute(t_items.delete().where(t_items.c.cart_id == guest_cart["id"]))
                s.execute(t_carts.delete().where(t_carts.c.id == guest_cart["id"]))
                from ..api.health import inc_cart_merge  # local import
                inc_cart_merge()

        s.commit()
        _token_issued_total.inc()
        # сбрасываем гостевую cookie, чтобы браузер не держал устаревший guest_token
        response.delete_cookie("guest_token", path="/")
        return {"access_token": access, "token_type": "bearer", "refresh_token": refresh}


class RefreshRequest(BaseModel):
    refresh_token: str


@router.post("/auth/token/refresh")
def token_refresh(req: RefreshRequest):
    with session_scope() as s:
        repo = UserSessionsRepository(s)
        rec = repo.get_valid(req.refresh_token)
        if not rec:
            raise HTTPException(status_code=401, detail="invalid_refresh")
        # rotate refresh
        repo.revoke(req.refresh_token)
        new_refresh = secrets.token_urlsafe(32)
        repo.create(int(rec["user_id"]), new_refresh, datetime.now(timezone.utc) + timedelta(days=30))
        s.commit()
        return {"access_token": secrets.token_urlsafe(24), "token_type": "bearer", "refresh_token": new_refresh}


@router.post("/auth/logout")
def logout(req: RefreshRequest):
    with session_scope() as s:
        repo = UserSessionsRepository(s)
        repo.revoke(req.refresh_token)
        s.commit()
        return {"status": "ok"}


class ResetStartRequest(BaseModel):
    email: EmailStr


@router.post("/auth/password/reset/start")
def password_reset_start(
    req: ResetStartRequest,
    request: Request,
    accept_language: str | None = Header(default=None, alias="Accept-Language"),
):
    with session_scope() as s:
        users = UsersRepository(s)
        u = users.get_by_email(str(req.email))
        if not u:
            return {"status": "ok"}
        code = hashlib.sha1((str(req.email) + str(datetime.now().timestamp())).encode("utf-8")).hexdigest()[:6]
        PasswordResetsRepository(s).create(int(u["id"]), code, datetime.now(timezone.utc) + timedelta(minutes=30))
        hdr = (accept_language or request.headers.get("accept-language") or "").lower()
        if "ru" in hdr:
            loc = "ru"
        elif "en" in hdr:
            loc = "en"
        else:
            loc = accept_language or request.headers.get("accept-language") or "en"
        tpl = render_password_reset(loc, code)
        EmailOutboxRepository(s).enqueue(str(req.email), tpl["subject"], tpl["body"], loc, "password_reset", {"code": code})
        s.commit()
        return {"status": "ok"}


class ResetConfirmRequest(BaseModel):
    email: EmailStr
    code: str
    new_password: str


@router.post("/auth/password/reset/confirm")
def password_reset_confirm(req: ResetConfirmRequest):
    with session_scope() as s:
        users = UsersRepository(s)
        u = users.get_by_email(str(req.email))
        if not u:
            return {"status": "not_found"}
        repo = PasswordResetsRepository(s)
        rec = repo.get_valid(int(u["id"]), req.code)
        if not rec:
            return {"status": "invalid"}
        repo.consume(int(rec["id"]))
        # save new password
        from sqlalchemy import MetaData, Table, update

        t = Table("users", MetaData(), autoload_with=s.bind)
        s.execute(update(t).where(t.c.id == int(u["id"])).values(password_hash=_hash_password(req.new_password)))
        s.commit()
        return {"status": "ok"}


