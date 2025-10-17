from __future__ import annotations

from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import MetaData, Table, select

from ..db import session_scope
from ..models.product_types import ProductType, AttributeDefinition
from ..auth import get_current_user


router = APIRouter(tags=["admin", "catalog"])


@router.get(
    "/admin/catalog/product-types",
    summary="Список типов продуктов с определениями атрибутов",
    response_model=List[ProductType],
)
def list_product_types(current_user=Depends(get_current_user)) -> List[ProductType]:
    """Возвращает все типы продуктов с их определениями атрибутов"""
    md = MetaData()
    
    with session_scope() as s:
        t_product_types = Table("product_types", md, autoload_with=s.bind)
        t_attribute_definitions = Table("attribute_definitions", md, autoload_with=s.bind)
        t_variant_axes = Table("product_type_variant_axes", md, autoload_with=s.bind)
        
        # Получаем все типы продуктов
        product_types_stmt = select(t_product_types).order_by(t_product_types.c.title)
        product_types_rows = s.execute(product_types_stmt).mappings().all()
        
        result = []
        for product_type_row in product_types_rows:
            product_type_id = product_type_row["id"]
            
            # Получаем определения атрибутов для этого типа
            attributes_stmt = (
                select(t_attribute_definitions)
                .where(t_attribute_definitions.c.product_type_id == product_type_id)
                .order_by(t_attribute_definitions.c.code)
            )
            attributes_rows = s.execute(attributes_stmt).mappings().all()
            
            attribute_definitions = []
            for attr_row in attributes_rows:
                attr_data = dict(attr_row)
                # Обрабатываем enum_values если это JSONB
                enum_values = attr_data.get("enum_values")
                if isinstance(enum_values, str):
                    try:
                        import json
                        enum_values = json.loads(enum_values) if enum_values else None
                    except (json.JSONDecodeError, TypeError):
                        enum_values = None
                
                attribute_definitions.append(AttributeDefinition(
                    code=attr_data["code"],
                    scope=attr_data["scope"],
                    type=attr_data["type"],
                    title=attr_data.get("title"),
                    required=attr_data.get("required", False),
                    facetable=attr_data.get("facetable", False),
                    unit=attr_data.get("unit"),
                    enum_values=enum_values
                ))
            
            # Получаем оси вариантов для этого типа
            variant_axes_stmt = (
                select(t_variant_axes.c.attribute_code)
                .where(t_variant_axes.c.product_type_id == product_type_id)
                .order_by(t_variant_axes.c.attribute_code)
            )
            variant_axes_rows = s.execute(variant_axes_stmt).scalars().all()
            
            result.append(ProductType(
                id=product_type_row["id"],
                code=product_type_row["code"],
                title=product_type_row["title"],
                attribute_definitions=attribute_definitions,
                variant_axes=list(variant_axes_rows)
            ))
        
        return result
