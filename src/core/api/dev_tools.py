from __future__ import annotations

import os
from datetime import datetime, timedelta
from fastapi import APIRouter, HTTPException
from sqlalchemy import MetaData, Table, delete

from ..db import session_scope


router = APIRouter(tags=["dev"])  # dev-only endpoints


def _ensure_dev() -> None:
    if os.getenv("ENV", "dev") != "dev":
        raise HTTPException(status_code=403, detail="forbidden_in_non_dev")


@router.post("/dev/reset", status_code=204, summary="Reset demo data / Сбросить демо-данные")
def dev_reset() -> None:
    _ensure_dev()
    with session_scope() as s:
        md = MetaData()
        # очищаем зависимые сначала
        for name in ["order_items", "orders", "stocks", "prices", "offers", "products", "coupons"]:
            t = Table(name, md, autoload_with=s.bind)
            s.execute(delete(t))
        s.commit()
