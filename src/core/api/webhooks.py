from __future__ import annotations

import hmac
import json
import os
from hashlib import sha256

from fastapi import APIRouter, Header, HTTPException, Request

from ..db import session_scope


router = APIRouter(prefix="/internal/webhooks")


def _verify(signature: str, body_bytes: bytes, secret: str) -> bool:
    mac = hmac.new(secret.encode("utf-8"), msg=body_bytes, digestmod=sha256).hexdigest()
    return hmac.compare_digest(mac, signature)


@router.post("/orders.status_changed")
async def orders_status_changed(request: Request, x_signature: str = Header(alias="X-Signature")):
    secret = os.getenv("WEBHOOK_SECRET", "dev-secret")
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
        s.execute(t.insert().values(event_type="orders.status_changed", payload=data))
        s.commit()
    return {"ok": True}


