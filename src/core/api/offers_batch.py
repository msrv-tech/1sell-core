from __future__ import annotations

import hashlib
import json
import threading
from typing import Any, Dict, List, Optional, Tuple

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, ConfigDict, ValidationError


class OfferModel(BaseModel):
    product_id: str
    sku: str

    # дополнительные необязательные поля из контракта
    id: Optional[str] = None
    barcode: Optional[str] = None
    attributes: Optional[Dict[str, Any]] = None
    dimensions: Optional[Dict[str, Any]] = None
    weight: Optional[float] = None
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


router = APIRouter(tags=["offers"])


_offers_store: Dict[Tuple[str, str], Dict[str, Any]] = {}
_idempotency_store: Dict[str, Tuple[str, Dict[str, Any]]] = {}
_lock = threading.Lock()


def _hash_body(items: List[Dict[str, Any]]) -> str:
    normalized = json.dumps(items, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


@router.post(
    "/offers:batch",
    summary="Batch upsert offers / Пакетный апдейт предложений",
    description=(
        "English: Upserts offers (product_id + sku). Idempotent via Idempotency-Key.\n\n"
        "Русский: Выполняет upsert предложений (product_id + sku). Идемпотентность через Idempotency-Key."
    ),
    responses={200: {"description": "Batch result"}, 409: {"description": "Conflict"}, 422: {"description": "Validation error"}},
)
def offers_batch(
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
            offer = OfferModel.model_validate(raw)
        except ValidationError as ve:
            errors.append(
                BatchError(
                    index=idx,
                    code="validation_error",
                    message="Invalid offer",
                    details={"errors": ve.errors()},
                )
            )
            continue

        key = (offer.product_id, offer.sku)
        with _lock:
            _offers_store[key] = raw
        succeeded += 1

    result = BatchResult(succeeded=succeeded, failed=len(errors), errors=errors or None)
    response_dict = json.loads(result.model_dump_json())

    with _lock:
        if idempotency_key:
            _idempotency_store[idempotency_key] = (body_hash, response_dict)

    return response_dict


