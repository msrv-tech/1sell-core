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

# Добавляем путь к проекту
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from sqlalchemy import MetaData, Table, insert, delete, text

from src.core.db import session_scope
from src.core.media_client import get_media_client
from src.core.utils.slug import create_canonical_attribute

# Настройка логирования
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


class ClothingStoreSeeder:
    """Класс для создания демо данных магазина одежды"""

    def __init__(self):
        self.stats = {
            "categories_created": 0,
            "product_types_created": 0,
            "attribute_definitions_created": 0,
            "variant_axes_created": 0,
            "products_created": 0,
            "offers_created": 0,
            "prices_created": 0,
            "stocks_created": 0,
            "errors": 0,
        }

        # Иерархическая структура категорий
        self.categories_data = [
            # Уровень 0 - Корневые категории
            {
                "id": "clothing",
                "parent_id": None,
                "code": "clothing",
                "title": "Одежда",
                "description": "Вся одежда для мужчин, женщин и детей",
                "sort_order": 1,
                "is_active": True,
                "level": 0,
                "path": "/clothing/",
            },
            {
                "id": "shoes",
                "parent_id": None,
                "code": "shoes",
                "title": "Обувь",
                "description": "Обувь для всех возрастов и сезонов",
                "sort_order": 2,
                "is_active": True,
                "level": 0,
                "path": "/shoes/",
            },
            {
                "id": "accessories",
                "parent_id": None,
                "code": "accessories",
                "title": "Аксессуары",
                "description": "Аксессуары и украшения",
                "sort_order": 3,
                "is_active": True,
                "level": 0,
                "path": "/accessories/",
            },
            # Уровень 1 - Подкатегории одежды
            {
                "id": "mens-clothing",
                "parent_id": "clothing",
                "code": "mens-clothing",
                "title": "Мужская одежда",
                "description": "Одежда для мужчин",
                "sort_order": 1,
                "is_active": True,
                "level": 1,
                "path": "/clothing/mens-clothing/",
            },
            {
                "id": "womens-clothing",
                "parent_id": "clothing",
                "code": "womens-clothing",
                "title": "Женская одежда",
                "description": "Одежда для женщин",
                "sort_order": 2,
                "is_active": True,
                "level": 1,
                "path": "/clothing/womens-clothing/",
            },
            {
                "id": "kids-clothing",
                "parent_id": "clothing",
                "code": "kids-clothing",
                "title": "Детская одежда",
                "description": "Одежда для детей",
                "sort_order": 3,
                "is_active": True,
                "level": 1,
                "path": "/clothing/kids-clothing/",
            },
            # Уровень 1 - Подкатегории обуви
            {
                "id": "mens-shoes",
                "parent_id": "shoes",
                "code": "mens-shoes",
                "title": "Мужская обувь",
                "description": "Обувь для мужчин",
                "sort_order": 1,
                "is_active": True,
                "level": 1,
                "path": "/shoes/mens-shoes/",
            },
            {
                "id": "womens-shoes",
                "parent_id": "shoes",
                "code": "womens-shoes",
                "title": "Женская обувь",
                "description": "Обувь для женщин",
                "sort_order": 2,
                "is_active": True,
                "level": 1,
                "path": "/shoes/womens-shoes/",
            },
            {
                "id": "kids-shoes",
                "parent_id": "shoes",
                "code": "kids-shoes",
                "title": "Детская обувь",
                "description": "Обувь для детей",
                "sort_order": 3,
                "is_active": True,
                "level": 1,
                "path": "/shoes/kids-shoes/",
            },
            # Уровень 2 - Детальные категории мужской одежды
            {
                "id": "mens-tops",
                "parent_id": "mens-clothing",
                "code": "mens-tops",
                "title": "Верхняя одежда",
                "description": "Футболки, рубашки, свитеры для мужчин",
                "sort_order": 1,
                "is_active": True,
                "level": 2,
                "path": "/clothing/mens-clothing/mens-tops/",
            },
            {
                "id": "mens-bottoms",
                "parent_id": "mens-clothing",
                "code": "mens-bottoms",
                "title": "Нижняя одежда",
                "description": "Брюки, джинсы, шорты для мужчин",
                "sort_order": 2,
                "is_active": True,
                "level": 2,
                "path": "/clothing/mens-clothing/mens-bottoms/",
            },
            {
                "id": "mens-outerwear",
                "parent_id": "mens-clothing",
                "code": "mens-outerwear",
                "title": "Верхняя одежда",
                "description": "Куртки, пальто, толстовки для мужчин",
                "sort_order": 3,
                "is_active": True,
                "level": 2,
                "path": "/clothing/mens-clothing/mens-outerwear/",
            },
            # Уровень 2 - Детальные категории женской одежды
            {
                "id": "womens-tops",
                "parent_id": "womens-clothing",
                "code": "womens-tops",
                "title": "Верхняя одежда",
                "description": "Блузы, футболки, свитеры для женщин",
                "sort_order": 1,
                "is_active": True,
                "level": 2,
                "path": "/clothing/womens-clothing/womens-tops/",
            },
            {
                "id": "womens-bottoms",
                "parent_id": "womens-clothing",
                "code": "womens-bottoms",
                "title": "Нижняя одежда",
                "description": "Брюки, джинсы, юбки для женщин",
                "sort_order": 2,
                "is_active": True,
                "level": 2,
                "path": "/clothing/womens-clothing/womens-bottoms/",
            },
            {
                "id": "womens-dresses",
                "parent_id": "womens-clothing",
                "code": "womens-dresses",
                "title": "Платья",
                "description": "Платья и сарафаны для женщин",
                "sort_order": 3,
                "is_active": True,
                "level": 2,
                "path": "/clothing/womens-clothing/womens-dresses/",
            },
            # Уровень 2 - Детальные категории детской одежды
            {
                "id": "kids-tops",
                "parent_id": "kids-clothing",
                "code": "kids-tops",
                "title": "Верхняя одежда",
                "description": "Футболки, рубашки, свитеры для детей",
                "sort_order": 1,
                "is_active": True,
                "level": 2,
                "path": "/clothing/kids-clothing/kids-tops/",
            },
            {
                "id": "kids-bottoms",
                "parent_id": "kids-clothing",
                "code": "kids-bottoms",
                "title": "Нижняя одежда",
                "description": "Брюки, джинсы, шорты для детей",
                "sort_order": 2,
                "is_active": True,
                "level": 2,
                "path": "/clothing/kids-clothing/kids-bottoms/",
            },
        ]

        # Демо данные для магазина одежды
        self.clothing_data = [
            # Мужская одежда
            {
                "id": "mens-jeans-classic",
                "external_id": "MJ001",
                "title": "Классические джинсы мужские",
                "category": "mens-clothing",
                "brand": "DenimCo",
                "description": "Классические прямые джинсы из качественного денима. Удобная посадка и долговечность.",
                "images": [],
                "offers": [
                    {
                        "sku": "MJ001-32-Синий",
                        "size": "32",
                        "color": "Синий",
                        "price": 2999,
                        "stock": 15,
                        "images": [],
                    },
                    {
                        "sku": "MJ001-32-Черный",
                        "size": "32",
                        "color": "Черный",
                        "price": 2999,
                        "stock": 12,
                        "images": [],
                    },
                    {
                        "sku": "MJ001-34-Синий",
                        "size": "34",
                        "color": "Синий",
                        "price": 2999,
                        "stock": 20,
                        "images": [],
                    },
                    {
                        "sku": "MJ001-34-Черный",
                        "size": "34",
                        "color": "Черный",
                        "price": 2999,
                        "stock": 18,
                        "images": [],
                    },
                    {
                        "sku": "MJ001-36-Синий",
                        "size": "36",
                        "color": "Синий",
                        "price": 2999,
                        "stock": 18,
                        "images": [],
                    },
                    {
                        "sku": "MJ001-36-Черный",
                        "size": "36",
                        "color": "Черный",
                        "price": 2999,
                        "stock": 15,
                        "images": [],
                    },
                    {
                        "sku": "MJ001-38-Синий",
                        "size": "38",
                        "color": "Синий",
                        "price": 2999,
                        "stock": 12,
                        "images": [],
                    },
                    {
                        "sku": "MJ001-38-Черный",
                        "size": "38",
                        "color": "Черный",
                        "price": 2999,
                        "stock": 10,
                        "images": [],
                    },
                ],
            },
            {
                "id": "mens-shirt-casual",
                "external_id": "MS002",
                "title": "Повседневная рубашка мужская",
                "category": "mens-clothing",
                "brand": "ShirtMaster",
                "description": "Хлопковая рубашка для повседневной носки. Классический крой и комфорт.",
                "images": [],
                "offers": [
                    {"sku": "MS002-S", "size": "S", "price": 1899, "stock": 25},
                    {"sku": "MS002-M", "size": "M", "price": 1899, "stock": 30},
                    {"sku": "MS002-L", "size": "L", "price": 1899, "stock": 28},
                    {"sku": "MS002-XL", "size": "XL", "price": 1899, "stock": 20},
                ],
            },
            {
                "id": "mens-hoodie",
                "external_id": "MH003",
                "title": "Толстовка с капюшоном мужская",
                "category": "mens-clothing",
                "brand": "ComfortWear",
                "description": "Уютная толстовка из мягкого хлопка. Идеальна для прохладной погоды.",
                "images": [
                    "https://s3.ru1.storage.beget.cloud/196549d0d634-msrv-public/media/2025/10/17/611b55cc2f424b548c882d1617b61fe1.png"
                ],
                "offers": [
                    {
                        "sku": "MH003-M-Серый",
                        "size": "M",
                        "color": "Серый",
                        "price": 2499,
                        "stock": 22,
                        "images": [
                            "https://s3.ru1.storage.beget.cloud/196549d0d634-msrv-public/media/2025/10/17/317de42305be49eebd4a958cf952961c.png"
                        ],
                    },
                    {
                        "sku": "MH003-M-Черный",
                        "size": "M",
                        "color": "Черный",
                        "price": 2499,
                        "stock": 20,
                        "images": [
                            "https://s3.ru1.storage.beget.cloud/196549d0d634-msrv-public/media/2025/10/17/611b55cc2f424b548c882d1617b61fe1.png",
                            "https://s3.ru1.storage.beget.cloud/196549d0d634-msrv-public/media/2025/10/17/6fc2ca12c9f947409c349d460d9d6866.png",
                        ],
                    },
                    {
                        "sku": "MH003-M-Темно-синий",
                        "size": "M",
                        "color": "Темно-синий",
                        "price": 2499,
                        "stock": 18,
                        "images": [
                            "https://s3.ru1.storage.beget.cloud/196549d0d634-msrv-public/media/2025/10/17/611b55cc2f424b548c882d1617b61fe1.png"
                        ],
                    },
                    {
                        "sku": "MH003-L-Серый",
                        "size": "L",
                        "color": "Серый",
                        "price": 2499,
                        "stock": 25,
                        "images": [
                            "https://s3.ru1.storage.beget.cloud/196549d0d634-msrv-public/media/2025/10/17/317de42305be49eebd4a958cf952961c.png"
                        ],
                    },
                    {
                        "sku": "MH003-L-Черный",
                        "size": "L",
                        "color": "Черный",
                        "price": 2499,
                        "stock": 23,
                        "images": [
                            "https://s3.ru1.storage.beget.cloud/196549d0d634-msrv-public/media/2025/10/17/611b55cc2f424b548c882d1617b61fe1.png",
                            "https://s3.ru1.storage.beget.cloud/196549d0d634-msrv-public/media/2025/10/17/6fc2ca12c9f947409c349d460d9d6866.png",
                        ],
                    },
                    {
                        "sku": "MH003-L-Темно-синий",
                        "size": "L",
                        "color": "Темно-синий",
                        "price": 2499,
                        "stock": 21,
                        "images": [
                            "https://s3.ru1.storage.beget.cloud/196549d0d634-msrv-public/media/2025/10/17/611b55cc2f424b548c882d1617b61fe1.png"
                        ],
                    },
                    {
                        "sku": "MH003-XL-Серый",
                        "size": "XL",
                        "color": "Серый",
                        "price": 2499,
                        "stock": 18,
                        "images": [
                            "https://s3.ru1.storage.beget.cloud/196549d0d634-msrv-public/media/2025/10/17/317de42305be49eebd4a958cf952961c.png"
                        ],
                    },
                    {
                        "sku": "MH003-XL-Черный",
                        "size": "XL",
                        "color": "Черный",
                        "price": 2499,
                        "stock": 16,
                        "images": [
                            "https://s3.ru1.storage.beget.cloud/196549d0d634-msrv-public/media/2025/10/17/611b55cc2f424b548c882d1617b61fe1.png",
                            "https://s3.ru1.storage.beget.cloud/196549d0d634-msrv-public/media/2025/10/17/6fc2ca12c9f947409c349d460d9d6866.png",
                        ],
                    },
                    {
                        "sku": "MH003-XL-Темно-синий",
                        "size": "XL",
                        "color": "Темно-синий",
                        "price": 2499,
                        "stock": 14,
                        "images": [
                            "https://s3.ru1.storage.beget.cloud/196549d0d634-msrv-public/media/2025/10/17/611b55cc2f424b548c882d1617b61fe1.png"
                        ],
                    },
                ],
            },
            # Женская одежда
            {
                "id": "womens-dress-summer",
                "external_id": "WD001",
                "title": "Летнее платье женское",
                "category": "womens-clothing",
                "brand": "SummerStyle",
                "description": "Легкое летнее платье из натурального льна. Элегантный крой и комфорт.",
                "images": [],
                "offers": [
                    {"sku": "WD001-XS", "size": "XS", "price": 3299, "stock": 15},
                    {"sku": "WD001-S", "size": "S", "price": 3299, "stock": 20},
                    {"sku": "WD001-M", "size": "M", "price": 3299, "stock": 25},
                    {"sku": "WD001-L", "size": "L", "price": 3299, "stock": 18},
                ],
            },
            {
                "id": "womens-jeans-slim",
                "external_id": "WJ002",
                "title": "Слим джинсы женские",
                "category": "womens-clothing",
                "brand": "FitDenim",
                "description": "Облегающие джинсы с завышенной талией. Подчеркивают фигуру и удобны в носке.",
                "images": [],
                "offers": [
                    {"sku": "WJ002-26", "size": "26", "price": 2799, "stock": 20},
                    {"sku": "WJ002-28", "size": "28", "price": 2799, "stock": 25},
                    {"sku": "WJ002-30", "size": "30", "price": 2799, "stock": 22},
                    {"sku": "WJ002-32", "size": "32", "price": 2799, "stock": 18},
                ],
            },
            {
                "id": "womens-blouse",
                "external_id": "WB003",
                "title": "Блузка женская",
                "category": "womens-clothing",
                "brand": "ElegantStyle",
                "description": "Элегантная блузка из качественного шелка. Подходит для офиса и особых случаев.",
                "images": [],
                "offers": [
                    {"sku": "WB003-XS", "size": "XS", "price": 2199, "stock": 12},
                    {"sku": "WB003-S", "size": "S", "price": 2199, "stock": 18},
                    {"sku": "WB003-M", "size": "M", "price": 2199, "stock": 20},
                    {"sku": "WB003-L", "size": "L", "price": 2199, "stock": 15},
                ],
            },
            # Детская одежда
            {
                "id": "kids-t-shirt",
                "external_id": "KT001",
                "title": "Футболка детская",
                "category": "kids-clothing",
                "brand": "KidsComfort",
                "description": "Мягкая футболка из 100% хлопка для детей. Безопасные красители и удобная посадка.",
                "images": [],
                "offers": [
                    {"sku": "KT001-104", "size": "104", "price": 899, "stock": 30},
                    {"sku": "KT001-110", "size": "110", "price": 899, "stock": 35},
                    {"sku": "KT001-116", "size": "116", "price": 899, "stock": 32},
                    {"sku": "KT001-122", "size": "122", "price": 899, "stock": 28},
                ],
            },
            {
                "id": "kids-jeans",
                "external_id": "KJ002",
                "title": "Джинсы детские",
                "category": "kids-clothing",
                "brand": "KidsDenim",
                "description": "Прочные джинсы для активных детей. Усиленные колени и удобная посадка.",
                "images": [],
                "offers": [
                    {"sku": "KJ002-104", "size": "104", "price": 1299, "stock": 25},
                    {"sku": "KJ002-110", "size": "110", "price": 1299, "stock": 30},
                    {"sku": "KJ002-116", "size": "116", "price": 1299, "stock": 28},
                    {"sku": "KJ002-122", "size": "122", "price": 1299, "stock": 22},
                ],
            },
            # Обувь
            {
                "id": "mens-sneakers",
                "external_id": "MSN001",
                "title": "Кроссовки мужские",
                "category": "mens-shoes",
                "brand": "SportMax",
                "description": "Удобные кроссовки для повседневной носки. Амортизация и поддержка стопы.",
                "images": [],
                "offers": [
                    {"sku": "MSN001-40", "shoe_size": "40", "price": 4599, "stock": 15},
                    {"sku": "MSN001-41", "shoe_size": "41", "price": 4599, "stock": 20},
                    {"sku": "MSN001-42", "shoe_size": "42", "price": 4599, "stock": 25},
                    {"sku": "MSN001-43", "shoe_size": "43", "price": 4599, "stock": 22},
                    {"sku": "MSN001-44", "shoe_size": "44", "price": 4599, "stock": 18},
                ],
            },
            {
                "id": "womens-heels",
                "external_id": "WH001",
                "title": "Туфли на каблуке женские",
                "category": "womens-shoes",
                "brand": "ElegantShoes",
                "description": "Элегантные туфли на среднем каблуке. Удобные для длительной носки.",
                "images": [],
                "offers": [
                    {"sku": "WH001-35", "shoe_size": "35", "price": 3899, "stock": 12},
                    {"sku": "WH001-36", "shoe_size": "36", "price": 3899, "stock": 18},
                    {"sku": "WH001-37", "shoe_size": "37", "price": 3899, "stock": 20},
                    {"sku": "WH001-38", "shoe_size": "38", "price": 3899, "stock": 15},
                    {"sku": "WH001-39", "shoe_size": "39", "price": 3899, "stock": 10},
                ],
            },
        ]

        # Демо данные для типов продуктов
        self.product_types_data = [
            {
                "id": "clothing",
                "code": "clothing",
                "title": "Одежда",
                "attribute_definitions": [
                    {
                        "code": "brand",
                        "scope": "product",
                        "type": "string",
                        "title": "Бренд",
                        "required": False,
                        "facetable": True,
                    },
                    {
                        "code": "category",
                        "scope": "product",
                        "type": "enum",
                        "title": "Категория",
                        "required": True,
                        "facetable": True,
                        "enum_values": [
                            "Мужская одежда",
                            "Женская одежда",
                            "Детская одежда",
                        ],
                    },
                    {
                        "code": "material",
                        "scope": "product",
                        "type": "enum",
                        "title": "Материал",
                        "required": False,
                        "facetable": True,
                        "enum_values": ["Хлопок", "Деним", "Шелк", "Лен", "Полиэстер"],
                    },
                    {
                        "code": "color",
                        "scope": "offer",
                        "type": "enum",
                        "title": "Цвет",
                        "required": True,
                        "facetable": True,
                        "enum_values": [
                            "Синий",
                            "Черный",
                            "Серый",
                            "Темно-синий",
                            "Белый",
                            "Красный",
                        ],
                    },
                    {
                        "code": "size",
                        "scope": "offer",
                        "type": "enum",
                        "title": "Размер",
                        "required": True,
                        "facetable": True,
                        "enum_values": [
                            "XS",
                            "S",
                            "M",
                            "L",
                            "XL",
                            "26",
                            "28",
                            "30",
                            "32",
                            "34",
                            "36",
                            "38",
                            "40",
                            "41",
                            "42",
                            "43",
                            "44",
                            "104",
                            "110",
                            "116",
                            "122",
                        ],
                    },
                ],
                "variant_axes": ["color", "size"],
            },
            {
                "id": "shoes",
                "code": "shoes",
                "title": "Обувь",
                "attribute_definitions": [
                    {
                        "code": "brand",
                        "scope": "product",
                        "type": "string",
                        "title": "Бренд",
                        "required": False,
                        "facetable": True,
                    },
                    {
                        "code": "category",
                        "scope": "product",
                        "type": "enum",
                        "title": "Категория",
                        "required": True,
                        "facetable": True,
                        "enum_values": ["Обувь"],
                    },
                    {
                        "code": "shoe_type",
                        "scope": "product",
                        "type": "enum",
                        "title": "Тип обуви",
                        "required": False,
                        "facetable": True,
                        "enum_values": [
                            "Кроссовки",
                            "Туфли",
                            "Сапоги",
                            "Ботинки",
                            "Сандалии",
                        ],
                    },
                    {
                        "code": "color",
                        "scope": "offer",
                        "type": "enum",
                        "title": "Цвет",
                        "required": True,
                        "facetable": True,
                        "enum_values": [
                            "Черный",
                            "Белый",
                            "Коричневый",
                            "Серый",
                            "Синий",
                        ],
                    },
                    {
                        "code": "shoe_size",
                        "scope": "offer",
                        "type": "enum",
                        "title": "Размер обуви",
                        "required": True,
                        "facetable": True,
                        "enum_values": [
                            "35",
                            "36",
                            "37",
                            "38",
                            "39",
                            "40",
                            "41",
                            "42",
                            "43",
                            "44",
                        ],
                    },
                ],
                "variant_axes": ["color", "shoe_size"],
            },
        ]

        # Инициализируем media client
        self.media_client = get_media_client()

    def clean_demo_data(self):
        """Очищает только товары в базе данных перед наполнением"""
        logger.info("🧹 Очистка товаров в базе данных")

        with session_scope() as s:
            md = MetaData()
            md.reflect(bind=s.bind)

            # Определяем таблицы товаров в порядке зависимостей (от зависимых к основным)
            tables_to_delete = [
                "cart_items",
                "order_items",
                "prices",
                "stocks",
                "offers",
                "products",
                "categories",
                "product_type_variant_axes",
                "attribute_definitions",
                "product_types",
            ]

            for table_name in tables_to_delete:
                if table_name in md.tables:
                    table = md.tables[table_name]
                    logger.info(f"Удаляем {table_name}...")
                    try:
                        result = s.execute(delete(table))
                        deleted_count = result.rowcount
                        logger.info(f"Удалено {table_name}: {deleted_count}")
                    except Exception as e:
                        logger.error(
                            f"Ошибка при удалении из таблицы {table_name}: {e}"
                        )
                        self.stats["errors"] += 1
                else:
                    logger.warning(
                        f"Таблица {table_name} не найдена в базе данных. Пропускаем."
                    )

            s.commit()
            logger.info("Товары в базе данных успешно очищены!")

    def seed_product_types(self):
        """Создает демо данные типов продуктов"""
        logger.info("Начинаем создание типов продуктов...")

        with session_scope() as s:
            md = MetaData()
            t_product_types = Table("product_types", md, autoload_with=s.bind)
            t_attribute_definitions = Table(
                "attribute_definitions", md, autoload_with=s.bind
            )
            t_variant_axes = Table(
                "product_type_variant_axes", md, autoload_with=s.bind
            )

            for product_type_data in self.product_types_data:
                try:
                    product_type_id = product_type_data["id"]

                    # Создаем тип продукта
                    product_type_record = {
                        "id": product_type_id,
                        "code": product_type_data["code"],
                        "title": product_type_data["title"],
                        "created_at": datetime.now(timezone.utc),
                        "updated_at": datetime.now(timezone.utc),
                    }

                    s.execute(t_product_types.insert().values(**product_type_record))
                    self.stats["product_types_created"] += 1
                    logger.info(f"Создан тип продукта: {product_type_data['title']}")

                    # Создаем определения атрибутов
                    for attr_data in product_type_data["attribute_definitions"]:
                        attr_id = f"{product_type_id}_{attr_data['code']}"
                        attr_record = {
                            "id": attr_id,
                            "product_type_id": product_type_id,
                            "code": attr_data["code"],
                            "scope": attr_data["scope"],
                            "type": attr_data["type"],
                            "title": attr_data.get("title"),
                            "required": attr_data.get("required", False),
                            "facetable": attr_data.get("facetable", False),
                            "unit": attr_data.get("unit"),
                            "enum_values": json.dumps(attr_data.get("enum_values"))
                            if attr_data.get("enum_values")
                            else None,
                            "created_at": datetime.now(timezone.utc),
                            "updated_at": datetime.now(timezone.utc),
                        }

                        s.execute(
                            t_attribute_definitions.insert().values(**attr_record)
                        )
                        self.stats["attribute_definitions_created"] += 1
                        logger.info(
                            f"  Создан атрибут: {attr_data['code']} ({attr_data['scope']})"
                        )

                    # Создаем оси вариантов
                    for variant_axis in product_type_data["variant_axes"]:
                        axis_id = f"{product_type_id}_{variant_axis}"
                        axis_record = {
                            "id": axis_id,
                            "product_type_id": product_type_id,
                            "attribute_code": variant_axis,
                            "created_at": datetime.now(timezone.utc),
                        }

                        s.execute(t_variant_axes.insert().values(**axis_record))
                        self.stats["variant_axes_created"] += 1
                        logger.info(f"  Создана ось вариантов: {variant_axis}")

                except Exception as e:
                    logger.error(
                        f"Ошибка при создании типа продукта {product_type_data['title']}: {e}"
                    )
                    self.stats["errors"] += 1
                    continue

            # Коммитим все изменения
            s.commit()
            logger.info("Все типы продуктов успешно созданы!")

    def seed_categories(self):
        """Создает иерархические категории"""
        logger.info("🌳 Создание иерархических категорий...")

        with session_scope() as s:
            md = MetaData()
            md.reflect(bind=s.bind)

            t_categories = Table("categories", md, autoload_with=s.bind)

            now = datetime.now(timezone.utc)

            for category_data in self.categories_data:
                category_data["created_at"] = now
                category_data["updated_at"] = now

                s.execute(insert(t_categories).values(category_data))
                logger.info(
                    f"  📁 {category_data['title']} (уровень {category_data['level']})"
                )
                self.stats["categories_created"] += 1

            s.commit()
            logger.info(f"✅ Создано {len(self.categories_data)} категорий")

    def link_products_to_types(self):
        """Привязывает продукты к типам на основе категорий"""
        logger.info("Начинаем привязку продуктов к типам...")

        with session_scope() as s:
            md = MetaData()
            t_products = Table("products", md, autoload_with=s.bind)

            # Маппинг категорий на типы продуктов
            category_to_type_mapping = {
                "mens-clothing": "clothing",
                "womens-clothing": "clothing",
                "kids-clothing": "clothing",
                "mens-shoes": "shoes",
                "womens-shoes": "shoes",
            }

            for category, product_type_id in category_to_type_mapping.items():
                try:
                    # Обновляем продукты с данной категорией
                    from sqlalchemy import update

                    update_stmt = (
                        update(t_products)
                        .where(t_products.c.category_id == category)
                        .values(
                            product_type_id=product_type_id,
                            updated_at=datetime.now(timezone.utc),
                        )
                    )

                    result = s.execute(update_stmt)
                    updated_count = result.rowcount

                    logger.info(
                        f"Привязано {updated_count} продуктов категории '{category}' к типу '{product_type_id}'"
                    )

                except Exception as e:
                    logger.error(f"Ошибка при привязке категории {category}: {e}")
                    self.stats["errors"] += 1
                    continue

            # Коммитим все изменения
            s.commit()
            logger.info("Привязка продуктов к типам завершена!")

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
                    # Обрабатываем изображения для текущего товара
                    product_id = product_data["id"]
                    product_images = product_data.get("images", [])

                    # Логируем для худи
                    if product_id == "mens-hoodie":
                        logger.info(
                            f"Привязано {len(product_images)} изображений к продукту {product_id}"
                        )

                    # Используем category_id напрямую из данных
                    category_id = product_data["category"]

                    # Создаем описание в Markdown
                    description_md = f"""# {product_data['title']}

## Описание
{product_data.get('description', 'Качественный товар от бренда ' + product_data['brand'])}

## Особенности
- Высокое качество материалов
- Современный дизайн
- Удобство в использовании

## Уход
Следуйте инструкциям по уходу на этикетке изделия.
"""

                    # Создаем продукт
                    product_record = {
                        "id": product_id,
                        "external_id": product_data["external_id"],
                        "title": product_data["title"],
                        "category_id": category_id,
                        "attributes": {
                            "brand": create_canonical_attribute(product_data["brand"]),
                        },
                        "images": json.dumps(product_images),
                        "description_md": description_md,
                        "updated_at": datetime.now(timezone.utc),
                    }

                    s.execute(t_products.insert().values(**product_record))
                    self.stats["products_created"] += 1
                    logger.info(f"Создан продукт: {product_data['title']}")

                    # Создаем оферы для продукта
                    for offer_data in product_data["offers"]:
                        offer_id = offer_data["sku"]

                        # Обрабатываем изображения для офера
                        offer_images = offer_data.get("images", [])

                        # Логируем количество изображений для худи
                        if product_id == "mens-hoodie":
                            logger.info(
                                f"  📦 {offer_id}: {len(offer_images)} изображений"
                            )

                        # Создаем канонические атрибуты для оффера
                        offer_attributes = {}

                        # Размер
                        if offer_data.get("size"):
                            offer_attributes["size"] = create_canonical_attribute(
                                offer_data["size"]
                            )

                        # Размер обуви
                        if offer_data.get("shoe_size"):
                            offer_attributes["shoe_size"] = create_canonical_attribute(
                                offer_data["shoe_size"]
                            )

                        # Цвет
                        if offer_data.get("color"):
                            offer_attributes["color"] = create_canonical_attribute(
                                offer_data["color"]
                            )

                        # Материал
                        if offer_data.get("material"):
                            offer_attributes["material"] = create_canonical_attribute(
                                offer_data["material"]
                            )

                        # Создаем описание оффера в Markdown
                        offer_description_md = f"""## Вариант {offer_data['sku']}

**Размер:** {offer_data.get('size', offer_data.get('shoe_size', 'Не указан'))}
**Цвет:** {offer_data.get('color', 'Не указан')}
{f"**Материал:** {offer_data.get('material', 'Не указан')}" if offer_data.get('material') else ''}

### Характеристики
- Точные размеры соответствуют таблице размеров
- Качественные материалы
- Проверено на соответствие стандартам
"""

                        offer_record = {
                            "id": offer_id,
                            "product_id": product_id,
                            "sku": offer_data["sku"],
                            "images": json.dumps(offer_images),
                            "videos": json.dumps([]),
                            "attributes": offer_attributes,
                            "description_md": offer_description_md,
                            "updated_at": datetime.now(timezone.utc),
                        }

                        s.execute(t_offers.insert().values(**offer_record))
                        self.stats["offers_created"] += 1

                        # Создаем цену
                        price_record = {
                            "offer_id": offer_id,
                            "price_type": "regular",
                            "amount": float(offer_data["price"]),
                            "currency": "RUB",
                            "updated_at": datetime.now(timezone.utc),
                        }

                        s.execute(t_prices.insert().values(**price_record))
                        self.stats["prices_created"] += 1

                        # Создаем остаток
                        stock_record = {
                            "warehouse_id": "main",
                            "offer_id": offer_id,
                            "qty": float(offer_data["stock"]),
                            "updated_at": datetime.now(timezone.utc),
                        }

                        s.execute(t_stocks.insert().values(**stock_record))
                        self.stats["stocks_created"] += 1

                        color_info = (
                            f" ({offer_data.get('color', 'Без цвета')})"
                            if "color" in offer_data
                            else ""
                        )
                        size_info = offer_data.get("size") or offer_data.get(
                            "shoe_size", "Без размера"
                        )
                        logger.info(
                            f"  Создан офер: {offer_data['sku']} ({size_info}{color_info}) - {offer_data['price']} руб."
                        )

                except Exception as e:
                    logger.error(
                        f"Ошибка при создании продукта {product_data['title']}: {e}"
                    )
                    self.stats["errors"] += 1
                    continue

            # Коммитим все изменения
            s.commit()
            logger.info("Все демо данные успешно созданы!")

    def print_stats(self):
        """Выводит статистику создания"""
        logger.info("=== СТАТИСТИКА СОЗДАНИЯ ДЕМО ДАННЫХ ===")
        logger.info(f"Категорий создано: {self.stats['categories_created']}")
        logger.info(f"Типов продуктов создано: {self.stats['product_types_created']}")
        logger.info(
            f"Определений атрибутов создано: {self.stats['attribute_definitions_created']}"
        )
        logger.info(f"Осей вариантов создано: {self.stats['variant_axes_created']}")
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

        # Отладочная информация для CI
        logger.info(f"DB_HOST: {os.getenv('DB_HOST', 'pg')}")
        logger.info(f"DB_USER: {os.getenv('DB_USER', 'appuser')}")
        logger.info(f"DB_NAME: {os.getenv('DB_NAME', 'appdb')}")
        logger.info(f"DB_PORT: {os.getenv('DB_PORT', '5432')}")

        seeder = ClothingStoreSeeder()

        # Проверяем подключение к базе данных
        try:
            with session_scope() as s:
                result = s.execute(text("SELECT 1")).fetchone()
                logger.info(f"✅ Подключение к базе данных успешно: {result}")
        except Exception as e:
            logger.error(f"❌ Ошибка подключения к базе данных: {e}")
            raise

        # Очищаем товары в базе данных
        seeder.clean_demo_data()

        # Создаем иерархические категории
        seeder.seed_categories()

        # Создаем типы продуктов и атрибуты
        seeder.seed_product_types()

        # Создаем товары и оферы
        seeder.seed_clothing_store()

        # Привязываем продукты к типам
        seeder.link_products_to_types()

        seeder.print_stats()

        logger.info("✅ Демо данные созданы успешно!")
        logger.info(
            "Теперь в магазине есть разнообразная одежда для мужчин, женщин и детей."
        )
        logger.info(
            "Доступны иерархические категории, типы продуктов с атрибутами и фасеты для фильтрации."
        )
        logger.info("Изображения худи загружены на S3, Unsplash ссылки удалены.")
        return 0

    except Exception as e:
        logger.error(f"Критическая ошибка: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
