from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Header
from pydantic import BaseModel, ConfigDict

from ..repositories.offer_batch import OfferBatchRepository
from .offer_batch_common import persist_batch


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


router = APIRouter(tags=["offers"])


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
    return persist_batch(items, idempotency_key, OfferModel, "offer", OfferBatchRepository.upsert_offer)
