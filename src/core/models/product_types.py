from __future__ import annotations

from typing import Optional, List, Dict
from pydantic import BaseModel, Field


class AttributeDefinition(BaseModel):
    """Определение атрибута для типа продукта"""

    code: str = Field(description="Системный код атрибута (например, color)")
    scope: str = Field(
        description="Уровень применения атрибута", pattern="^(product|offer)$"
    )
    type: str = Field(
        description="Тип значения", pattern="^(string|number|enum|boolean|ref)$"
    )
    title: Optional[str] = Field(default=None, description="Человекочитаемое имя")
    required: bool = Field(default=False, description="Обязательный атрибут")
    facetable: bool = Field(
        default=False, description="Можно ли строить по нему фасеты/фильтры"
    )
    unit: Optional[str] = Field(
        default=None, description="Единица измерения (если применимо)"
    )
    enum_values: Optional[List[str]] = Field(
        default=None, description="Допустимые значения для enum"
    )


class ProductType(BaseModel):
    """Тип продукта с определениями атрибутов"""

    id: str = Field(description="ID типа продукта")
    code: str = Field(description="Системный код типа")
    title: str = Field(description="Человекочитаемое название типа (например, Одежда)")
    attribute_definitions: List[AttributeDefinition] = Field(
        default_factory=list, description="Определения атрибутов для типа продукта"
    )
    variant_axes: List[str] = Field(
        default_factory=list,
        description="Подмножество кодов атрибутов уровня офера, задающих варианты (например, color,size)",
    )


class FacetBucket(BaseModel):
    """Бакет фасета с количеством"""

    value_slug: str = Field(description="Slug значения для фильтрации")
    value_label_ru: str = Field(description="Русское название значения для отображения")
    count: int = Field(description="Количество товаров/оферов с таким значением")


class FacetsResponse(BaseModel):
    """Ответ с фасетами для фильтрации"""

    facets: Dict[str, List[FacetBucket]] = Field(
        description="Словарь: код атрибута → массив бакетов"
    )
    total_offers: int = Field(
        default=0, description="Общее количество оферов в выборке"
    )
