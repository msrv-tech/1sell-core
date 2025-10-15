from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Query
from sqlalchemy import MetaData, Table, select, func

from ..db import session_scope
from ..models.catalog import ProductPublic, OfferPublic, Money, Price


router = APIRouter(tags=["catalog"])  # публичные ручки каталога


@router.get(
    "/catalog/products",
    summary="Public catalog products / Публичный каталог товаров",
    description=(
        "English: Catalog from DB (no auth). Filter by full-text query q over title. Includes min_price.\n\n"
        "Русский: Каталог из БД (без авторизации). Фильтр q по названию. Включает минимальную цену."
    ),
    response_model=list[ProductPublic],
)
def list_catalog_products(q: Optional[str] = Query(default=None)) -> list[ProductPublic]:
    md = MetaData()
    with session_scope() as s:
        t_products = Table("products", md, autoload_with=s.bind)
        t_offers = Table("offers", md, autoload_with=s.bind)
        t_prices = Table("prices", md, autoload_with=s.bind)
        
        # Сначала получаем все продукты
        stmt = select(t_products)
        
        if q and hasattr(t_products.c, "title"):
            stmt = stmt.where(t_products.c.title.ilike(f"%{q}%"))
            
        product_rows = s.execute(stmt.order_by(t_products.c.updated_at.asc().nullsfirst())).mappings().all()
        
        result = []
        for product_row in product_rows:
            product_data = dict(product_row)
            product_id = product_data["id"]
            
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
            
            # Обрабатываем изображения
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
            
            # Удаляем images из product_data, чтобы избежать дублирования
            product_data_clean = {k: v for k, v in product_data.items() if k != "images"}
            
            result.append(ProductPublic(
                **product_data_clean,
                min_price=min_price,
                images=images,
                primary_image_url=primary_image_url
            ))
            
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
def list_catalog_offers(product_id: Optional[str] = Query(default=None)) -> list[OfferPublic]:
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
        
        rows = s.execute(stmt.order_by(t_offers.c.updated_at.asc().nullsfirst())).mappings().all()
        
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
            
            # Удаляем поля цены из данных предложения
            price_fields = ["price_type", "amount", "currency"]
            for field in price_fields:
                offer_data.pop(field, None)
            
            result.append(OfferPublic(
                **offer_data,
                price=price
            ))
            
        return result


