from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Query, Response
from sqlalchemy import MetaData, Table, select, func
import hashlib
import json

from ..db import session_scope
from ..models.catalog import ProductPublic, OfferPublic, Money, Price


router = APIRouter(tags=["catalog"])  # публичные ручки каталога


def _convert_category_path_to_api_format(category_path: str) -> str:
    """Преобразует путь категории из БД в формат API (apparel/men/...)"""
    if not category_path:
        return None
    
    # Убираем начальный и конечный слеш
    path = category_path.strip("/")
    
    # Разбиваем на части
    parts = path.split("/")
    
    # Маппинг русских названий на английские коды
    category_mapping = {
        "clothing": "apparel",
        "shoes": "shoes", 
        "accessories": "accessories",
        "mens-clothing": "men",
        "womens-clothing": "women",
        "kids-clothing": "kids",
        "mens-shoes": "men",
        "womens-shoes": "women", 
        "kids-shoes": "kids",
        "mens-tops": "tops",
        "mens-bottoms": "bottoms",
        "mens-outerwear": "outerwear",
        "womens-tops": "tops",
        "womens-bottoms": "bottoms", 
        "womens-dresses": "dresses",
        "kids-tops": "tops",
        "kids-bottoms": "bottoms"
    }
    
    # Преобразуем каждую часть
    api_parts = []
    for part in parts:
        if part in category_mapping:
            api_parts.append(category_mapping[part])
        else:
            # Если нет маппинга, используем как есть
            api_parts.append(part)
    
    return "/".join(api_parts)


def _generate_etag(data: list) -> str:
    """Генерирует ETag для списка данных"""
    content = json.dumps(data, sort_keys=True, default=str)
    return hashlib.md5(content.encode()).hexdigest()


def _set_cache_headers(response: Response, etag: str):
    """Устанавливает заголовки кеширования"""
    response.headers["Cache-Control"] = "public, max-age=60"
    response.headers["ETag"] = f'"{etag}"'


@router.get(
    "/catalog/products",
    summary="Public catalog products / Публичный каталог товаров",
    description=(
        "English: Catalog from DB (no auth). Filter by full-text query q over title. Includes min_price.\n\n"
        "Русский: Каталог из БД (без авторизации). Фильтр q по названию. Включает минимальную цену."
    ),
    response_model=list[ProductPublic],
)
def list_catalog_products(q: Optional[str] = Query(default=None), response: Response = None) -> list[ProductPublic]:
    md = MetaData()
    with session_scope() as s:
        t_products = Table("products", md, autoload_with=s.bind)
        t_offers = Table("offers", md, autoload_with=s.bind)
        t_prices = Table("prices", md, autoload_with=s.bind)
        t_categories = Table("categories", md, autoload_with=s.bind)
        
        # Получаем продукты с информацией о категориях
        stmt = (
            select(t_products, t_categories.c.title.label("category_title"), t_categories.c.path.label("category_path"))
            .outerjoin(t_categories, t_products.c.category_id == t_categories.c.id)
        )
        
        if q and hasattr(t_products.c, "title"):
            stmt = stmt.where(t_products.c.title.ilike(f"%{q}%"))
            
        product_rows = s.execute(stmt.order_by(t_products.c.updated_at.desc().nullslast())).mappings().all()
        
        result = []
        for product_row in product_rows:
            product_data = dict(product_row)
            product_id = product_data["id"]
            
            # Получаем название категории и путь
            category_title = product_data.get("category_title")
            category_path = product_data.get("category_path")
            
            if category_title:
                product_data["category"] = category_title
                # Преобразуем путь категории в формат API
                product_data["primary_category_path"] = _convert_category_path_to_api_format(category_path)
            else:
                product_data["category"] = None
                product_data["primary_category_path"] = None
            
            # Находим минимальную цену для продукта
            min_price_stmt = (
                select(func.min(t_prices.c.amount), t_prices.c.currency)
                .select_from(t_products)
                .join(t_offers, t_products.c.id == t_offers.c.product_id)
                .join(t_prices, t_offers.c.id == t_prices.c.offer_id)
                .where(t_products.c.id == product_id)
                .where(t_prices.c.price_type == "regular")
                .group_by(t_prices.c.currency)
                .order_by(func.min(t_prices.c.amount))
                .limit(1)
            )
            
            min_price_row = s.execute(min_price_stmt).first()
            min_price = None
            if min_price_row and min_price_row[0] is not None:
                min_price = Money(
                    amount=float(min_price_row[0]),
                    currency=min_price_row[1] or "RUB"
                )
            
            # Обрабатываем изображения для primary_image_url
            images = product_data.get("images", [])
            if isinstance(images, str):
                # Если images - это строка (JSON), парсим её
                try:
                    import json
                    images = json.loads(images) if images else []
                except (json.JSONDecodeError, TypeError):
                    images = []
            elif not isinstance(images, list):
                images = []
            
            # Определяем primary_image_url (первое изображение)
            primary_image_url = images[0] if images else None
            
            # Удаляем поля, которые не нужны в ProductPublic
            fields_to_remove = ["images"]
            product_data_clean = {k: v for k, v in product_data.items() if k not in fields_to_remove}
            
            result.append(ProductPublic(
                **product_data_clean,
                min_price=min_price,
                primary_image_url=primary_image_url
            ))
            
        # Устанавливаем заголовки кеширования
        if response:
            etag = _generate_etag([item.model_dump() for item in result])
            _set_cache_headers(response, etag)
            
        return result


@router.get(
    "/catalog/offers",
    summary="Public catalog offers / Публичный каталог предложений",
    description=(
        "English: Offers from DB (no auth). Filter by product_id. Includes price.\n\n"
        "Русский: Предложения из БД (без авторизации). Фильтр по product_id. Включает цену."
    ),
    response_model=list[OfferPublic],
)
def list_catalog_offers(product_id: Optional[str] = Query(default=None), response: Response = None) -> list[OfferPublic]:
    md = MetaData()
    with session_scope() as s:
        t_offers = Table("offers", md, autoload_with=s.bind)
        t_prices = Table("prices", md, autoload_with=s.bind)
        
        # JOIN с ценами для получения актуальной цены
        stmt = (
            select(t_offers, t_prices)
            .outerjoin(t_prices, t_offers.c.id == t_prices.c.offer_id)
            .where(t_prices.c.price_type == "regular")  # только обычные цены
        )
        
        if product_id:
            stmt = stmt.where(t_offers.c.product_id == product_id)
        
        rows = s.execute(stmt.order_by(t_offers.c.updated_at.desc().nullslast())).mappings().all()
        
        result = []
        for row in rows:
            offer_data = dict(row)
            
            # Формируем price если есть цена
            price = None
            if offer_data.get("amount") is not None:
                price = Price(
                    offer_id=offer_data["id"],
                    price_type=offer_data.get("price_type", "regular"),
                    amount=float(offer_data["amount"]),
                    currency=offer_data.get("currency", "RUB"),
                    updated_at=offer_data.get("updated_at")
                )
            
            # Обрабатываем изображения
            images = offer_data.get("images", [])
            if isinstance(images, str):
                try:
                    import json
                    images = json.loads(images) if images else []
                except (json.JSONDecodeError, TypeError):
                    images = []
            elif not isinstance(images, list):
                images = []
            
            # Обрабатываем видео
            videos = offer_data.get("videos", [])
            if isinstance(videos, str):
                try:
                    import json
                    videos = json.loads(videos) if videos else []
                except (json.JSONDecodeError, TypeError):
                    videos = []
            elif not isinstance(videos, list):
                videos = []
            
            # Удаляем поля цены и медиа из данных предложения
            fields_to_remove = ["price_type", "amount", "currency", "images", "videos"]
            for field in fields_to_remove:
                offer_data.pop(field, None)
            
            result.append(OfferPublic(
                **offer_data,
                price=price,
                images=images,
                videos=videos
            ))
            
        # Устанавливаем заголовки кеширования
        if response:
            etag = _generate_etag([item.model_dump() for item in result])
            _set_cache_headers(response, etag)
            
        return result


