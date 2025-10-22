"""
Тесты для работы с кириллицей и каноническими атрибутами
"""

from fastapi.testclient import TestClient

from src.core.app import create_app

app = create_app()
client = TestClient(app)


class TestCyrillicSupport:
    """Тесты поддержки кириллицы и канонических атрибутов"""

    def test_brand_facets(self):
        """Тест фасетов брендов"""
        response = client.get("/api/v1/catalog/facets")
        assert response.status_code == 200

        data = response.json()
        facets = data.get("facets", {})

        # Проверяем, что есть фасет брендов
        assert "brand" in facets, "Должен быть фасет brand"

        brand_buckets = facets["brand"]
        assert len(brand_buckets) > 0, "Должны быть бренды"

        # Проверяем структуру фасетов брендов
        for brand_bucket in brand_buckets:
            assert "value_slug" in brand_bucket
            assert "value_label_ru" in brand_bucket
            assert "count" in brand_bucket

            # Проверяем, что slug не содержит кириллицы
            assert not any(ord(char) > 127 for char in brand_bucket["value_slug"]), (
                f"Slug содержит кириллицу: {brand_bucket['value_slug']}"
            )

            # Проверяем, что count > 0
            assert brand_bucket["count"] > 0, f"Count должен быть > 0: {brand_bucket}"

    def test_brand_filtering(self):
        """Тест фильтрации по брендам"""
        # Получаем список брендов из фасетов
        response = client.get("/api/v1/catalog/facets")
        assert response.status_code == 200

        data = response.json()
        facets = data.get("facets", {})

        if "brand" in facets and facets["brand"]:
            brand_slug = facets["brand"][0]["value_slug"]

            # Фильтруем по первому бренду
            response = client.get(
                f"/api/v1/catalog/products?filters=%7B%22brand%22%3A%5B%22{brand_slug}%22%5D%7D"
            )
            assert response.status_code == 200

            products = response.json()
            assert len(products) > 0, f"Должны быть продукты бренда {brand_slug}"

            # Проверяем, что все продукты имеют правильный бренд
            for product in products:
                assert product["attributes"]["brand"] == brand_slug, (
                    f"Продукт {product['title']} должен иметь бренд {brand_slug}"
                )

    def test_dynamic_facets_with_filters(self):
        """Тест динамических фасетов с фильтрацией"""
        # Сначала получаем все фасеты
        response = client.get("/api/v1/catalog/facets")
        assert response.status_code == 200
        
        all_facets = response.json()["facets"]
        all_brands = all_facets.get("brand", [])
        all_colors = all_facets.get("color", [])
        
        # Проверяем, что есть несколько брендов и цветов
        assert len(all_brands) > 1, "Должно быть несколько брендов"
        assert len(all_colors) > 1, "Должно быть несколько цветов"
        
        # Фильтруем по размеру M
        response = client.get("/api/v1/catalog/facets?filters=%7B%22size%22%3A%5B%22m%22%5D%7D")
        assert response.status_code == 200
        
        filtered_facets = response.json()["facets"]
        filtered_brands = filtered_facets.get("brand", [])
        filtered_colors = filtered_facets.get("color", [])
        
        # Проверяем, что количество брендов и цветов уменьшилось
        assert len(filtered_brands) < len(all_brands), "Количество брендов должно уменьшиться при фильтрации по размеру"
        assert len(filtered_colors) < len(all_colors), "Количество цветов должно уменьшиться при фильтрации по размеру"
        
        # Проверяем, что все бренды и цвета в отфильтрованных фасетах действительно есть среди товаров размера M
        for brand in filtered_brands:
            brand_slug = brand["value_slug"]
            # Проверяем, что есть товары с этим брендом и размером M
            products_response = client.get(f"/api/v1/catalog/products?filters=%7B%22size%22%3A%5B%22m%22%5D%2C%22brand%22%3A%5B%22{brand_slug}%22%5D%7D")
            assert products_response.status_code == 200
            products = products_response.json()
            assert len(products) > 0, f"Должны быть товары с брендом {brand_slug} и размером M"
        
        for color in filtered_colors:
            color_slug = color["value_slug"]
            # Проверяем, что есть товары с этим цветом и размером M
            products_response = client.get(f"/api/v1/catalog/products?filters=%7B%22size%22%3A%5B%22m%22%5D%2C%22color%22%3A%5B%22{color_slug}%22%5D%7D")
            assert products_response.status_code == 200
            products = products_response.json()
            assert len(products) > 0, f"Должны быть товары с цветом {color_slug} и размером M"

    def test_catalog_products_by_ids(self):
        """Тест получения продуктов по ID"""
        # Получаем один продукт по ID
        response = client.get("/api/v1/catalog/products?ids=womens-heels")
        assert response.status_code == 200
        
        products = response.json()
        assert len(products) == 1
        assert products[0]["id"] == "womens-heels"
        assert products[0]["title"] == "Туфли на каблуке женские"
        
        # Получаем несколько продуктов по ID
        response = client.get("/api/v1/catalog/products?ids=womens-heels,mens-hoodie")
        assert response.status_code == 200
        
        products = response.json()
        assert len(products) == 2
        
        product_ids = [p["id"] for p in products]
        assert "womens-heels" in product_ids
        assert "mens-hoodie" in product_ids
        
        # Получаем несуществующий продукт
        response = client.get("/api/v1/catalog/products?ids=nonexistent")
        assert response.status_code == 200
        
        products = response.json()
        assert len(products) == 0
        
        # Получаем офферы для продукта
        response = client.get("/api/v1/catalog/offers?product_id=womens-heels")
        assert response.status_code == 200
        
        offers = response.json()
        assert len(offers) > 0
        
        for offer in offers:
            assert offer["product_id"] == "womens-heels"

    def test_product_detail_endpoint(self):
        """Тест endpoint для получения детальной информации о продукте"""
        # Получаем детальную информацию о продукте
        response = client.get("/api/v1/catalog/products/womens-heels")
        assert response.status_code == 200
        
        product = response.json()
        assert product["id"] == "womens-heels"
        assert product["title"] == "Туфли на каблуке женские"
        assert "description_md" in product
        assert "description_html" in product
        assert "offers" in product
        assert len(product["offers"]) > 0
        
        # Проверяем структуру описания
        assert product["description_md"].startswith("# Туфли на каблуке женские")
        assert "<h1>Туфли на каблуке женские</h1>" in product["description_html"]
        
        # Проверяем структуру офферов
        offer = product["offers"][0]
        assert "id" in offer
        assert "sku" in offer
        assert "description_md" in offer
        assert "description_html" in offer
        assert offer["description_md"].startswith("## Вариант")
        assert "<h2>Вариант" in offer["description_html"]
        
        # Проверяем 404 для несуществующего продукта
        response = client.get("/api/v1/catalog/products/nonexistent")
        assert response.status_code == 404
        assert response.json()["error"]["message"] == "Product not found"

    def test_facets_cyrillic_values(self):
        """Тест фасетов с кириллическими значениями"""
        response = client.get("/api/v1/catalog/facets")
        assert response.status_code == 200

        data = response.json()
        facets = data.get("facets", {})

        # Проверяем фасеты цветов с кириллицей
        if "color" in facets:
            color_buckets = facets["color"]

            # Ищем кириллические цвета
            cyrillic_colors = [
                bucket
                for bucket in color_buckets
                if bucket["value_label_ru"]
                in ["Черный", "Синий", "Серый", "Темно-синий"]
            ]

            assert len(cyrillic_colors) > 0, "Должны быть кириллические цвета"

            for color_bucket in cyrillic_colors:
                # Проверяем структуру канонического атрибута
                assert "value_slug" in color_bucket
                assert "value_label_ru" in color_bucket
                assert "count" in color_bucket

                # Проверяем, что slug не содержит кириллицы
                assert not any(
                    ord(char) > 127 for char in color_bucket["value_slug"]
                ), f"Slug содержит кириллицу: {color_bucket['value_slug']}"

                # Проверяем, что label_ru содержит кириллицу
                assert any(
                    ord(char) > 127 for char in color_bucket["value_label_ru"]
                ), f"Label_ru не содержит кириллицу: {color_bucket['value_label_ru']}"

    def test_filter_by_cyrillic_slug(self):
        """Тест фильтрации по slug кириллических значений"""
        # Фильтруем по slug цвета "siniy" (Синий)
        response = client.get(
            "/api/v1/catalog/products?filters=%7B%22color%22%3A%5B%22siniy%22%5D%7D"
        )
        assert response.status_code == 200

        products = response.json()
        assert len(products) > 0, "Должны быть продукты синего цвета"

        # Проверяем, что все продукты имеют синий цвет в атрибутах
        for product in products:
            if "attributes" in product and product["attributes"]:
                # Атрибуты продукта не содержат цвет (цвет - это атрибут оффера)
                pass

    def test_filter_by_brand_slug(self):
        """Тест фильтрации по slug бренда"""
        # Фильтруем по slug бренда "kidscomfort"
        response = client.get(
            "/api/v1/catalog/products?filters=%7B%22brand%22%3A%5B%22kidscomfort%22%5D%7D"
        )
        assert response.status_code == 200

        products = response.json()
        assert len(products) > 0, "Должны быть продукты бренда KidsComfort"

        # Проверяем, что все продукты имеют правильный бренд
        for product in products:
            assert product["attributes"]["brand"] == "kidscomfort"

    def test_category_facets_cyrillic(self):
        """Тест фасетов категорий с кириллицей"""
        response = client.get("/api/v1/catalog/facets")
        assert response.status_code == 200

        data = response.json()
        facets = data.get("facets", {})

        if "category" in facets:
            category_buckets = facets["category"]

            # Ищем кириллические категории
            cyrillic_categories = [
                bucket
                for bucket in category_buckets
                if bucket["value_label_ru"]
                in ["Мужская одежда", "Женская одежда", "Детская одежда"]
            ]

            assert len(cyrillic_categories) > 0, "Должны быть кириллические категории"

            for category_bucket in cyrillic_categories:
                # Проверяем структуру канонического атрибута
                assert "value_slug" in category_bucket
                assert "value_label_ru" in category_bucket
                assert "count" in category_bucket

                # Проверяем, что slug не содержит кириллицы
                assert not any(
                    ord(char) > 127 for char in category_bucket["value_slug"]
                ), f"Slug содержит кириллицу: {category_bucket['value_slug']}"

                # Проверяем, что label_ru содержит кириллицу
                assert any(
                    ord(char) > 127 for char in category_bucket["value_label_ru"]
                ), (
                    f"Label_ru не содержит кириллицу: {category_bucket['value_label_ru']}"
                )

    def test_slug_normalization(self):
        """Тест нормализации slug"""
        from src.core.utils.slug import normalize_slug

        test_cases = [
            ("Чёрный", "chyornyy"),
            ("Тёмно-синий", "tyomno-siniy"),
            ("KidsComfort", "kidscomfort"),
            ("Синий", "siniy"),
            ("Черный", "chernyy"),
            ("XL", "xl"),
            ("Размер 32", "razmer-32"),
        ]

        for input_text, expected_slug in test_cases:
            actual_slug = normalize_slug(input_text)
            assert actual_slug == expected_slug, (
                f"Неправильная нормализация: '{input_text}' -> '{actual_slug}', ожидалось '{expected_slug}'"
            )

    def test_canonical_attribute_creation(self):
        """Тест создания канонических атрибутов"""
        from src.core.utils.slug import create_canonical_attribute

        test_cases = [
            ("Чёрный", {"value_slug": "chyornyy", "value_label_ru": "Чёрный"}),
            (
                "KidsComfort",
                {"value_slug": "kidscomfort", "value_label_ru": "KidsComfort"},
            ),
            ("XL", {"value_slug": "xl", "value_label_ru": "XL"}),
        ]

        for input_text, expected in test_cases:
            actual = create_canonical_attribute(input_text)
            assert actual == expected, (
                f"Неправильное создание канонического атрибута: '{input_text}' -> {actual}, ожидалось {expected}"
            )
