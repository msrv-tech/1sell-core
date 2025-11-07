from __future__ import annotations

import os
from fastapi import APIRouter
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from .. import address_config as address_config_module  # type: ignore


router = APIRouter(tags=["meta"])


class AuthConfig(BaseModel):
    auth_mode: str  # "otp" или "password"
    oauth_providers: list[str]  # ["google", "vk"]
    access_ttl_seconds: int  # TTL access токена в секундах
    refresh_ttl_seconds: int  # TTL refresh токена в секундах


class AddressAutocompleteConfig(BaseModel):
    enabled: bool  # Включены ли подсказки адреса
    provider: str  # Провайдер подсказок (dadata)
    country: str  # Страна по умолчанию (ISO-код)


def get_auth_config() -> AuthConfig:
    """Получает конфигурацию аутентификации из переменных окружения"""
    auth_mode = os.getenv("AUTH_MODE", "otp")
    oauth_providers_str = os.getenv("OAUTH_PROVIDERS", "google,vk")

    # Безопасный парсинг TTL значений
    try:
        access_ttl = int(os.getenv("ACCESS_TTL_SECONDS", "900"))
    except (ValueError, TypeError):
        access_ttl = 900

    try:
        refresh_ttl = int(os.getenv("REFRESH_TTL_SECONDS", "2592000"))
    except (ValueError, TypeError):
        refresh_ttl = 2592000

    # Парсим список OAuth провайдеров
    oauth_providers = [p.strip() for p in oauth_providers_str.split(",") if p.strip()]

    return AuthConfig(
        auth_mode=auth_mode,
        oauth_providers=oauth_providers,
        access_ttl_seconds=access_ttl,
        refresh_ttl_seconds=refresh_ttl,
    )


@router.get("/meta/auth-config", response_model=AuthConfig)
def get_auth_config_endpoint():
    """Публичная конфигурация авторизации для headless витрины"""
    config = get_auth_config()

    # Возвращаем ответ с кэш-заголовками
    response = JSONResponse(content=config.model_dump())
    response.headers["Cache-Control"] = "public, max-age=60"
    response.headers["ETag"] = f'"{hash(str(config.model_dump()))}"'

    return response


def get_address_config() -> AddressAutocompleteConfig:
    """Получает конфигурацию автодополнения адресов"""
    config = address_config_module.address_config
    return AddressAutocompleteConfig(
        enabled=config.enabled,
        provider=config.provider.value,
        country=config.default_country,
    )


@router.get("/meta/address-config", response_model=AddressAutocompleteConfig)
def get_address_config_endpoint():
    """Публичная конфигурация автодополнения адреса"""
    config = get_address_config()

    # Возвращаем ответ с кэш-заголовками
    response = JSONResponse(content=config.model_dump())
    response.headers["Cache-Control"] = "public, max-age=60"
    response.headers["ETag"] = f'"{hash(str(config.model_dump()))}"'

    return response
