from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Header
from pydantic import BaseModel, ConfigDict, FiniteFloat

from ..repositories.offer_batch import OfferBatchRepository
from .offer_batch_common import persist_batch


class PriceModel(BaseModel):
    offer_id: str
    price_type: str
    amount: FiniteFloat

    currency: Optional[str] = "RUB"
    vat: Optional[float] = None
    valid_from: Optional[str] = None
    valid_to: Optional[str] = None
    updated_at: Optional[str] = None

    model_config = ConfigDict(extra="allow")


router = APIRouter(tags=["prices"])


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
    return persist_batch(items, idempotency_key, PriceModel, "price", OfferBatchRepository.upsert_price)
