from fastapi.testclient import TestClient

from src.core.app import create_app
from src.core.db import session_scope
from sqlalchemy import MetaData, Table, insert


client = TestClient(create_app())


def test_catalog_products():
    # prepare minimal data in DB
    with session_scope() as s:
        md = MetaData()
        t_order_items = Table("order_items", md, autoload_with=s.bind)
        t_stocks = Table("stocks", md, autoload_with=s.bind)
        t_prices = Table("prices", md, autoload_with=s.bind)
        t_offers = Table("offers", md, autoload_with=s.bind)
        t_cart_items = Table("cart_items", md, autoload_with=s.bind)
        t_products = Table("products", md, autoload_with=s.bind)
        # удаляем зависимые сущности сначала
        s.execute(t_cart_items.delete().where(t_cart_items.c.offer_id.in_(["old-p-100-s", "old-p-100-m", "old-p-200-s", "old-p-200-42"])))
        s.execute(t_order_items.delete().where(t_order_items.c.offer_id.in_(["old-p-100-s", "old-p-100-m", "old-p-200-s", "old-p-200-42"])))
        s.execute(t_stocks.delete().where(t_stocks.c.offer_id.in_(["old-p-100-s", "old-p-100-m", "old-p-200-s", "old-p-200-42"])))
        s.execute(t_prices.delete().where(t_prices.c.offer_id.in_(["old-p-100-s", "old-p-100-m", "old-p-200-s", "old-p-200-42"])))
        s.execute(t_offers.delete().where(t_offers.c.product_id.in_(["old-p-100", "old-p-200"])))
        s.execute(t_products.delete().where(t_products.c.id.in_(["old-p-100", "old-p-200"])))
        s.execute(insert(t_products).values(id="old-p-100", external_id="old-p-100", title="T-Shirt"))
        s.execute(insert(t_products).values(id="old-p-200", external_id="old-p-200", title="Sneakers"))
        # Добавляем предложения и цены для тестирования min_price
        s.execute(insert(t_offers).values(id="old-p-100-s", product_id="old-p-100", sku="old-p-100-s"))
        s.execute(insert(t_offers).values(id="old-p-200-s", product_id="old-p-200", sku="old-p-200-s"))
        s.execute(insert(t_prices).values(offer_id="old-p-100-s", price_type="regular", amount=100.0, currency="RUB"))
        s.execute(insert(t_prices).values(offer_id="old-p-200-s", price_type="regular", amount=200.0, currency="RUB"))
    r = client.get("/api/v1/catalog/products")
    assert r.status_code == 200
    assert isinstance(r.json(), list)
    assert len(r.json()) >= 2


def test_catalog_offers_filter():
    # prepare product and offers
    with session_scope() as s:
        md = MetaData()
        t_order_items = Table("order_items", md, autoload_with=s.bind)
        t_prices = Table("prices", md, autoload_with=s.bind)
        t_stocks = Table("stocks", md, autoload_with=s.bind)
        t_products = Table("products", md, autoload_with=s.bind)
        t_offers = Table("offers", md, autoload_with=s.bind)
        t_cart_items = Table("cart_items", md, autoload_with=s.bind)
        s.execute(t_cart_items.delete().where(t_cart_items.c.offer_id.in_(["old-offer-100-s", "old-offer-100-m"])))
        s.execute(t_order_items.delete().where(t_order_items.c.offer_id.in_(["old-offer-100-s", "old-offer-100-m"])))
        s.execute(t_prices.delete().where(t_prices.c.offer_id.in_(["old-offer-100-s", "old-offer-100-m"])))
        s.execute(t_stocks.delete().where(t_stocks.c.offer_id.in_(["old-offer-100-s", "old-offer-100-m"])))
        s.execute(t_offers.delete().where(t_offers.c.id.in_(["old-offer-100-s", "old-offer-100-m"])))
        s.execute(t_products.delete().where(t_products.c.id == "old-product-100"))
        s.execute(insert(t_products).values(id="old-product-100", external_id="old-product-100", title="T-Shirt"))
        s.execute(insert(t_offers).values(id="old-offer-100-s", product_id="old-product-100", sku="old-offer-100-s"))
        s.execute(insert(t_offers).values(id="old-offer-100-m", product_id="old-product-100", sku="old-offer-100-m"))
        # Добавляем цены для тестирования price в offers
        s.execute(insert(t_prices).values(offer_id="old-offer-100-s", price_type="regular", amount=100.0, currency="RUB"))
        s.execute(insert(t_prices).values(offer_id="old-offer-100-m", price_type="regular", amount=120.0, currency="RUB"))
    r = client.get("/api/v1/catalog/offers", params={"product_id": "old-product-100"})
    assert r.status_code == 200
    items = r.json()
    assert all(o["product_id"] == "old-product-100" for o in items)


