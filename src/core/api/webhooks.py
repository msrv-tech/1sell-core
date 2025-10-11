from __future__ import annotations

import hmac
import json
import os
from hashlib import sha256
from typing import Dict

import os
from fastapi import APIRouter, Header, HTTPException, Request

from ..db import session_scope


_SHOW_INTERNAL = os.getenv("DOCS_INTERNAL", "0") == "1"
router = APIRouter(prefix="/internal/webhooks", tags=["webhooks"], include_in_schema=_SHOW_INTERNAL)


def _verify(signature: str, body_bytes: bytes, secret: str) -> bool:
    mac = hmac.new(secret.encode("utf-8"), msg=body_bytes, digestmod=sha256).hexdigest()
    return hmac.compare_digest(mac, signature)


def _load_channel_secrets() -> Dict[str, str]:
    # формат: WEBHOOK_SECRETS="orders.status_changed:sec1,prices.updated:sec2"
    raw = os.getenv("WEBHOOK_SECRETS", "")
    result: Dict[str, str] = {}
    for part in raw.split(","):
        part = part.strip()
        if not part:
            continue
        if ":" not in part:
            # игнорируем некорректные элементы
            continue
        channel, secret = part.split(":", 1)
        result[channel.strip()] = secret.strip()
    return result


def _resolve_secret(channel: str) -> str:
    # Сначала канал-специфичный секрет, затем общий WEBHOOK_SECRET, затем dev дефолт
    mapping = _load_channel_secrets()
    return mapping.get(channel) or os.getenv("WEBHOOK_SECRET", "dev-secret")


async def _handle_channel(request: Request, channel: str, x_signature: str) -> dict:
    secret = _resolve_secret(channel)
    body = await request.body()
    if not _verify(x_signature or "", body, secret):
        raise HTTPException(status_code=401, detail="invalid_signature")

    try:
        data = json.loads(body.decode("utf-8"))
    except Exception:
        raise HTTPException(status_code=400, detail="invalid_json")

    with session_scope() as s:
        from sqlalchemy import Table, MetaData

        md = MetaData()
        t = Table("incoming_events", md, autoload_with=s.bind)
        s.execute(t.insert().values(event_type=channel, payload=data))
        s.commit()
    return {"ok": True}


@router.post(
    "/orders.status_changed",
    summary="Webhook: order status changed / Изменение статуса заказа",
    description=(
        "English: Verifies HMAC signature (X-Signature) and stores event.\n\n"
        "Русский: Проверяет HMAC-подпись (X-Signature) и сохраняет событие."
    ),
    responses={200: {"description": "OK"}, 401: {"description": "Invalid signature"}, 400: {"description": "Invalid JSON"}},
)
async def orders_status_changed(request: Request, x_signature: str = Header(alias="X-Signature")):
    return await _handle_channel(request, "orders.status_changed", x_signature)


@router.post(
    "/{channel}",
    summary="Generic webhook / Универсальный вебхук",
    description="English/Russian: same logic as specific channels; verifies signature and stores event.",
)
async def webhooks_channel(channel: str, request: Request, x_signature: str = Header(alias="X-Signature")):
    # Общий обработчик для любых каналов
    return await _handle_channel(request, channel, x_signature)


