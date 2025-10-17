from __future__ import annotations

from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


class CategoryBase(BaseModel):
    """Базовая модель категории"""
    code: str = Field(description="Системный код категории")
    title: str = Field(description="Название категории")
    description: Optional[str] = Field(default=None, description="Описание категории")
    sort_order: int = Field(default=0, description="Порядок сортировки")
    is_active: bool = Field(default=True, description="Активна ли категория")


class CategoryCreate(CategoryBase):
    """Модель для создания категории"""
    parent_id: Optional[str] = Field(default=None, description="ID родительской категории")


class CategoryUpdate(BaseModel):
    """Модель для обновления категории"""
    code: Optional[str] = Field(default=None, description="Системный код категории")
    title: Optional[str] = Field(default=None, description="Название категории")
    description: Optional[str] = Field(default=None, description="Описание категории")
    sort_order: Optional[int] = Field(default=None, description="Порядок сортировки")
    is_active: Optional[bool] = Field(default=None, description="Активна ли категория")
    parent_id: Optional[str] = Field(default=None, description="ID родительской категории")


class CategoryPublic(CategoryBase):
    """Публичная модель категории"""
    id: str = Field(description="ID категории")
    parent_id: Optional[str] = Field(default=None, description="ID родительской категории")
    level: int = Field(description="Уровень в иерархии")
    path: Optional[str] = Field(default=None, description="Путь в дереве")
    created_at: datetime = Field(description="Дата создания")
    updated_at: datetime = Field(description="Дата обновления")
    
    model_config = {"from_attributes": True}


class CategoryTreeNode(CategoryPublic):
    """Узел дерева категорий с детьми"""
    children: List[CategoryTreeNode] = Field(default_factory=list, description="Дочерние категории")
    product_count: Optional[int] = Field(default=None, description="Количество товаров в категории")
    
    model_config = {"from_attributes": True}


class CategoryTreeResponse(BaseModel):
    """Ответ с деревом категорий"""
    categories: List[CategoryTreeNode] = Field(description="Корневые категории дерева")
    total_categories: int = Field(description="Общее количество категорий")


class CategoryBreadcrumb(BaseModel):
    """Хлебные крошки для навигации по категориям"""
    id: str = Field(description="ID категории")
    title: str = Field(description="Название категории")
    path: str = Field(description="Путь к категории")


class CategoryBreadcrumbsResponse(BaseModel):
    """Ответ с хлебными крошками"""
    breadcrumbs: List[CategoryBreadcrumb] = Field(description="Путь от корня до категории")


class CategoryStats(BaseModel):
    """Статистика по категории"""
    id: str = Field(description="ID категории")
    title: str = Field(description="Название категории")
    product_count: int = Field(description="Количество товаров")
    subcategory_count: int = Field(description="Количество подкатегорий")
    total_products: int = Field(description="Общее количество товаров включая подкатегории")
