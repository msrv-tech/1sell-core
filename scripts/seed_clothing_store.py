#!/usr/bin/env python3
"""
Сид для демо данных магазина одежды

Создает реалистичные товары для магазина одежды с ценами, изображениями и характеристиками.
"""

import json
import logging
import sys
import os
from datetime import datetime, timezone
from typing import Dict, List, Optional

# Добавляем путь к проекту
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from sqlalchemy import MetaData, Table, insert

from src.core.db import session_scope
from src.core.media_config import media_config

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class ClothingStoreSeeder:
    """Класс для создания демо данных магазина одежды"""
    
    def __init__(self):
        self.stats = {
            "products_created": 0,
            "offers_created": 0,
            "prices_created": 0,
            "stocks_created": 0,
            "errors": 0
        }
        
        # Демо данные для магазина одежды
        self.clothing_data = [
            # Мужская одежда
            {
                "id": "mens-jeans-classic",
                "external_id": "MJ001",
                "title": "Классические джинсы мужские",
                "category": "Мужская одежда",
                "brand": "DenimCo",
                "description": "Классические прямые джинсы из качественного денима. Удобная посадка и долговечность.",
                "images": ["https://images.unsplash.com/photo-1542272604-787c3835535d?w=500"],
                "offers": [
                    {"sku": "MJ001-32-BLUE", "size": "32", "color": "Синий", "price": 2999, "stock": 15, "images": ["https://images.unsplash.com/photo-1542272604-787c3835535d?w=500"]},
                    {"sku": "MJ001-32-BLACK", "size": "32", "color": "Черный", "price": 2999, "stock": 12, "images": ["https://images.unsplash.com/photo-1594633312681-425c7b97ccd1?w=500"]},
                    {"sku": "MJ001-34-BLUE", "size": "34", "color": "Синий", "price": 2999, "stock": 20, "images": ["https://images.unsplash.com/photo-1542272604-787c3835535d?w=500"]},
                    {"sku": "MJ001-34-BLACK", "size": "34", "color": "Черный", "price": 2999, "stock": 18, "images": ["https://images.unsplash.com/photo-1594633312681-425c7b97ccd1?w=500"]},
                    {"sku": "MJ001-36-BLUE", "size": "36", "color": "Синий", "price": 2999, "stock": 18, "images": ["https://images.unsplash.com/photo-1542272604-787c3835535d?w=500"]},
                    {"sku": "MJ001-36-BLACK", "size": "36", "color": "Черный", "price": 2999, "stock": 15, "images": ["https://images.unsplash.com/photo-1594633312681-425c7b97ccd1?w=500"]},
                    {"sku": "MJ001-38-BLUE", "size": "38", "color": "Синий", "price": 2999, "stock": 12, "images": ["https://images.unsplash.com/photo-1542272604-787c3835535d?w=500"]},
                    {"sku": "MJ001-38-BLACK", "size": "38", "color": "Черный", "price": 2999, "stock": 10, "images": ["https://images.unsplash.com/photo-1594633312681-425c7b97ccd1?w=500"]},
                ]
            },
            {
                "id": "mens-shirt-casual",
                "external_id": "MS002",
                "title": "Повседневная рубашка мужская",
                "category": "Мужская одежда",
                "brand": "ShirtMaster",
                "description": "Хлопковая рубашка для повседневной носки. Классический крой и комфорт.",
                "images": ["https://images.unsplash.com/photo-1596755094514-f87e34085b2c?w=500"],
                "offers": [
                    {"sku": "MS002-S", "size": "S", "price": 1899, "stock": 25},
                    {"sku": "MS002-M", "size": "M", "price": 1899, "stock": 30},
                    {"sku": "MS002-L", "size": "L", "price": 1899, "stock": 28},
                    {"sku": "MS002-XL", "size": "XL", "price": 1899, "stock": 20},
                ]
            },
            {
                "id": "mens-hoodie",
                "external_id": "MH003",
                "title": "Толстовка с капюшоном мужская",
                "category": "Мужская одежда",
                "brand": "ComfortWear",
                "description": "Уютная толстовка из мягкого хлопка. Идеальна для прохладной погоды.",
                "images": ["https://images.unsplash.com/photo-1556821840-3a63f95609a7?w=500"],
                "offers": [
                    {"sku": "MH003-M-GRAY", "size": "M", "color": "Серый", "price": 2499, "stock": 22, "images": ["https://images.unsplash.com/photo-1556821840-3a63f95609a7?w=500"]},
                    {"sku": "MH003-M-BLACK", "size": "M", "color": "Черный", "price": 2499, "stock": 20, "images": ["https://images.unsplash.com/photo-1596755094514-f87e34085b2c?w=500"]},
                    {"sku": "MH003-M-NAVY", "size": "M", "color": "Темно-синий", "price": 2499, "stock": 18, "images": ["https://images.unsplash.com/photo-1542272604-787c3835535d?w=500"]},
                    {"sku": "MH003-L-GRAY", "size": "L", "color": "Серый", "price": 2499, "stock": 25, "images": ["https://images.unsplash.com/photo-1556821840-3a63f95609a7?w=500"]},
                    {"sku": "MH003-L-BLACK", "size": "L", "color": "Черный", "price": 2499, "stock": 23, "images": ["https://images.unsplash.com/photo-1596755094514-f87e34085b2c?w=500"]},
                    {"sku": "MH003-L-NAVY", "size": "L", "color": "Темно-синий", "price": 2499, "stock": 21, "images": ["https://images.unsplash.com/photo-1542272604-787c3835535d?w=500"]},
                    {"sku": "MH003-XL-GRAY", "size": "XL", "color": "Серый", "price": 2499, "stock": 18, "images": ["https://images.unsplash.com/photo-1556821840-3a63f95609a7?w=500"]},
                    {"sku": "MH003-XL-BLACK", "size": "XL", "color": "Черный", "price": 2499, "stock": 16, "images": ["https://images.unsplash.com/photo-1596755094514-f87e34085b2c?w=500"]},
                    {"sku": "MH003-XL-NAVY", "size": "XL", "color": "Темно-синий", "price": 2499, "stock": 14, "images": ["https://images.unsplash.com/photo-1542272604-787c3835535d?w=500"]},
                ]
            },
            
            # Женская одежда
            {
                "id": "womens-dress-summer",
                "external_id": "WD001",
                "title": "Летнее платье женское",
                "category": "Женская одежда",
                "brand": "SummerStyle",
                "description": "Легкое летнее платье из натурального льна. Элегантный крой и комфорт.",
                "images": ["https://images.unsplash.com/photo-1595777457583-95e059d581b8?w=500"],
                "offers": [
                    {"sku": "WD001-XS", "size": "XS", "price": 3299, "stock": 15},
                    {"sku": "WD001-S", "size": "S", "price": 3299, "stock": 20},
                    {"sku": "WD001-M", "size": "M", "price": 3299, "stock": 25},
                    {"sku": "WD001-L", "size": "L", "price": 3299, "stock": 18},
                ]
            },
            {
                "id": "womens-jeans-slim",
                "external_id": "WJ002",
                "title": "Слим джинсы женские",
                "category": "Женская одежда",
                "brand": "FitDenim",
                "description": "Облегающие джинсы с завышенной талией. Подчеркивают фигуру и удобны в носке.",
                "images": ["https://images.unsplash.com/photo-1541099649105-f69ad21f3246?w=500"],
                "offers": [
                    {"sku": "WJ002-26", "size": "26", "price": 2799, "stock": 20},
                    {"sku": "WJ002-28", "size": "28", "price": 2799, "stock": 25},
                    {"sku": "WJ002-30", "size": "30", "price": 2799, "stock": 22},
                    {"sku": "WJ002-32", "size": "32", "price": 2799, "stock": 18},
                ]
            },
            {
                "id": "womens-blouse",
                "external_id": "WB003",
                "title": "Блузка женская",
                "category": "Женская одежда",
                "brand": "ElegantStyle",
                "description": "Элегантная блузка из качественного шелка. Подходит для офиса и особых случаев.",
                "images": ["https://images.unsplash.com/photo-1594633312681-425c7b97ccd1?w=500"],
                "offers": [
                    {"sku": "WB003-XS", "size": "XS", "price": 2199, "stock": 12},
                    {"sku": "WB003-S", "size": "S", "price": 2199, "stock": 18},
                    {"sku": "WB003-M", "size": "M", "price": 2199, "stock": 20},
                    {"sku": "WB003-L", "size": "L", "price": 2199, "stock": 15},
                ]
            },
            
            # Детская одежда
            {
                "id": "kids-t-shirt",
                "external_id": "KT001",
                "title": "Футболка детская",
                "category": "Детская одежда",
                "brand": "KidsComfort",
                "description": "Мягкая футболка из 100% хлопка для детей. Безопасные красители и удобная посадка.",
                "images": ["https://images.unsplash.com/photo-1521572163474-6864f9cf17ab?w=500"],
                "offers": [
                    {"sku": "KT001-104", "size": "104", "price": 899, "stock": 30},
                    {"sku": "KT001-110", "size": "110", "price": 899, "stock": 35},
                    {"sku": "KT001-116", "size": "116", "price": 899, "stock": 32},
                    {"sku": "KT001-122", "size": "122", "price": 899, "stock": 28},
                ]
            },
            {
                "id": "kids-jeans",
                "external_id": "KJ002",
                "title": "Джинсы детские",
                "category": "Детская одежда",
                "brand": "KidsDenim",
                "description": "Прочные джинсы для активных детей. Усиленные колени и удобная посадка.",
                "images": ["https://images.unsplash.com/photo-1506629905607-3a4b4b0b0b0b?w=500"],
                "offers": [
                    {"sku": "KJ002-104", "size": "104", "price": 1299, "stock": 25},
                    {"sku": "KJ002-110", "size": "110", "price": 1299, "stock": 30},
                    {"sku": "KJ002-116", "size": "116", "price": 1299, "stock": 28},
                    {"sku": "KJ002-122", "size": "122", "price": 1299, "stock": 22},
                ]
            },
            
            # Обувь
            {
                "id": "mens-sneakers",
                "external_id": "MSN001",
                "title": "Кроссовки мужские",
                "category": "Обувь",
                "brand": "SportMax",
                "description": "Удобные кроссовки для повседневной носки. Амортизация и поддержка стопы.",
                "images": ["https://images.unsplash.com/photo-1549298916-b41d501d3772?w=500"],
                "offers": [
                    {"sku": "MSN001-40", "size": "40", "price": 4599, "stock": 15},
                    {"sku": "MSN001-41", "size": "41", "price": 4599, "stock": 20},
                    {"sku": "MSN001-42", "size": "42", "price": 4599, "stock": 25},
                    {"sku": "MSN001-43", "size": "43", "price": 4599, "stock": 22},
                    {"sku": "MSN001-44", "size": "44", "price": 4599, "stock": 18},
                ]
            },
            {
                "id": "womens-heels",
                "external_id": "WH001",
                "title": "Туфли на каблуке женские",
                "category": "Обувь",
                "brand": "ElegantShoes",
                "description": "Элегантные туфли на среднем каблуке. Удобные для длительной носки.",
                "images": ["https://images.unsplash.com/photo-1543163521-1bf539c55dd2?w=500"],
                "offers": [
                    {"sku": "WH001-35", "size": "35", "price": 3899, "stock": 12},
                    {"sku": "WH001-36", "size": "36", "price": 3899, "stock": 18},
                    {"sku": "WH001-37", "size": "37", "price": 3899, "stock": 20},
                    {"sku": "WH001-38", "size": "38", "price": 3899, "stock": 15},
                    {"sku": "WH001-39", "size": "39", "price": 3899, "stock": 10},
                ]
            },
        ]
    
    def seed_clothing_store(self):
        """Создает демо данные для магазина одежды"""
        logger.info("Начинаем создание демо данных для магазина одежды...")
        
        with session_scope() as s:
            md = MetaData()
            t_products = Table("products", md, autoload_with=s.bind)
            t_offers = Table("offers", md, autoload_with=s.bind)
            t_prices = Table("prices", md, autoload_with=s.bind)
            t_stocks = Table("stocks", md, autoload_with=s.bind)
            
            for product_data in self.clothing_data:
                try:
                    # Создаем продукт
                    product_id = product_data["id"]
                    product_record = {
                        "id": product_id,
                        "external_id": product_data["external_id"],
                        "title": product_data["title"],
                        "category": product_data["category"],
                        "brand": product_data["brand"],
                        "images": json.dumps(product_data["images"]),
                        "updated_at": datetime.now(timezone.utc)
                    }
                    
                    s.execute(t_products.insert().values(**product_record))
                    self.stats["products_created"] += 1
                    logger.info(f"Создан продукт: {product_data['title']}")
                    
                    # Создаем оферы для продукта
                    for offer_data in product_data["offers"]:
                        offer_id = offer_data["sku"]
                        # Используем изображения из офера, если есть, иначе из продукта
                        offer_images = offer_data.get("images", product_data["images"])
                        offer_record = {
                            "id": offer_id,
                            "product_id": product_id,
                            "sku": offer_data["sku"],
                            "images": json.dumps(offer_images),
                            "videos": json.dumps([]),
                            "updated_at": datetime.now(timezone.utc)
                        }
                        
                        s.execute(t_offers.insert().values(**offer_record))
                        self.stats["offers_created"] += 1
                        
                        # Создаем цену
                        price_record = {
                            "offer_id": offer_id,
                            "price_type": "regular",
                            "amount": float(offer_data["price"]),
                            "currency": "RUB",
                            "updated_at": datetime.now(timezone.utc)
                        }
                        
                        s.execute(t_prices.insert().values(**price_record))
                        self.stats["prices_created"] += 1
                        
                        # Создаем остаток
                        stock_record = {
                            "warehouse_id": "main",
                            "offer_id": offer_id,
                            "qty": float(offer_data["stock"]),
                            "updated_at": datetime.now(timezone.utc)
                        }
                        
                        s.execute(t_stocks.insert().values(**stock_record))
                        self.stats["stocks_created"] += 1
                        
                        color_info = f" ({offer_data.get('color', 'Без цвета')})" if 'color' in offer_data else ""
                        logger.info(f"  Создан офер: {offer_data['sku']} ({offer_data['size']}{color_info}) - {offer_data['price']} руб.")
                    
                except Exception as e:
                    logger.error(f"Ошибка при создании продукта {product_data['title']}: {e}")
                    self.stats["errors"] += 1
                    continue
            
            # Коммитим все изменения
            s.commit()
            logger.info("Все демо данные успешно созданы!")
    
    def print_stats(self):
        """Выводит статистику создания"""
        logger.info("=== СТАТИСТИКА СОЗДАНИЯ ДЕМО ДАННЫХ ===")
        logger.info(f"Продуктов создано: {self.stats['products_created']}")
        logger.info(f"Оферов создано: {self.stats['offers_created']}")
        logger.info(f"Цен создано: {self.stats['prices_created']}")
        logger.info(f"Остатков создано: {self.stats['stocks_created']}")
        logger.info(f"Ошибок: {self.stats['errors']}")
        logger.info("=====================================")


def main():
    """Основная функция"""
    try:
        logger.info("👕 Создание демо данных для магазина одежды")
        
        seeder = ClothingStoreSeeder()
        seeder.seed_clothing_store()
        seeder.print_stats()
        
        logger.info("✅ Демо данные созданы успешно!")
        logger.info("Теперь в магазине есть разнообразная одежда для мужчин, женщин и детей.")
        return 0
        
    except Exception as e:
        logger.error(f"Критическая ошибка: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
