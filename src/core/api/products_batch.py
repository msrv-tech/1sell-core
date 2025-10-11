from __future__ import annotations

import hashlib
import json
import threading
from typing import Any, Dict, List, Optional, Tuple

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, ConfigDict, ValidationError


class ProductModel(BaseModel):
    """Pydantic-модель для валидации отдельного Product согласно контракту.

    Разрешаем дополнительные поля, чтобы не падать на неизвестных атрибутах.
    """

    external_id: str
    title: str

    # Опциональные поля контракта; делаем их необязательными для простоты
    id: Optional[str] = None
    description: Optional[str] = None
    brand: Optional[str] = None
    category: Optional[str] = None
    images: Optional[List[str]] = None
    attributes: Optional[Dict[str, Any]] = None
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


router = APIRouter(tags=["products"], dependencies=[])


# Простейшее мультиарендное хранилище и идемпотентность: ключ = tenant_id
_products_store: Dict[str, Dict[str, Dict[str, Any]]] = {}
_idempotency_store: Dict[str, Dict[str, Tuple[str, Dict[str, Any]]]] = {}
_lock = threading.Lock()


def _hash_body(items: List[Dict[str, Any]]) -> str:
    # Стабильный хэш по нормализованному JSON
    normalized = json.dumps(items, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


@router.post(
    "/products:batch",
    summary="Batch upsert products / Пакетный апдейт продуктов",
    description=(
        "English: Validates and upserts a list of products by external_id. Supports idempotency via Idempotency-Key header.\n\n"
        "Русский: Валидирует и выполняет upsert списка продуктов по external_id. Поддерживает идемпотентность через заголовок Idempotency-Key."
    ),
    responses={
        200: {
            "description": "Batch result",
            "content": {"application/json": {"examples": {"ok": {"value": {"succeeded": 1, "failed": 0}}}}},
        },
        409: {"description": "Idempotency conflict"},
        422: {"description": "Validation error"},
    },
)
def products_batch(
    items: List[Dict[str, Any]],
    idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
):
    # Вычисляем tenant
    try:
        from ..mw.tenant import get_tenant_id  # type: ignore

        tenant_id = get_tenant_id()
    except Exception:
        tenant_id = "default"

    # Проверка идемпотентности по ключу в рамках tenant
    body_hash = _hash_body(items)
    with _lock:
        if idempotency_key:
            tenant_map = _idempotency_store.setdefault(tenant_id, {})
            if idempotency_key in tenant_map:
                stored_hash, stored_response = tenant_map[idempotency_key]
                if stored_hash == body_hash:
                    # Повтор с тем же телом → вернуть прежний ответ
                    return stored_response
                # Иной запрос под тем же ключом → конфликт
                raise HTTPException(status_code=409, detail="Idempotency key conflict: different request body")

    succeeded = 0
    errors: List[BatchError] = []

    # Поштучная валидация и upsert
    for idx, raw in enumerate(items):
        try:
            product = ProductModel.model_validate(raw)
        except ValidationError as ve:
            errors.append(
                BatchError(
                    index=idx,
                    code="validation_error",
                    message="Invalid product",
                    details={"errors": ve.errors()},
                )
            )
            continue

        # upsert по external_id
        with _lock:
            bucket = _products_store.setdefault(tenant_id, {})
            bucket[product.external_id] = raw
        succeeded += 1

    result = BatchResult(succeeded=succeeded, failed=len(errors), errors=errors or None)
    response_dict = json.loads(result.model_dump_json())

    with _lock:
        if idempotency_key:
            tenant_map = _idempotency_store.setdefault(tenant_id, {})
            tenant_map[idempotency_key] = (body_hash, response_dict)

    return response_dict


app_router = router

# router only; auth endpoints are included in app factory


