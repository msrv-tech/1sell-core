from __future__ import annotations

import hashlib
import os
from datetime import datetime, timedelta, timezone
from typing import Optional  # noqa: F401 - kept for forward compatibility

import secrets

from fastapi import APIRouter, HTTPException, Header, Request, Response, Depends
from fastapi.responses import JSONResponse
from pydantic import BaseModel, EmailStr

from ..db import session_scope
from ..repositories.users import UsersRepository
from ..repositories.email_verifications import EmailVerificationsRepository
from ..repositories.email_otps import EmailOtpsRepository
from ..repositories.refresh_tokens import RefreshTokensRepository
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
    password: str | None = None  # Опциональный для OTP-only режима


class ConfirmRequest(BaseModel):
    email: EmailStr
    code: str


class LoginRequest(BaseModel):
    email: EmailStr
    password: str | None = None  # Опциональный для OTP-only режима
    otp_code: str | None = None  # OTP код для входа


class RefreshRequest(BaseModel):
    refresh_token: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    refresh_token: str
    expires_in: int  # В секундах


class AuthConfig(BaseModel):
    auth_mode: str  # "otp" или "password"
    oauth_providers: list[str]  # ["google", "vk"]
    access_ttl_seconds: int  # TTL access токена в секундах
    refresh_ttl_seconds: int  # TTL refresh токена в секундах


class UserProfile(BaseModel):
    id: int
    email: str
    is_confirmed: bool
    email_confirmed_at: datetime | None
    created_at: datetime


@router.post("/auth/signup")
def signup(
    req: SignupRequest,
    request: Request,
    accept_language: str | None = Header(default=None, alias="Accept-Language"),
):
    """Инициирует регистрацию с отправкой OTP кода"""
    with session_scope() as s:
        users = UsersRepository(s)
        email_otps = EmailOtpsRepository(s)
        existing = users.get_by_email(str(req.email))
        
        # Генерируем 6-значный OTP код
        code = f"{secrets.randbelow(1000000):06d}"
        expires_at = datetime.now(timezone.utc) + timedelta(minutes=10)  # TTL 10 минут
        
        if existing:
            # Пользователь уже существует - отправляем новый OTP код
            email_otps.create(str(req.email), code, expires_at)
        else:
            # Создаем нового пользователя (OTP-only режим)
            password_hash = _hash_password(req.password) if req.password else None
            uid = users.create(str(req.email), password_hash)
            email_otps.create(str(req.email), code, expires_at)
            _signup_total.inc()
        
        # Отправляем письмо с OTP кодом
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
        
        # В dev режиме возвращаем код для тестирования
        if os.getenv("EXPOSE_CONFIRM_CODE") == "1":
            return {"status": "ok", "code": code}
        return {"status": "ok"}


@router.post("/auth/confirm")
def confirm(req: ConfirmRequest):
    """Подтверждает OTP код и завершает регистрацию"""
    with session_scope() as s:
        users = UsersRepository(s)
        email_otps = EmailOtpsRepository(s)
        
        user = users.get_by_email(str(req.email))
        if not user:
            return {"status": "not_found"}
        
        # Проверяем OTP код
        otp_data = email_otps.get_valid(str(req.email), req.code)
        if not otp_data:
            # Уменьшаем количество попыток
            email_otps.decrement_attempts(str(req.email))
            s.commit()
            return {"status": "invalid"}
        
        # Подтверждаем пользователя
        users.confirm(int(user["id"]))
        
        # Удаляем использованный OTP код
        email_otps.consume(str(req.email))
        
        s.commit()
        _confirm_total.inc()
        return {"status": "confirmed"}


@router.post("/auth/login", response_model=TokenResponse)
def login(req: LoginRequest):
    """Вход в систему с поддержкой OTP и паролей"""
    with session_scope() as s:
        users = UsersRepository(s)
        email_otps = EmailOtpsRepository(s)
        refresh_tokens = RefreshTokensRepository(s)
        
        user = users.get_by_email(str(req.email))
        if not user:
            raise HTTPException(status_code=401, detail="invalid_credentials")
        
        # Проверяем способ аутентификации
        if req.otp_code:
            # OTP аутентификация
            otp_data = email_otps.get_valid(str(req.email), req.otp_code)
            if not otp_data:
                email_otps.decrement_attempts(str(req.email))
                s.commit()
                raise HTTPException(status_code=401, detail="invalid_otp")
            
            # Удаляем использованный OTP
            email_otps.consume(str(req.email))
            
        elif req.password:
            # Аутентификация по паролю
            if not user.get("password_hash") or _hash_password(req.password) != user.get("password_hash"):
                raise HTTPException(status_code=401, detail="invalid_credentials")
        else:
            raise HTTPException(status_code=400, detail="password_or_otp_required")
        
        # Генерируем токены
        access_token = secrets.token_urlsafe(32)
        refresh_token = secrets.token_urlsafe(32)
        family_id = secrets.token_urlsafe(16)
        
        # Сроки жизни токенов
        access_expires_in = 15 * 60  # 15 минут
        refresh_expires_at = datetime.now(timezone.utc) + timedelta(days=30)  # 30 дней
        
        # Сохраняем refresh токен
        refresh_tokens.create(int(user["id"]), refresh_token, family_id, refresh_expires_at)
        
        s.commit()
        _token_issued_total.inc()
        
        return TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_in=access_expires_in
        )


class RefreshRequest(BaseModel):
    refresh_token: str


@router.post("/auth/refresh", response_model=TokenResponse)
def refresh(req: RefreshRequest):
    """Обновляет access токен с ротацией refresh токена"""
    with session_scope() as s:
        refresh_tokens = RefreshTokensRepository(s)
        
        # Проверяем валидность refresh токена
        token_data = refresh_tokens.get_valid(req.refresh_token)
        if not token_data:
            raise HTTPException(status_code=401, detail="invalid_refresh_token")
        
        # Отзываем старый refresh токен
        refresh_tokens.revoke_token(req.refresh_token)
        
        # Генерируем новые токены
        new_access_token = secrets.token_urlsafe(32)
        new_refresh_token = secrets.token_urlsafe(32)
        
        # Используем то же семейство токенов для ротации
        family_id = token_data["family_id"]
        expires_at = datetime.now(timezone.utc) + timedelta(days=30)
        
        # Создаем новый refresh токен
        refresh_tokens.create(int(token_data["user_id"]), new_refresh_token, family_id, expires_at)
        
        s.commit()
        
        return TokenResponse(
            access_token=new_access_token,
            refresh_token=new_refresh_token,
            expires_in=15 * 60  # 15 минут
        )


@router.post("/auth/logout")
def logout(req: RefreshRequest):
    """Отзывает refresh токен и завершает сессию"""
    with session_scope() as s:
        refresh_tokens = RefreshTokensRepository(s)
        
        # Отзываем refresh токен
        success = refresh_tokens.revoke_token(req.refresh_token)
        if not success:
            raise HTTPException(status_code=401, detail="invalid_refresh_token")
        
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


def get_current_user(access_token: str = Header(alias="Authorization")) -> dict:
    """Middleware для получения текущего пользователя по access токену"""
    # В реальной реализации здесь была бы проверка JWT токена
    # Для простоты пока возвращаем заглушку
    if not access_token or not access_token.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="invalid_token")
    
    # Извлекаем токен
    token = access_token.replace("Bearer ", "")
    
    # В реальной реализации здесь была бы проверка токена в БД или JWT
    # Пока возвращаем заглушку для тестирования
    return {
        "id": 1,
        "email": "test@example.com",
        "is_confirmed": True,
        "email_confirmed_at": datetime.now(timezone.utc),
        "created_at": datetime.now(timezone.utc)
    }


@router.get("/auth/me", response_model=UserProfile)
def get_me(current_user: dict = Depends(get_current_user)):
    """Возвращает профиль текущего пользователя"""
    return UserProfile(**current_user)




