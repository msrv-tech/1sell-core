from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Query


router = APIRouter()


_PRODUCTS = [
    {"external_id": "p-100", "title": "T-Shirt", "brand": "ACME", "category": "apparel"},
    {"external_id": "p-200", "title": "Sneakers", "brand": "ACME", "category": "shoes"},
]

_OFFERS = [
    {"product_id": "p-100", "sku": "p-100-s", "barcode": "111"},
    {"product_id": "p-100", "sku": "p-100-m", "barcode": "112"},
    {"product_id": "p-200", "sku": "p-200-42", "barcode": "221"},
]


@router.get("/catalog/products")
def list_catalog_products(category: Optional[str] = Query(default=None), q: Optional[str] = Query(default=None)):
    res = _PRODUCTS
    if category:
        res = [p for p in res if p.get("category") == category]
    if q:
        ql = q.lower()
        res = [p for p in res if ql in p.get("title", "").lower()]
    return res


@router.get("/catalog/offers")
def list_catalog_offers(product_id: Optional[str] = Query(default=None)):
    res = _OFFERS
    if product_id:
        res = [o for o in res if o.get("product_id") == product_id]
    return res


