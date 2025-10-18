"""
Тесты для эндпоинта /catalog/facets с поддержкой фильтрации
"""

import pytest
from fastapi.testclient import TestClient
from src.core.app import create_app


app = create_app()
client = TestClient(app)


@pytest.fixture(scope="class", autouse=True)
def ensure_test_data():
    """Ensure test data exists before running facets tests"""
    from src.core.db import session_scope
    from sqlalchemy import text
    
    with session_scope() as s:
        count = s.execute(text("SELECT COUNT(*) FROM offers")).fetchone()[0]
        if count < 10:
            # Re-seed if data was cleaned up by other tests
            import sys
            import os
            sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
            from scripts.seed_clothing_store import main as seed_main
            print("\n🔄 Re-seeding database for facets tests...")
            seed_main()
            print("✅ Database re-seeded\n")
    yield


class TestFacetsFiltering:
    """Тесты для фильтрации фасетов"""
    
    def test_facets_without_filters(self):
        """Тест получения фасетов без фильтров"""
        response = client.get("/api/v1/catalog/facets")
        assert response.status_code == 200
        
        data = response.json()
        facets = data.get("facets", {})
        
        # Должны быть фасеты для цветов, размеров, брендов и категорий
        assert "color" in facets
        assert "size" in facets
        assert "brand" in facets
        assert "category" in facets
        
        # Проверяем содержимое фасетов
        assert len(facets["color"]) > 0
        assert len(facets["size"]) > 0
        assert len(facets["brand"]) > 0
        assert len(facets["category"]) > 0
    
    def test_facets_filter_by_category(self):
        """Тест фильтрации фасетов по категории"""
        response = client.get("/api/v1/catalog/facets?category=mens-clothing")
        assert response.status_code == 200
        
        data = response.json()
        facets = data.get("facets", {})
        
        # Проверяем, что в категории только "Мужская одежда"
        category_buckets = facets["category"]
        assert len(category_buckets) == 1
        assert category_buckets[0]["value"] == "Мужская одежда"
        
        # Проверяем, что есть другие фасеты
        assert "color" in facets
        assert "size" in facets
        assert "brand" in facets
    
    def test_facets_filter_by_brand(self):
        """Тест фильтрации фасетов по бренду"""
        response = client.get("/api/v1/catalog/facets?brand=ComfortWear")
        assert response.status_code == 200
        
        data = response.json()
        facets = data.get("facets", {})
        
        # Проверяем, что бренд только "ComfortWear"
        brand_buckets = facets["brand"]
        assert len(brand_buckets) == 1
        assert brand_buckets[0]["value"] == "ComfortWear"
        
        # Проверяем, что есть другие фасеты
        assert "color" in facets
        assert "size" in facets
        assert "category" in facets
    
    def test_facets_filter_by_price(self):
        """Тест фильтрации фасетов по цене"""
        response = client.get("/api/v1/catalog/facets?price_min=2000&price_max=3000")
        assert response.status_code == 200
        
        data = response.json()
        facets = data.get("facets", {})
        
        # Проверяем, что есть фасеты
        assert len(facets) > 0
        assert "color" in facets or "size" in facets or "brand" in facets or "category" in facets
    
    def test_facets_combined_filters(self):
        """Тест комбинированной фильтрации"""
        response = client.get("/api/v1/catalog/facets?category=mens-clothing&brand=ComfortWear")
        assert response.status_code == 200
        
        data = response.json()
        facets = data.get("facets", {})
        
        # Проверяем категории
        category_buckets = facets["category"]
        assert len(category_buckets) == 1
        assert category_buckets[0]["value"] == "Мужская одежда"
        
        # Проверяем бренды
        brand_buckets = facets["brand"]
        assert len(brand_buckets) == 1
        assert brand_buckets[0]["value"] == "ComfortWear"
        
        # Проверяем, что есть другие фасеты
        assert "color" in facets
        assert "size" in facets
    
    def test_facets_empty_result(self):
        """Тест получения пустого результата при несуществующей категории"""
        response = client.get("/api/v1/catalog/facets?category=Несуществующая категория")
        assert response.status_code == 200
        
        data = response.json()
        facets = data.get("facets", {})
        
        # Результат должен быть пустым
        assert len(facets) == 0
    
    def test_facets_search_query(self):
        """Тест поиска с фасетами"""
        response = client.get("/api/v1/catalog/facets?q=толстовка")
        assert response.status_code == 200
        
        data = response.json()
        facets = data.get("facets", {})
        
        # Проверяем, что есть фасеты
        assert len(facets) > 0
        assert "color" in facets or "size" in facets or "brand" in facets or "category" in facets