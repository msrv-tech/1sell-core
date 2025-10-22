"""
Тесты для иерархических категорий
"""

import pytest
from fastapi.testclient import TestClient

from src.core.app import create_app


app = create_app()
client = TestClient(app)


@pytest.fixture(scope="class", autouse=True)
def ensure_test_data():
    """Ensure test data exists before running hierarchical category tests"""
    from src.core.db import session_scope
    from sqlalchemy import text
    
    with session_scope() as s:
        count = s.execute(text("SELECT COUNT(*) FROM categories")).fetchone()[0]
        if count < 10:
            # Re-seed if data was cleaned up by other tests
            import sys
            import os
            sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
            from scripts.seed_clothing_store import main as seed_main
            print("\n🔄 Re-seeding database for category tests...")
            seed_main()
            print("✅ Database re-seeded\n")
    yield


class TestHierarchicalCategories:
    """Тесты для иерархических категорий"""
    
    def test_category_tree(self):
        """Тест получения дерева категорий"""
        response = client.get("/api/v1/catalog/categories/tree")
        assert response.status_code == 200
        
        data = response.json()
        assert "categories" in data
        assert "total_categories" in data
        assert data["total_categories"] > 0
        
        # Проверяем структуру дерева
        categories = data["categories"]
        assert len(categories) > 0
        
        # Проверяем, что есть корневые категории
        for category in categories:
            assert "id" in category
            assert "title" in category
            assert "level" in category
            assert "children" in category
            assert category["level"] == 0  # Корневые категории
    
    def test_category_tree_with_product_count(self):
        """Тест дерева категорий с количеством товаров"""
        response = client.get("/api/v1/catalog/categories/tree?with_product_count=true")
        assert response.status_code == 200
        
        data = response.json()
        categories = data["categories"]
        
        # Проверяем, что есть информация о количестве товаров
        for category in categories:
            assert "product_count" in category
            
            # Проверяем дочерние категории
            for child in category.get("children", []):
                assert "product_count" in child
    
    def test_category_breadcrumbs(self):
        """Тест хлебных крошек для категории"""
        response = client.get("/api/v1/catalog/categories/mens-clothing/breadcrumbs")
        assert response.status_code == 200
        
        data = response.json()
        assert "breadcrumbs" in data
        
        breadcrumbs = data["breadcrumbs"]
        assert len(breadcrumbs) > 0
        
        # Проверяем структуру хлебных крошек
        for crumb in breadcrumbs:
            assert "id" in crumb
            assert "title" in crumb
            assert "path" in crumb
    
    def test_category_breadcrumbs_not_found(self):
        """Тест хлебных крошек для несуществующей категории"""
        response = client.get("/api/v1/catalog/categories/non-existent/breadcrumbs")
        assert response.status_code == 404
        
        data = response.json()
        assert "error" in data
        assert "не найдена" in data["error"]["message"].lower()
    
    def test_category_stats(self):
        """Тест статистики категории"""
        response = client.get("/api/v1/catalog/categories/mens-clothing/stats")
        assert response.status_code == 200
        
        data = response.json()
        assert "id" in data
        assert "title" in data
        assert "product_count" in data
        assert "subcategory_count" in data
        assert "total_products" in data
        
        # Проверяем типы данных
        assert isinstance(data["product_count"], int)
        assert isinstance(data["subcategory_count"], int)
        assert isinstance(data["total_products"], int)
    
    def test_category_stats_not_found(self):
        """Тест статистики для несуществующей категории"""
        response = client.get("/api/v1/catalog/categories/non-existent/stats")
        assert response.status_code == 404
    
    def test_list_categories(self):
        """Тест получения списка категорий"""
        response = client.get("/api/v1/catalog/categories")
        assert response.status_code == 200
        
        data = response.json()
        assert isinstance(data, list)
        
        if len(data) > 0:
            category = data[0]
            assert "id" in category
            assert "title" in category
            assert "level" in category
            assert "parent_id" in category
    
    def test_list_categories_by_parent(self):
        """Тест фильтрации категорий по родительской категории"""
        response = client.get("/api/v1/catalog/categories?parent_id=clothing")
        assert response.status_code == 200
        
        data = response.json()
        assert isinstance(data, list)
        
        # Проверяем, что все категории имеют указанного родителя
        for category in data:
            assert category["parent_id"] == "clothing"
    
    def test_list_categories_by_level(self):
        """Тест фильтрации категорий по уровню"""
        response = client.get("/api/v1/catalog/categories?level=0")
        assert response.status_code == 200
        
        data = response.json()
        assert isinstance(data, list)
        
        # Проверяем, что все категории имеют указанный уровень
        for category in data:
            assert category["level"] == 0
    
    def test_list_categories_search(self):
        """Тест поиска категорий по названию"""
        response = client.get("/api/v1/catalog/categories?search=мужская")
        assert response.status_code == 200
        
        data = response.json()
        assert isinstance(data, list)
        
        # Проверяем, что все найденные категории содержат поисковый запрос
        for category in data:
            assert "мужская" in category["title"].lower()
    
    def test_list_categories_active_only(self):
        """Тест фильтрации только активных категорий"""
        response = client.get("/api/v1/catalog/categories?is_active=true")
        assert response.status_code == 200
        
        data = response.json()
        assert isinstance(data, list)
        
        # Проверяем, что все категории активны
        for category in data:
            assert category["is_active"] is True
    
    def test_facets_with_hierarchical_categories(self):
        """Тест фасетов с иерархическими категориями"""
        response = client.get("/api/v1/catalog/facets")
        assert response.status_code == 200
        
        data = response.json()
        facets = data.get("facets", {})
        
        # Проверяем, что есть фасет категорий
        assert "category" in facets
        
        category_buckets = facets["category"]
        assert isinstance(category_buckets, list)
        
        # Проверяем структуру бакетов категорий
        for bucket in category_buckets:
            assert "value_slug" in bucket
            assert "value_label_ru" in bucket
            assert "count" in bucket
            assert isinstance(bucket["count"], int)
    
    def test_facets_filter_by_category_id(self):
        """Тест фасетов с фильтрацией по ID категории"""
        response = client.get("/api/v1/catalog/facets?category=mens-clothing")
        assert response.status_code == 200
        
        data = response.json()
        facets = data.get("facets", {})
        
        # Проверяем, что есть фасет категорий
        if "category" in facets:
            category_buckets = facets["category"]
            # Должна быть только одна категория в результатах
            assert len(category_buckets) == 1
            assert category_buckets[0]["value_slug"] == "muzhskaya-odezhda"
            assert category_buckets[0]["value_label_ru"] == "Мужская одежда"
    
    def test_facets_filter_by_category_path(self):
        """Тест фасетов с фильтрацией по пути категории"""
        response = client.get("/api/v1/catalog/facets?category=/clothing/mens-clothing/")
        assert response.status_code == 200
        
        data = response.json()
        facets = data.get("facets", {})
        
        # Проверяем, что есть результаты
        assert len(facets) > 0
        
        # Проверяем, что есть фасет категорий
        if "category" in facets:
            category_buckets = facets["category"]
            # Должна быть только одна категория в результатах
            assert len(category_buckets) == 1
            assert category_buckets[0]["value_slug"] == "muzhskaya-odezhda"
            assert category_buckets[0]["value_label_ru"] == "Мужская одежда"
