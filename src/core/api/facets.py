from __future__ import annotations

from typing import Optional
from fastapi import APIRouter, Query
from sqlalchemy import MetaData, Table, select, func, or_, text
import json

from ..db import session_scope
from ..models.product_types import FacetsResponse, FacetBucket


router = APIRouter(tags=["catalog"])


@router.get(
    "/catalog/facets",
    summary="Фасеты (бакеты значений) для текущей выборки каталога",
    description=(
        "Возвращает агрегаты для построения фильтров на витрине. "
        "Не содержит самих сущностей, только значения и счётчики. "
        "Поддерживает фильтрацию по категории, поиску, бренду и цене."
    ),
    response_model=FacetsResponse,
)
def list_facets(
    category: Optional[str] = Query(default=None, description="Фильтр по категории"),
    q: Optional[str] = Query(default=None, description="Поисковый запрос"),
    brand: Optional[str] = Query(default=None, description="Фильтр по бренду"),
    price_min: Optional[float] = Query(default=None, description="Минимальная цена"),
    price_max: Optional[float] = Query(default=None, description="Максимальная цена")
) -> FacetsResponse:
    """Возвращает фасеты для фильтрации каталога"""
    md = MetaData()
    
    with session_scope() as s:
        t_products = Table("products", md, autoload_with=s.bind)
        t_offers = Table("offers", md, autoload_with=s.bind)
        t_prices = Table("prices", md, autoload_with=s.bind)
        t_categories = Table("categories", md, autoload_with=s.bind)
        t_attribute_definitions = Table("attribute_definitions", md, autoload_with=s.bind)
        
        # Базовый запрос для получения оферов с фильтрацией
        base_query = (
            select(t_offers.c.id, t_offers.c.product_id, t_offers.c.sku, t_offers.c.attributes)
            .select_from(t_offers)
            .join(t_products, t_offers.c.product_id == t_products.c.id)
            .outerjoin(t_categories, t_products.c.category_id == t_categories.c.id)
        )
        
        # Добавляем join с ценами если нужна фильтрация по цене
        if price_min is not None or price_max is not None:
            base_query = base_query.join(t_prices, t_offers.c.id == t_prices.c.offer_id)
        
        # Применяем фильтры
        if category:
            # Поддержка иерархических категорий
            if category.startswith('/') and category.endswith('/'):
                # Фильтр по пути категории (например: /clothing/mens-clothing/)
                # Пути в базе хранятся с ведущим /
                base_query = base_query.where(t_categories.c.path == category)
            else:
                # Фильтр по ID категории или code с поддержкой иерархии
                # Если категория не найдена по точному совпадению, ищем по пути
                base_query = base_query.where(
                    or_(
                        t_categories.c.id == category,
                        t_categories.c.code == category,
                        t_categories.c.path.like(f"/{category}/%"),  # Подкатегории
                        t_categories.c.path == f"/{category}/"       # Точное совпадение пути
                    )
                )
        
        if q:
            base_query = base_query.where(t_products.c.title.ilike(f"%{q}%"))
        
        if brand:
            base_query = base_query.where(t_products.c.brand == brand)
        
        # Фильтрация по цене
        if price_min is not None or price_max is not None:
            if price_min is not None:
                base_query = base_query.where(t_prices.c.amount >= price_min)
            if price_max is not None:
                base_query = base_query.where(t_prices.c.amount <= price_max)
        
        # Получаем все оферы, соответствующие фильтрам
        offers_rows = s.execute(base_query).mappings().all()
        offer_ids = [row["id"] for row in offers_rows]
        
        if not offer_ids:
            return FacetsResponse(facets={}, total_offers=0)
        
        facets = {}
        
        # 1. Фасеты для атрибутов уровня offer (цвет, размер) из JSONB
        # Используем одну агрегацию через jsonb_each_text для устранения N+1 запросов
        # и containment операторы для использования GIN индексов
        facetable_attrs_stmt = (
            select(t_attribute_definitions)
            .where(t_attribute_definitions.c.scope == "offer")
            .where(t_attribute_definitions.c.facetable)
        )
        facetable_attrs_rows = s.execute(facetable_attrs_stmt).mappings().all()
        
        # Группируем атрибуты по коду для объединения значений
        attr_groups = {}
        for attr_row in facetable_attrs_rows:
            attr_code = attr_row["code"]
            if attr_code not in attr_groups:
                attr_groups[attr_code] = []
            attr_groups[attr_code].append(attr_row)
        
        for attr_code, attr_definitions in attr_groups.items():
            # Объединяем все enum_values из всех определений атрибута
            all_enum_values = set()
            for attr_def in attr_definitions:
                enum_values = attr_def.get("enum_values")
                if isinstance(enum_values, str):
                    try:
                        enum_values = json.loads(enum_values) if enum_values else []
                    except (json.JSONDecodeError, TypeError):
                        enum_values = []
                else:
                    enum_values = enum_values or []
                
                all_enum_values.update(enum_values)
            
            if not all_enum_values:
                continue
                
            # Используем одну агрегацию через извлечение значений из JSONB
            # Это устраняет N+1 запросы и использует GIN индексы
            # Теперь attributes содержит правильные JSONB объекты (после нормализации)
            # Используем jsonb_each_text для эффективного использования GIN индекса
            attr_facets_stmt = text("""
                SELECT 
                    jsonb_each_text.value as attr_value,
                    COUNT(*) as count
                FROM offers,
                     LATERAL jsonb_each_text(attributes) as jsonb_each_text
                WHERE offers.id = ANY(:offer_ids)
                  AND attributes IS NOT NULL
                  AND jsonb_each_text.key = :attr_code
                  AND jsonb_each_text.value = ANY(:enum_values)
                GROUP BY jsonb_each_text.value
                ORDER BY jsonb_each_text.value
            """)
            
            attr_facets_rows = s.execute(attr_facets_stmt, {
                "offer_ids": offer_ids,
                "attr_code": attr_code,
                "enum_values": list(all_enum_values)
            }).mappings().all()
            
            buckets = []
            for row in attr_facets_rows:
                buckets.append(FacetBucket(value=row["attr_value"], count=row["count"]))
            
            if buckets:
                facets[attr_code] = buckets
        
        # 2. Фасет для брендов
        brands_stmt = (
            select(t_products.c.brand, func.count(t_offers.c.id).label('count'))
            .select_from(t_offers)
            .join(t_products, t_offers.c.product_id == t_products.c.id)
            .where(t_offers.c.id == func.any_(offer_ids))
            .where(t_products.c.brand.isnot(None))
            .group_by(t_products.c.brand)
            .having(func.count(t_offers.c.id) > 0)
        )
        brands_rows = s.execute(brands_stmt).mappings().all()
        
        if brands_rows:
            brand_buckets = []
            for row in brands_rows:
                brand_buckets.append(FacetBucket(value=row["brand"], count=row["count"]))
            facets["brand"] = brand_buckets
        
        # 3. Фасет для категорий
        categories_stmt = (
            select(t_categories.c.title, func.count(t_offers.c.id).label('count'))
            .select_from(t_offers)
            .join(t_products, t_offers.c.product_id == t_products.c.id)
            .outerjoin(t_categories, t_products.c.category_id == t_categories.c.id)
            .where(t_offers.c.id == func.any_(offer_ids))
            .where(t_categories.c.title.isnot(None))
            .group_by(t_categories.c.title)
            .having(func.count(t_offers.c.id) > 0)
        )
        categories_rows = s.execute(categories_stmt).mappings().all()
        
        if categories_rows:
            category_buckets = []
            for row in categories_rows:
                category_buckets.append(FacetBucket(value=row["title"], count=row["count"]))
            facets["category"] = category_buckets
        
        # 4. Фасет для цен (диапазоны)
        price_ranges = [
            (0, 1000, "до 1000"),
            (1000, 3000, "1000-3000"),
            (3000, 5000, "3000-5000"),
            (5000, 10000, "5000-10000"),
            (10000, None, "от 10000")
        ]
        
        price_buckets = []
        for min_price, max_price, label in price_ranges:
            price_stmt = (
                select(func.count(t_offers.c.id))
                .select_from(t_offers)
                .join(t_prices, t_offers.c.id == t_prices.c.offer_id)
                .where(t_offers.c.id == func.any_(offer_ids))
                .where(t_prices.c.price_type == "retail")
            )
            
            if min_price is not None:
                price_stmt = price_stmt.where(t_prices.c.amount >= min_price)
            if max_price is not None:
                price_stmt = price_stmt.where(t_prices.c.amount < max_price)
            
            count = s.execute(price_stmt).scalar()
            
            if count > 0:
                price_buckets.append(FacetBucket(value=label, count=count))
        
        if price_buckets:
            facets["price"] = price_buckets
        
        return FacetsResponse(facets=facets, total_offers=len(offer_ids))