from __future__ import annotations

import hashlib
import json
import threading
from typing import Any, Dict, List, Optional, Tuple

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, ConfigDict, ValidationError


class PriceModel(BaseModel):
    offer_id: str
    price_type: str
    amount: float

    currency: Optional[str] = "RUB"
    vat: Optional[float] = None
    valid_from: Optional[str] = None
    valid_to: Optional[str] = None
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


router = APIRouter(tags=["prices"])

_prices_store: Dict[Tuple[str, str], Dict[str, Any]] = {}
_idempotency_store: Dict[str, Tuple[str, Dict[str, Any]]] = {}
_lock = threading.Lock()


def _hash_body(items: List[Dict[str, Any]]) -> str:
    normalized = json.dumps(items, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


@router.post(
    "/prices:batch",
    summary="Batch upsert prices / Пакетный апдейт цен",
    description=(
        "English: Upserts price records (offer_id + price_type). Idempotent via Idempotency-Key.\n\n"
        "Русский: Выполняет upsert цен (offer_id + price_type). Идемпотентность через Idempotency-Key."
    ),
    responses={200: {"description": "Batch result"}, 409: {"description": "Conflict"}, 422: {"description": "Validation error"}},
)
def prices_batch(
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
            price = PriceModel.model_validate(raw)
        except ValidationError as ve:
            errors.append(
                BatchError(
                    index=idx,
                    code="validation_error",
                    message="Invalid price",
                    details={"errors": ve.errors()},
                )
            )
            continue

        key = (price.offer_id, price.price_type)
        with _lock:
            _prices_store[key] = raw
        succeeded += 1

    result = BatchResult(succeeded=succeeded, failed=len(errors), errors=errors or None)
    response_dict = json.loads(result.model_dump_json())

    with _lock:
        if idempotency_key:
            _idempotency_store[idempotency_key] = (body_hash, response_dict)

    return response_dict


