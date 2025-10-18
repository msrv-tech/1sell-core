"""
Утилиты для тестов корзины
"""
from __future__ import annotations

from typing import Dict, Any
from fastapi.testclient import TestClient
from sqlalchemy import MetaData, Table
from src.core.db import session_scope


def get_test_offers_for_cart() -> Dict[str, Dict[str, Any]]:
    """Возвращает словарь тестовых оферов для тестов корзины"""
    return {
        "MH003-M-Черный": {
            "id": "MH003-M-Черный",
            "product_id": "mens-hoodie",
            "sku": "MH003-M-Черный",
            "price": 2499.0,
            "currency": "RUB",
            "description": "Толстовка M черная"
        },
        "MH003-L-Черный": {
            "id": "MH003-L-Черный", 
            "product_id": "mens-hoodie",
            "sku": "MH003-L-Черный",
            "price": 2499.0,
            "currency": "RUB",
            "description": "Толстовка L черная"
        },
        "MSN001-40": {
            "id": "MSN001-40",
            "product_id": "mens-sneakers",
            "sku": "MSN001-40", 
            "price": 4599.0,
            "currency": "RUB",
            "description": "Кроссовки 40 размер"
        }
    }


def ensure_clean_cart(guest_token: str) -> None:
    """Очищает корзину для указанного гостевого токена"""
    md = MetaData()
    with session_scope() as s:
        t_carts = Table("carts", md, autoload_with=s.bind)
        t_items = Table("cart_items", md, autoload_with=s.bind)
        rows = s.execute(
            t_carts.select().where(t_carts.c.guest_token == guest_token)
        ).mappings().all()
        for r in rows:
            s.execute(t_items.delete().where(t_items.c.cart_id == r["id"]))
            s.execute(t_carts.delete().where(t_carts.c.id == r["id"]))
        s.commit()


def setup_test_coupons() -> None:
    """Создает тестовые купоны для тестов корзины"""
    from datetime import datetime, timedelta
    
    md = MetaData()
    with session_scope() as s:
        t_coupons = Table("coupons", md, autoload_with=s.bind)
        
        # Очищаем существующие тестовые купоны
        s.execute(t_coupons.delete().where(t_coupons.c.code.in_(["SAVE10", "FIX50", "EXPIRED", "NOTFOUND"])))
        
        # Создаем тестовые купоны
        now = datetime.utcnow()
        
        # Купон на 10% скидку
        s.execute(t_coupons.insert().values(
            id="coupon-save10",
            code="SAVE10",
            discount_type="percent",
            discount_value=10.0,
            active=True,
            created_at=now,
            updated_at=now
        ))
        
        # Купон на фиксированную скидку 50 руб
        s.execute(t_coupons.insert().values(
            id="coupon-fix50",
            code="FIX50", 
            discount_type="fixed",
            discount_value=50.0,
            active=True,
            created_at=now,
            updated_at=now
        ))
        
        # Истекший купон
        s.execute(t_coupons.insert().values(
            id="coupon-expired",
            code="EXPIRED",
            discount_type="percent", 
            discount_value=20.0,
            valid_until=now - timedelta(days=1),  # истёк вчера
            active=True,
            created_at=now,
            updated_at=now
        ))
        
        s.commit()
