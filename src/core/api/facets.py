from __future__ import annotations

from typing import Optional, Dict, List
from fastapi import APIRouter, Query
from sqlalchemy import MetaData, Table, select, func, text, or_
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
            select(t_offers.c.id, t_offers.c.product_id, t_offers.c.sku)
            .select_from(t_offers)
            .join(t_products, t_offers.c.product_id == t_products.c.id)
        )
        
        # Добавляем join с ценами если нужна фильтрация по цене
        if price_min is not None or price_max is not None:
            base_query = base_query.join(t_prices, t_offers.c.id == t_prices.c.offer_id)
        
        # Применяем фильтры
        if category:
            # Поддержка иерархических категорий
            if category.startswith('/') and category.endswith('/'):
                # Фильтр по пути категории (например: /clothing/mens-clothing/)
                base_query = base_query.join(t_categories, t_products.c.category_id == t_categories.c.id)
                base_query = base_query.where(t_categories.c.path == category)
            else:
                # Фильтр по ID категории или коду
                base_query = base_query.join(t_categories, t_products.c.category_id == t_categories.c.id)
                base_query = base_query.where(
                    or_(
                        t_categories.c.id == category,
                        t_categories.c.code == category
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
            return FacetsResponse(facets={})
        
        facets = {}
        
        # 1. Фасеты для атрибутов уровня offer (цвет, размер)
        facetable_attrs_stmt = (
            select(t_attribute_definitions)
            .where(t_attribute_definitions.c.scope == "offer")
            .where(t_attribute_definitions.c.facetable == True)
        )
        facetable_attrs_rows = s.execute(facetable_attrs_stmt).mappings().all()
        
        for attr_row in facetable_attrs_rows:
            attr_code = attr_row["code"]
            attr_type = attr_row["type"]
            
            # Для enum атрибутов используем предопределенные значения
            if attr_type == "enum":
                enum_values = attr_row.get("enum_values")
                if isinstance(enum_values, str):
                    try:
                        enum_values = json.loads(enum_values) if enum_values else []
                    except (json.JSONDecodeError, TypeError):
                        enum_values = []
                else:
                    enum_values = enum_values or []
                
                # Считаем количество оферов для каждого значения enum
                buckets = []
                for enum_value in enum_values:
                    # Универсальная логика поиска значения в SKU
                    count_stmt = (
                        select(func.count(t_offers.c.id))
                        .where(t_offers.c.id.in_(offer_ids))
                        .where(t_offers.c.sku.ilike(f"%-{enum_value}"))
                    )
                    
                    count = s.execute(count_stmt).scalar()
                    
                    if count > 0:
                        buckets.append(FacetBucket(value=enum_value, count=count))
                
                if buckets:
                    facets[attr_code] = buckets
        
        # 2. Фасет для брендов
        brands_stmt = (
            select(t_products.c.brand, func.count(t_offers.c.id).label('count'))
            .select_from(t_offers)
            .join(t_products, t_offers.c.product_id == t_products.c.id)
            .where(t_offers.c.id.in_(offer_ids))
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
        
        # 3. Фасет для категорий (иерархических)
        categories_stmt = (
            select(t_categories.c.title, func.count(t_offers.c.id).label('count'))
            .select_from(t_offers)
            .join(t_products, t_offers.c.product_id == t_products.c.id)
            .join(t_categories, t_products.c.category_id == t_categories.c.id)
            .where(t_offers.c.id.in_(offer_ids))
            .where(t_products.c.category_id.isnot(None))
            .group_by(t_categories.c.title, t_categories.c.sort_order)
            .order_by(t_categories.c.sort_order)
            .having(func.count(t_offers.c.id) > 0)
        )
        categories_rows = s.execute(categories_stmt).mappings().all()
        
        if categories_rows:
            category_buckets = []
            for row in categories_rows:
                category_buckets.append(FacetBucket(value=row["title"], count=row["count"]))
            facets["category"] = category_buckets
        
        return FacetsResponse(facets=facets)
