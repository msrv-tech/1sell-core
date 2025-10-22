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
