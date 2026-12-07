from __future__ import annotations

from typing import List, Optional
from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import MetaData, Table, select, func

from ..db import session_scope
from ..mw.tenant import get_tenant_id
from ..models.categories import (
    CategoryPublic, 
    CategoryTreeResponse,
    CategoryTreeNode,
    CategoryBreadcrumbsResponse,
    CategoryBreadcrumb,
    CategoryStats
)

router = APIRouter(tags=["catalog", "categories"])


@router.get(
    "/catalog/categories/tree",
    summary="Дерево категорий",
    description="Возвращает полное дерево категорий с количеством товаров",
    response_model=CategoryTreeResponse,
)
def get_category_tree(
    include_inactive: bool = Query(default=False, description="Включать неактивные категории"),
    with_product_count: bool = Query(default=True, description="Включать количество товаров")
) -> CategoryTreeResponse:
    """Получает дерево категорий"""
    md = MetaData()
    
    with session_scope() as s:
        t_categories = Table("categories", md, autoload_with=s.bind)
        t_products = Table("products", md, autoload_with=s.bind)
        
        # Получаем все категории
        categories_stmt = select(t_categories)
        if not include_inactive:
            categories_stmt = categories_stmt.where(t_categories.c.is_active)
        categories_stmt = categories_stmt.order_by(t_categories.c.level, t_categories.c.sort_order, t_categories.c.title)
        
        categories_rows = s.execute(categories_stmt).mappings().all()
        
        # Создаем словарь категорий
        categories_dict = {}
        for row in categories_rows:
            category_data = dict(row)
            category_id = category_data["id"]
            
            # Добавляем количество товаров если нужно
            if with_product_count:
                product_count_stmt = (
                    select(func.count(t_products.c.id))
                    .where(t_products.c.category_id == category_id, t_products.c.tenant_id == get_tenant_id())
                )
                product_count = s.execute(product_count_stmt).scalar() or 0
                category_data["product_count"] = product_count
            else:
                category_data["product_count"] = 0
            
            categories_dict[category_id] = CategoryTreeNode(**category_data)
        
        # Строим дерево
        root_categories = []
        for category in categories_dict.values():
            if category.parent_id is None:
                root_categories.append(category)
            else:
                parent = categories_dict.get(category.parent_id)
                if parent:
                    parent.children.append(category)
        
        # Сортируем корневые категории
        root_categories.sort(key=lambda x: (x.sort_order, x.title))
        
        # Сортируем детей для каждой категории
        def sort_children(category: CategoryTreeNode):
            category.children.sort(key=lambda x: (x.sort_order, x.title))
            for child in category.children:
                sort_children(child)
        
        for root in root_categories:
            sort_children(root)
        
        return CategoryTreeResponse(
            categories=root_categories,
            total_categories=len(categories_dict)
        )


@router.get(
    "/catalog/categories/{category_id}/breadcrumbs",
    summary="Хлебные крошки для категории",
    description="Возвращает путь от корня до указанной категории",
    response_model=CategoryBreadcrumbsResponse,
)
def get_category_breadcrumbs(category_id: str) -> CategoryBreadcrumbsResponse:
    """Получает хлебные крошки для категории"""
    md = MetaData()
    
    with session_scope() as s:
        t_categories = Table("categories", md, autoload_with=s.bind)
        
        # Получаем категорию
        category_stmt = select(t_categories).where(t_categories.c.id == category_id)
        category_row = s.execute(category_stmt).mappings().first()
        
        if not category_row:
            raise HTTPException(status_code=404, detail="Категория не найдена")
        
        category_data = dict(category_row)
        
        # Если есть путь, парсим его
        breadcrumbs = []
        if category_data.get("path"):
            path_parts = category_data["path"].strip("/").split("/")
            for i, path_part in enumerate(path_parts):
                if path_part:
                    # Находим категорию по пути
                    path_cat_stmt = select(t_categories).where(t_categories.c.path == "/" + "/".join(path_parts[:i+1]) + "/")
                    path_cat_row = s.execute(path_cat_stmt).mappings().first()
                    if path_cat_row:
                        path_cat_data = dict(path_cat_row)
                        breadcrumbs.append(CategoryBreadcrumb(
                            id=path_cat_data["id"],
                            title=path_cat_data["title"],
                            path=path_cat_data["path"]
                        ))
        
        # Добавляем текущую категорию если её нет в пути
        if not breadcrumbs or breadcrumbs[-1].id != category_id:
            breadcrumbs.append(CategoryBreadcrumb(
                id=category_data["id"],
                title=category_data["title"],
                path=category_data["path"]
            ))
        
        return CategoryBreadcrumbsResponse(breadcrumbs=breadcrumbs)


@router.get(
    "/catalog/categories/{category_id}/stats",
    summary="Статистика по категории",
    description="Возвращает статистику по категории и её подкатегориям",
    response_model=CategoryStats,
)
def get_category_stats(category_id: str) -> CategoryStats:
    """Получает статистику по категории"""
    md = MetaData()
    
    with session_scope() as s:
        t_categories = Table("categories", md, autoload_with=s.bind)
        t_products = Table("products", md, autoload_with=s.bind)
        
        # Получаем категорию
        category_stmt = select(t_categories).where(t_categories.c.id == category_id)
        category_row = s.execute(category_stmt).mappings().first()
        
        if not category_row:
            raise HTTPException(status_code=404, detail="Категория не найдена")
        
        category_data = dict(category_row)
        
        # Количество товаров в категории
        product_count_stmt = (
            select(func.count(t_products.c.id))
            .where(t_products.c.category_id == category_id, t_products.c.tenant_id == get_tenant_id())
        )
        product_count = s.execute(product_count_stmt).scalar() or 0
        
        # Количество подкатегорий
        subcategory_count_stmt = (
            select(func.count(t_categories.c.id))
            .where(t_categories.c.parent_id == category_id)
        )
        subcategory_count = s.execute(subcategory_count_stmt).scalar() or 0
        
        # Общее количество товаров включая подкатегории
        # Используем рекурсивный запрос для получения всех подкатегорий
        def get_all_subcategories(category_id: str) -> List[str]:
            subcategories_stmt = select(t_categories.c.id).where(t_categories.c.parent_id == category_id)
            subcategories_rows = s.execute(subcategories_stmt).scalars().all()
            
            all_subcategories = list(subcategories_rows)
            for sub_id in subcategories_rows:
                all_subcategories.extend(get_all_subcategories(sub_id))
            
            return all_subcategories
        
        all_subcategory_ids = get_all_subcategories(category_id)
        all_category_ids = [category_id] + all_subcategory_ids
        
        total_products_stmt = (
            select(func.count(t_products.c.id))
            .where(t_products.c.category_id.in_(all_category_ids), t_products.c.tenant_id == get_tenant_id())
        )
        total_products = s.execute(total_products_stmt).scalar() or 0
        
        return CategoryStats(
            id=category_data["id"],
            title=category_data["title"],
            product_count=product_count,
            subcategory_count=subcategory_count,
            total_products=total_products
        )


@router.get(
    "/catalog/categories",
    summary="Список категорий",
    description="Возвращает плоский список категорий с фильтрацией",
    response_model=List[CategoryPublic],
)
def list_categories(
    parent_id: Optional[str] = Query(default=None, description="Фильтр по родительской категории"),
    level: Optional[int] = Query(default=None, description="Фильтр по уровню"),
    is_active: Optional[bool] = Query(default=True, description="Фильтр по активности"),
    search: Optional[str] = Query(default=None, description="Поиск по названию")
) -> List[CategoryPublic]:
    """Получает список категорий с фильтрацией"""
    md = MetaData()
    
    with session_scope() as s:
        t_categories = Table("categories", md, autoload_with=s.bind)
        
        stmt = select(t_categories)
        
        if parent_id is not None:
            stmt = stmt.where(t_categories.c.parent_id == parent_id)
        
        if level is not None:
            stmt = stmt.where(t_categories.c.level == level)
        
        if is_active is not None:
            stmt = stmt.where(t_categories.c.is_active == is_active)
        
        if search:
            stmt = stmt.where(t_categories.c.title.ilike(f"%{search}%"))
        
        stmt = stmt.order_by(t_categories.c.level, t_categories.c.sort_order, t_categories.c.title)
        
        categories_rows = s.execute(stmt).mappings().all()
        
        return [CategoryPublic(**dict(row)) for row in categories_rows]
