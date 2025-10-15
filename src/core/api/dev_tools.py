from __future__ import annotations

import os
from datetime import datetime, timedelta
from fastapi import APIRouter, HTTPException
from sqlalchemy import MetaData, Table, insert, delete

from ..db import session_scope


router = APIRouter(tags=["dev"])  # dev-only endpoints


def _ensure_dev() -> None:
    if os.getenv("ENV", "dev") != "dev":
        raise HTTPException(status_code=403, detail="forbidden_in_non_dev")


@router.post("/dev/seed", status_code=204, summary="Seed demo data / Наполнить демо-данные")
def dev_seed() -> None:
    _ensure_dev()
    with session_scope() as s:
        md = MetaData()
        t_products = Table("products", md, autoload_with=s.bind)
        t_offers = Table("offers", md, autoload_with=s.bind)
        t_prices = Table("prices", md, autoload_with=s.bind)
        t_stocks = Table("stocks", md, autoload_with=s.bind)
        t_orders = Table("orders", md, autoload_with=s.bind)
        t_items = Table("order_items", md, autoload_with=s.bind)
        t_cart_items = Table("cart_items", md, autoload_with=s.bind)
        t_coupons = Table("coupons", md, autoload_with=s.bind)

        # очистим записи, чтобы сид был идемпотентен (зависимые сначала)
        s.execute(t_items.delete().where(t_items.c.order_id == "ord-demo-1"))
        s.execute(t_orders.delete().where(t_orders.c.id == "ord-demo-1"))
        s.execute(t_stocks.delete().where(t_stocks.c.offer_id.in_(["p-100-s", "p-100-m", "p-200-42"])))
        s.execute(t_prices.delete().where(t_prices.c.offer_id.in_(["p-100-s", "p-100-m", "p-200-42"])))
        s.execute(t_cart_items.delete().where(t_cart_items.c.offer_id.in_(["p-100-s", "p-100-m", "p-200-42"])))
        s.execute(t_offers.delete().where(t_offers.c.id.in_(["p-100-s", "p-100-m", "p-200-42"])))
        s.execute(t_products.delete().where(t_products.c.id.in_(["p-100", "p-200"])))
        
        # очистим тестовые купоны
        s.execute(t_coupons.delete().where(t_coupons.c.code.in_(["SAVE10", "FIX50", "EXPIRED", "NOTFOUND"])))
        
        s.commit()  # коммитим очистку

        # insert demo products/offers
        s.execute(insert(t_products).values(id="p-100", external_id="p-100", title="T-Shirt", updated_at=None))
        s.execute(insert(t_products).values(id="p-200", external_id="p-200", title="Sneakers", updated_at=None))

        s.execute(insert(t_offers).values(id="p-100-s", product_id="p-100", sku="p-100-s"))
        s.execute(insert(t_offers).values(id="p-100-m", product_id="p-100", sku="p-100-m"))
        s.execute(insert(t_offers).values(id="p-200-42", product_id="p-200", sku="p-200-42"))

        # prices/stocks
        s.execute(insert(t_prices).values(offer_id="p-100-s", price_type="regular", amount=100, currency="RUB"))
        s.execute(insert(t_prices).values(offer_id="p-100-m", price_type="regular", amount=110, currency="RUB"))
        s.execute(insert(t_prices).values(offer_id="p-200-42", price_type="regular", amount=3500, currency="RUB"))

        s.execute(insert(t_stocks).values(warehouse_id="wh-1", offer_id="p-100-s", qty=50))
        s.execute(insert(t_stocks).values(warehouse_id="wh-1", offer_id="p-100-m", qty=30))
        s.execute(insert(t_stocks).values(warehouse_id="wh-1", offer_id="p-200-42", qty=15))

        # sample order
        s.execute(insert(t_orders).values(id="ord-demo-1", status="new", channel="web"))
        s.execute(insert(t_items).values(order_id="ord-demo-1", offer_id="p-100-s", qty=1, price=100))
        
        # demo coupons для тестов
        now = datetime.utcnow()
        s.execute(insert(t_coupons).values(
            id="coupon-save10",
            code="SAVE10",
            discount_type="percent",
            discount_value=10.0,
            active=True,
        ))
        s.execute(insert(t_coupons).values(
            id="coupon-fix50",
            code="FIX50",
            discount_type="fixed",
            discount_value=50.0,
            active=True,
        ))
        s.execute(insert(t_coupons).values(
            id="coupon-expired",
            code="EXPIRED",
            discount_type="percent",
            discount_value=20.0,
            valid_until=now - timedelta(days=1),  # истёк вчера
            active=True,
        ))
        
        s.commit()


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
