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
        # удаляем зависимые сущности сначала (включая оффер p-200-42)
        s.execute(t_cart_items.delete().where(t_cart_items.c.offer_id.in_(["p-100-s", "p-100-m", "p-200-42"])))
        s.execute(t_order_items.delete().where(t_order_items.c.offer_id.in_(["p-100-s", "p-100-m", "p-200-42"])))
        s.execute(t_stocks.delete().where(t_stocks.c.offer_id.in_(["p-100-s", "p-100-m", "p-200-42"])))
        s.execute(t_prices.delete().where(t_prices.c.offer_id.in_(["p-100-s", "p-100-m", "p-200-42"])))
        s.execute(t_offers.delete().where(t_offers.c.product_id.in_(["p-100", "p-200"])) )
        s.execute(t_products.delete().where(t_products.c.id.in_(["p-100", "p-200"])))
        s.execute(insert(t_products).values(id="p-100", external_id="p-100", title="T-Shirt"))
        s.execute(insert(t_products).values(id="p-200", external_id="p-200", title="Sneakers"))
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
        s.execute(t_cart_items.delete().where(t_cart_items.c.offer_id.in_(["p-100-s", "p-100-m"])))
        s.execute(t_order_items.delete().where(t_order_items.c.offer_id.in_(["p-100-s", "p-100-m"])))
        s.execute(t_prices.delete().where(t_prices.c.offer_id.in_(["p-100-s", "p-100-m"])))
        s.execute(t_stocks.delete().where(t_stocks.c.offer_id.in_(["p-100-s", "p-100-m"])))
        s.execute(t_offers.delete().where(t_offers.c.id.in_(["p-100-s", "p-100-m"])))
        s.execute(t_products.delete().where(t_products.c.id == "p-100"))
        s.execute(insert(t_products).values(id="p-100", external_id="p-100", title="T-Shirt"))
        s.execute(insert(t_offers).values(id="p-100-s", product_id="p-100", sku="p-100-s"))
        s.execute(insert(t_offers).values(id="p-100-m", product_id="p-100", sku="p-100-m"))
    r = client.get("/api/v1/catalog/offers", params={"product_id": "p-100"})
    assert r.status_code == 200
    items = r.json()
    assert all(o["product_id"] == "p-100" for o in items)


