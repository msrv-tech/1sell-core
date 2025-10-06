from __future__ import annotations

import hashlib
import json
import threading
from typing import Any, Dict, List, Optional, Tuple

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, ConfigDict, ValidationError


class StockModel(BaseModel):
    warehouse_id: str
    offer_id: str
    qty: float

    updated_at: Optional[str] = None

    model_config = ConfigDict(extra="allow")


class BatchError(BaseModel):
    index: int
    code: str
    message: str
    details: Optional[Dict[str, Any]] = None


class BatchResult(BaseModel):
    succeeded: int
    failed: int
    errors: Optional[List[BatchError]] = None


router = APIRouter()

_stocks_store: Dict[Tuple[str, str], Dict[str, Any]] = {}
_idempotency_store: Dict[str, Tuple[str, Dict[str, Any]]] = {}
_lock = threading.Lock()


def _hash_body(items: List[Dict[str, Any]]) -> str:
    normalized = json.dumps(items, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


@router.post("/stocks:batch")
def stocks_batch(
    items: List[Dict[str, Any]],
    idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
):
    body_hash = _hash_body(items)
    with _lock:
        if idempotency_key and idempotency_key in _idempotency_store:
            stored_hash, stored_response = _idempotency_store[idempotency_key]
            if stored_hash == body_hash:
                return stored_response
            raise HTTPException(status_code=409, detail="Idempotency key conflict: different request body")

    succeeded = 0
    errors: List[BatchError] = []

    for idx, raw in enumerate(items):
        try:
            stock = StockModel.model_validate(raw)
        except ValidationError as ve:
            errors.append(
                BatchError(
                    index=idx,
                    code="validation_error",
                    message="Invalid stock",
                    details={"errors": ve.errors()},
                )
            )
            continue

        key = (stock.warehouse_id, stock.offer_id)
        with _lock:
            _stocks_store[key] = raw
        succeeded += 1

    result = BatchResult(succeeded=succeeded, failed=len(errors), errors=errors or None)
    response_dict = json.loads(result.model_dump_json())

    with _lock:
        if idempotency_key:
            _idempotency_store[idempotency_key] = (body_hash, response_dict)

    return response_dict


