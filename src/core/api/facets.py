from __future__ import annotations

from typing import Optional, Dict, List
from fastapi import APIRouter, Query
from sqlalchemy import MetaData, Table, select, func, text
import json

from ..db import session_scope
from ..models.product_types import FacetsResponse, FacetBucket


router = APIRouter(tags=["catalog"])


@router.get(
    "/catalog/facets",
    summary="Фасеты (бакеты значений) для текущей выборки каталога",
    description=(
        "Возвращает агрегаты для построения фильтров на витрине. "
        "Не содержит самих сущностей, только значения и счётчики."
    ),
    response_model=FacetsResponse,
)
def list_facets(
    category: Optional[str] = Query(default=None, description="Фильтр по категории"),
    q: Optional[str] = Query(default=None, description="Поисковый запрос")
) -> FacetsResponse:
    """Возвращает фасеты для фильтрации каталога"""
    md = MetaData()
    
    with session_scope() as s:
        t_products = Table("products", md, autoload_with=s.bind)
        t_offers = Table("offers", md, autoload_with=s.bind)
        t_attribute_definitions = Table("attribute_definitions", md, autoload_with=s.bind)
        
        # Базовый запрос для получения оферов с фильтрацией
        base_query = (
            select(t_offers.c.id, t_offers.c.product_id, t_offers.c.sku)
            .select_from(t_offers)
            .join(t_products, t_offers.c.product_id == t_products.c.id)
        )
        
        # Применяем фильтры
        if category:
            base_query = base_query.where(t_products.c.category == category)
        
        if q:
            base_query = base_query.where(t_products.c.title.ilike(f"%{q}%"))
        
        # Получаем все оферы, соответствующие фильтрам
        offers_rows = s.execute(base_query).mappings().all()
        offer_ids = [row["id"] for row in offers_rows]
        
        if not offer_ids:
            return FacetsResponse(facets={})
        
        # Получаем все facetable атрибуты уровня offer
        facetable_attrs_stmt = (
            select(t_attribute_definitions)
            .where(t_attribute_definitions.c.scope == "offer")
            .where(t_attribute_definitions.c.facetable == True)
        )
        facetable_attrs_rows = s.execute(facetable_attrs_stmt).mappings().all()
        
        facets = {}
        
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
            
            # Для других типов атрибутов можно добавить логику позже
            # Пока что обрабатываем только enum
        
        return FacetsResponse(facets=facets)
