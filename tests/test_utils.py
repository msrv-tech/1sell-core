"""
Утилиты для тестов
"""
from __future__ import annotations

import json
from typing import Dict, Any, List
from fastapi.testclient import TestClient
from sqlalchemy import MetaData, Table, update
from src.core.db import session_scope


def get_test_products() -> Dict[str, Dict[str, Any]]:
    """Возвращает словарь тестовых продуктов с их характеристиками"""
    return {
        "mens-hoodie": {
            "id": "mens-hoodie",
            "title": "Толстовка с капюшоном мужская",
            "brand": "ComfortWear",
            "category": "Мужская одежда",
            "offers": ["MH003-M-Серый", "MH003-M-Черный", "MH003-M-Темно-синий"]
        },
        "mens-jeans-classic": {
            "id": "mens-jeans-classic", 
            "title": "Классические джинсы мужские",
            "brand": "DenimCo",
            "category": "Мужская одежда",
            "offers": ["MJ001-32-Синий", "MJ001-32-Черный"]
        },
        "womens-dress-summer": {
            "id": "womens-dress-summer",
            "title": "Летнее платье женское", 
            "brand": "SummerStyle",
            "category": "Женская одежда",
            "offers": ["WD001-XS", "WD001-S", "WD001-M"]
        }
    }


def get_test_offers() -> Dict[str, Dict[str, Any]]:
    """Возвращает словарь тестовых оферов"""
    return {
        "MH003-M-Черный": {
            "id": "MH003-M-Черный",
            "product_id": "mens-hoodie",
            "sku": "MH003-M-Черный",
            "price": 2499.0,
            "currency": "RUB"
        },
        "MJ001-32-Синий": {
            "id": "MJ001-32-Синий", 
            "product_id": "mens-jeans-classic",
            "sku": "MJ001-32-Синий",
            "price": 2999.0,
            "currency": "RUB"
        },
        "WD001-M": {
            "id": "WD001-M",
            "product_id": "womens-dress-summer", 
            "sku": "WD001-M",
            "price": 3299.0,
            "currency": "RUB"
        }
    }


def setup_test_images(client: TestClient) -> None:
    """Настраивает изображения для тестовых продуктов"""
    with session_scope() as s:
        md = MetaData()
        t_products = Table("products", md, autoload_with=s.bind)
        
        # Добавляем изображения к тестовым продуктам
        test_images = {
            "mens-hoodie": [
                "http://localhost:8000/media/hoodie1.jpg",
                "http://localhost:8000/media/hoodie2.jpg", 
                "http://localhost:8000/media/hoodie3.jpg"
            ],
            "mens-jeans-classic": [
                "http://localhost:8000/media/jeans1.jpg",
                "http://localhost:8000/media/jeans2.jpg"
            ],
            "womens-dress-summer": [
                "http://localhost:8000/media/dress1.jpg"
            ]
        }
        
        for product_id, images in test_images.items():
            s.execute(
                update(t_products)
                .where(t_products.c.id == product_id)
                .values(images=json.dumps(images))
            )
        s.commit()


def clear_test_images(client: TestClient) -> None:
    """Очищает изображения у тестовых продуктов"""
    with session_scope() as s:
        md = MetaData()
        t_products = Table("products", md, autoload_with=s.bind)
        
        test_products = ["mens-hoodie", "mens-jeans-classic", "womens-dress-summer"]
        
        for product_id in test_products:
            s.execute(
                update(t_products)
                .where(t_products.c.id == product_id)
                .values(images=None)
            )
        s.commit()


def set_empty_test_images(client: TestClient) -> None:
    """Устанавливает пустой список изображений для тестовых продуктов"""
    with session_scope() as s:
        md = MetaData()
        t_products = Table("products", md, autoload_with=s.bind)
        
        test_products = ["mens-hoodie", "mens-jeans-classic", "womens-dress-summer"]
        
        for product_id in test_products:
            s.execute(
                update(t_products)
                .where(t_products.c.id == product_id)
                .values(images=json.dumps([]))
            )
        s.commit()
