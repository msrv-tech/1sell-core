from fastapi.testclient import TestClient

from src.core.app import create_app
from src.core.db import session_scope
from sqlalchemy import MetaData, Table, insert


client = TestClient(create_app())


def test_catalog_products_with_min_price():
    """Тест что /catalog/products возвращает min_price"""
    # Подготавливаем тестовые данные
    with session_scope() as s:
        md = MetaData()
        t_order_items = Table("order_items", md, autoload_with=s.bind)
        t_stocks = Table("stocks", md, autoload_with=s.bind)
        t_prices = Table("prices", md, autoload_with=s.bind)
        t_offers = Table("offers", md, autoload_with=s.bind)
        t_cart_items = Table("cart_items", md, autoload_with=s.bind)
        t_products = Table("products", md, autoload_with=s.bind)
        
        # Очищаем тестовые данные
        test_offers = ["test-p-100-s", "test-p-100-m", "test-p-200-s"]
        test_products = ["test-p-100", "test-p-200"]
        
        s.execute(t_cart_items.delete().where(t_cart_items.c.offer_id.in_(test_offers)))
        s.execute(t_order_items.delete().where(t_order_items.c.offer_id.in_(test_offers)))
        s.execute(t_stocks.delete().where(t_stocks.c.offer_id.in_(test_offers)))
        s.execute(t_prices.delete().where(t_prices.c.offer_id.in_(test_offers)))
        s.execute(t_offers.delete().where(t_offers.c.product_id.in_(test_products)))
        s.execute(t_products.delete().where(t_products.c.id.in_(test_products)))
        
        # Создаем продукты
        s.execute(insert(t_products).values(id="test-p-100", external_id="test-p-100", title="Test T-Shirt"))
        s.execute(insert(t_products).values(id="test-p-200", external_id="test-p-200", title="Test Sneakers"))
        
        # Создаем предложения с разными ценами
        s.execute(insert(t_offers).values(id="test-p-100-s", product_id="test-p-100", sku="test-p-100-s"))
        s.execute(insert(t_offers).values(id="test-p-100-m", product_id="test-p-100", sku="test-p-100-m"))
        s.execute(insert(t_offers).values(id="test-p-200-s", product_id="test-p-200", sku="test-p-200-s"))
        
        # Создаем цены (для p-100 минимальная будет 100)
        s.execute(insert(t_prices).values(offer_id="test-p-100-s", price_type="regular", amount=100.0, currency="RUB"))
        s.execute(insert(t_prices).values(offer_id="test-p-100-m", price_type="regular", amount=120.0, currency="RUB"))
        s.execute(insert(t_prices).values(offer_id="test-p-200-s", price_type="regular", amount=200.0, currency="RUB"))
        
        s.commit()
    
    # Тестируем API
    r = client.get("/api/v1/catalog/products")
    assert r.status_code == 200
    
    products = r.json()
    assert len(products) >= 2
    
    # Находим наши тестовые продукты
    test_product_100 = next((p for p in products if p["id"] == "test-p-100"), None)
    test_product_200 = next((p for p in products if p["id"] == "test-p-200"), None)
    
    assert test_product_100 is not None
    assert test_product_200 is not None
    
    # Проверяем структуру ProductPublic
    assert "id" in test_product_100
    assert "title" in test_product_100
    assert "external_id" in test_product_100
    assert "min_price" in test_product_100
    
    # Проверяем min_price для p-100 (должна быть 100.0 - минимальная из 100 и 120)
    min_price_100 = test_product_100["min_price"]
    assert min_price_100 is not None
    assert min_price_100["amount"] == 100.0
    assert min_price_100["currency"] == "RUB"
    
    # Проверяем min_price для p-200
    min_price_200 = test_product_200["min_price"]
    assert min_price_200 is not None
    assert min_price_200["amount"] == 200.0
    assert min_price_200["currency"] == "RUB"


def test_catalog_offers_with_price():
    """Тест что /catalog/offers возвращает price"""
    # Подготавливаем тестовые данные
    with session_scope() as s:
        md = MetaData()
        t_order_items = Table("order_items", md, autoload_with=s.bind)
        t_prices = Table("prices", md, autoload_with=s.bind)
        t_stocks = Table("stocks", md, autoload_with=s.bind)
        t_products = Table("products", md, autoload_with=s.bind)
        t_offers = Table("offers", md, autoload_with=s.bind)
        t_cart_items = Table("cart_items", md, autoload_with=s.bind)
        
        # Очищаем тестовые данные
        test_offers = ["test-offer-1", "test-offer-2"]
        test_products = ["test-product-offers"]
        
        s.execute(t_cart_items.delete().where(t_cart_items.c.offer_id.in_(test_offers)))
        s.execute(t_order_items.delete().where(t_order_items.c.offer_id.in_(test_offers)))
        s.execute(t_prices.delete().where(t_prices.c.offer_id.in_(test_offers)))
        s.execute(t_stocks.delete().where(t_stocks.c.offer_id.in_(test_offers)))
        s.execute(t_offers.delete().where(t_offers.c.id.in_(test_offers)))
        s.execute(t_products.delete().where(t_products.c.id.in_(test_products)))
        
        # Создаем продукт и предложения
        s.execute(insert(t_products).values(id="test-product-offers", external_id="test-product-offers", title="Test Product"))
        s.execute(insert(t_offers).values(id="test-offer-1", product_id="test-product-offers", sku="test-sku-1"))
        s.execute(insert(t_offers).values(id="test-offer-2", product_id="test-product-offers", sku="test-sku-2"))
        
        # Создаем цены
        s.execute(insert(t_prices).values(
            offer_id="test-offer-1", 
            price_type="regular", 
            amount=150.0, 
            currency="RUB"
        ))
        s.execute(insert(t_prices).values(
            offer_id="test-offer-2", 
            price_type="regular", 
            amount=200.0, 
            currency="RUB"
        ))
        
        s.commit()
    
    # Тестируем API
    r = client.get("/api/v1/catalog/offers", params={"product_id": "test-product-offers"})
    assert r.status_code == 200
    
    offers = r.json()
    assert len(offers) == 2
    
    # Проверяем структуру OfferPublic
    for offer in offers:
        assert "id" in offer
        assert "product_id" in offer
        assert "sku" in offer
        assert "price" in offer
        
        # Проверяем структуру Price
        price = offer["price"]
        assert price is not None
        assert "offer_id" in price
        assert "price_type" in price
        assert "amount" in price
        assert "currency" in price
        
        assert price["offer_id"] == offer["id"]
        assert price["price_type"] == "regular"
        assert price["currency"] == "RUB"
        
        # Проверяем конкретные значения
        if offer["id"] == "test-offer-1":
            assert price["amount"] == 150.0
        elif offer["id"] == "test-offer-2":
            assert price["amount"] == 200.0


def test_catalog_products_no_price():
    """Тест что продукты без цен возвращаются с min_price = null"""
    with session_scope() as s:
        md = MetaData()
        t_products = Table("products", md, autoload_with=s.bind)
        
        # Очищаем и создаем продукт без предложений/цен
        s.execute(t_products.delete().where(t_products.c.id == "test-no-price"))
        s.execute(insert(t_products).values(id="test-no-price", external_id="test-no-price", title="Product No Price"))
        s.commit()
    
    # Тестируем API
    r = client.get("/api/v1/catalog/products")
    assert r.status_code == 200
    
    products = r.json()
    no_price_product = next((p for p in products if p["id"] == "test-no-price"), None)
    
    assert no_price_product is not None
    assert no_price_product["min_price"] is None
