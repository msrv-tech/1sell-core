"""Тесты для адресного автодополнения (PLAN-CORE-095)"""

import pytest
from unittest.mock import patch, MagicMock, AsyncMock

from fastapi.testclient import TestClient
import httpx

from src.core.app import create_app
from src.core.services.dadata_client import DaDataClient, AddressSuggestion
from src.core.address_config import AddressConfig, AddressProvider


client = TestClient(create_app())


class TestAddressConfig:
    """Тесты для AddressConfig"""

    def test_default_config(self, monkeypatch):
        """Тест конфигурации по умолчанию"""
        # Очищаем переменные окружения
        monkeypatch.delenv("ADDRESS_AUTOCOMPLETE_ENABLED", raising=False)
        monkeypatch.delenv("ADDRESS_AUTOCOMPLETE_PROVIDER", raising=False)
        monkeypatch.delenv("ADDRESS_DEFAULT_COUNTRY", raising=False)
        monkeypatch.delenv("DADATA_API_KEY", raising=False)
        monkeypatch.delenv("DADATA_SECRET", raising=False)

        # Пересоздаём конфигурацию - создаём новый экземпляр
        config = AddressConfig()

        assert config.enabled is True
        assert config.provider == AddressProvider.DADATA
        assert config.default_country == "RU"
        assert config.dadata_timeout_ms == 2000
        assert config.dadata_max_retries == 2
        assert config.min_query_length == 2
        assert config.max_qps_per_ip == 10.0
        assert config.cache_ttl_seconds == 60

    def test_custom_config(self, monkeypatch):
        """Тест кастомной конфигурации"""
        monkeypatch.setenv("ADDRESS_AUTOCOMPLETE_ENABLED", "false")
        monkeypatch.setenv("ADDRESS_AUTOCOMPLETE_PROVIDER", "dadata")
        monkeypatch.setenv("ADDRESS_DEFAULT_COUNTRY", "BY")
        monkeypatch.setenv("DADATA_API_KEY", "test_key")
        monkeypatch.setenv("DADATA_SECRET", "test_secret")
        monkeypatch.setenv("DADATA_TIMEOUT_MS", "5000")
        monkeypatch.setenv("DADATA_MAX_RETRIES", "3")
        monkeypatch.setenv("ADDRESS_MIN_QUERY_LENGTH", "3")
        monkeypatch.setenv("ADDRESS_MAX_QPS_PER_IP", "5.0")
        monkeypatch.setenv("ADDRESS_CACHE_TTL_SECONDS", "120")

        # Пересоздаём конфигурацию
        config = AddressConfig()

        assert config.enabled is False
        assert config.provider == AddressProvider.DADATA
        assert config.default_country == "BY"
        assert config.dadata_api_key == "test_key"
        assert config.dadata_secret == "test_secret"
        assert config.dadata_timeout_ms == 5000
        assert config.dadata_max_retries == 3
        assert config.min_query_length == 3
        assert config.max_qps_per_ip == 5.0
        assert config.cache_ttl_seconds == 120

    def test_is_enabled(self, monkeypatch):
        """Тест метода is_enabled()"""
        monkeypatch.setenv("ADDRESS_AUTOCOMPLETE_ENABLED", "true")
        config = AddressConfig()
        assert config.is_enabled() is True

        monkeypatch.setenv("ADDRESS_AUTOCOMPLETE_ENABLED", "false")
        config = AddressConfig()
        assert config.is_enabled() is False

    def test_is_dadata_provider(self, monkeypatch):
        """Тест метода is_dadata_provider()"""
        monkeypatch.setenv("ADDRESS_AUTOCOMPLETE_PROVIDER", "dadata")
        config = AddressConfig()
        assert config.is_dadata_provider() is True


class TestDaDataClientMapping:
    """Unit тесты для маппинга ответов DaData"""

    def test_map_dadata_response_full(self):
        """Тест маппинга полного ответа DaData"""
        dadata_item = {
            "value": "г Москва, ул Ленина, д 1",
            "data": {
                "postal_code": "123456",
                "region_with_type": "Москва",
                "city_with_type": "г Москва",
                "street_with_type": "ул Ленина",
                "house": "1",
                "block": "2",
                "flat": "10",
                "fias_id": "fias-123",
                "kladr_id": "kladr-456",
                "geo_lat": "55.7558",
                "geo_lon": "37.6173",
            },
        }

        client = DaDataClient()
        result = client._map_dadata_response(dadata_item, "RU")

        assert result.display == "г Москва, ул Ленина, д 1"
        assert result.country == "RU"
        assert result.postal_code == "123456"
        assert result.region == "Москва"
        assert result.city == "г Москва"
        assert result.street == "ул Ленина"
        assert result.house == "1"
        assert result.block == "2"
        assert result.apartment == "10"
        assert result.fias_id == "fias-123"
        assert result.kladr_id == "kladr-456"
        assert result.geo_lat == 55.7558
        assert result.geo_lon == 37.6173

    def test_map_dadata_response_minimal(self):
        """Тест маппинга минимального ответа DaData"""
        dadata_item = {
            "value": "Москва",
            "data": {},
        }

        client = DaDataClient()
        result = client._map_dadata_response(dadata_item, "RU")

        assert result.display == "Москва"
        assert result.country == "RU"
        assert result.postal_code is None
        assert result.region is None
        assert result.city is None
        assert result.geo_lat is None
        assert result.geo_lon is None

    def test_map_dadata_response_coordinates(self):
        """Тест маппинга координат"""
        client = DaDataClient()

        # Валидные координаты
        dadata_item = {
            "value": "Москва",
            "data": {"geo_lat": "55.7558", "geo_lon": "37.6173"},
        }
        result = client._map_dadata_response(dadata_item, "RU")
        assert result.geo_lat == 55.7558
        assert result.geo_lon == 37.6173

        # Невалидные координаты
        dadata_item = {
            "value": "Москва",
            "data": {"geo_lat": "invalid", "geo_lon": "invalid"},
        }
        result = client._map_dadata_response(dadata_item, "RU")
        assert result.geo_lat is None
        assert result.geo_lon is None

    def test_address_suggestion_to_dict(self):
        """Тест преобразования AddressSuggestion в словарь"""
        suggestion = AddressSuggestion(
            display="Москва",
            country="RU",
            postal_code="123456",
            region="Москва",
            city="г Москва",
            geo_lat=55.7558,
            geo_lon=37.6173,
        )

        result = suggestion.to_dict()

        assert result["display"] == "Москва"
        assert result["country"] == "RU"
        assert result["postal_code"] == "123456"
        assert result["region"] == "Москва"
        assert result["city"] == "г Москва"
        assert result["geo_lat"] == 55.7558
        assert result["geo_lon"] == 37.6173


@pytest.mark.asyncio
class TestDaDataClient:
    """Unit тесты для DaDataClient"""

    async def test_suggest_address_success(self, monkeypatch):
        """Тест успешного запроса к DaData"""
        monkeypatch.setenv("DADATA_API_KEY", "test_key")
        monkeypatch.setenv("DADATA_SECRET", "test_secret")
        monkeypatch.setenv("DADATA_BASE_URL", "https://suggestions.dadata.ru/suggestions/api/4_1/rs")

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "suggestions": [
                {
                    "value": "г Москва, ул Ленина, д 1",
                    "data": {
                        "postal_code": "123456",
                        "region_with_type": "Москва",
                        "city_with_type": "г Москва",
                        "geo_lat": "55.7558",
                        "geo_lon": "37.6173",
                    },
                }
            ]
        }
        mock_response.raise_for_status = MagicMock()

        client = DaDataClient()
        with patch.object(client.client, "post", new=AsyncMock(return_value=mock_response)):
            result = await client.suggest_address("Москва", "RU", 10)

            assert len(result) == 1
            assert result[0].display == "г Москва, ул Ленина, д 1"
            assert result[0].country == "RU"
            assert result[0].postal_code == "123456"

    async def test_suggest_address_validation_error(self, monkeypatch):
        """Тест ошибки валидации"""
        monkeypatch.setenv("DADATA_API_KEY", "test_key")
        monkeypatch.setenv("DADATA_SECRET", "test_secret")
        monkeypatch.setenv("ADDRESS_MIN_QUERY_LENGTH", "2")

        client = DaDataClient()

        with pytest.raises(ValueError, match="Минимальная длина запроса"):
            await client.suggest_address("М", "RU", 10)

        with pytest.raises(ValueError, match="Лимит должен быть от 1 до 20"):
            await client.suggest_address("Москва", "RU", 0)

        with pytest.raises(ValueError, match="Лимит должен быть от 1 до 20"):
            await client.suggest_address("Москва", "RU", 21)

    async def test_suggest_address_missing_credentials(self, monkeypatch):
        """Тест ошибки отсутствия ключей"""
        monkeypatch.delenv("DADATA_API_KEY", raising=False)
        monkeypatch.delenv("DADATA_SECRET", raising=False)

        client = DaDataClient()
        client.api_key = ""
        client.secret = ""

        with pytest.raises(ValueError, match="DaData API ключи не настроены"):
            await client.suggest_address("Москва", "RU", 10)

    async def test_suggest_address_retry_on_500(self, monkeypatch):
        """Тест ретрая при ошибке 500"""
        monkeypatch.setenv("DADATA_API_KEY", "test_key")
        monkeypatch.setenv("DADATA_SECRET", "test_secret")
        monkeypatch.setenv("DADATA_MAX_RETRIES", "2")

        client = DaDataClient()

        # Первый запрос возвращает 500, второй успешный
        mock_response_500 = MagicMock()
        mock_response_500.status_code = 500
        mock_response_500.raise_for_status.side_effect = httpx.HTTPStatusError(
            "Server Error", request=MagicMock(), response=mock_response_500
        )

        mock_response_200 = MagicMock()
        mock_response_200.status_code = 200
        mock_response_200.json.return_value = {"suggestions": []}
        mock_response_200.raise_for_status = MagicMock()

        with patch.object(client.client, "post", new=AsyncMock(side_effect=[mock_response_500, mock_response_200])):
            with patch("asyncio.sleep", new=AsyncMock()) as mock_sleep:
                result = await client.suggest_address("Москва", "RU", 10)

                assert result == []
                # Проверяем, что был ретрай
                assert mock_sleep.call_count == 1


class TestAddressConfigEndpoint:
    """Тесты для эндпоинта GET /meta/address-config"""

    def test_address_config_default(self, monkeypatch):
        """Тест получения конфигурации по умолчанию"""
        monkeypatch.delenv("ADDRESS_AUTOCOMPLETE_ENABLED", raising=False)
        monkeypatch.delenv("ADDRESS_AUTOCOMPLETE_PROVIDER", raising=False)
        monkeypatch.delenv("ADDRESS_DEFAULT_COUNTRY", raising=False)

        # Патчим глобальный объект конфигурации
        from src.core import address_config
        original_config = address_config.address_config
        address_config.address_config = AddressConfig()

        try:
            response = client.get("/api/v1/meta/address-config")

            assert response.status_code == 200
            data = response.json()

            assert data["enabled"] is True
            assert data["provider"] == "dadata"
            assert data["country"] == "RU"
        finally:
            # Восстанавливаем оригинальную конфигурацию
            address_config.address_config = original_config

    def test_address_config_custom(self, monkeypatch):
        """Тест получения кастомной конфигурации"""
        monkeypatch.setenv("ADDRESS_AUTOCOMPLETE_ENABLED", "false")
        monkeypatch.setenv("ADDRESS_AUTOCOMPLETE_PROVIDER", "dadata")
        monkeypatch.setenv("ADDRESS_DEFAULT_COUNTRY", "BY")

        # Патчим глобальный объект конфигурации
        from src.core import address_config
        original_config = address_config.address_config
        address_config.address_config = AddressConfig()

        try:
            response = client.get("/api/v1/meta/address-config")

            assert response.status_code == 200
            data = response.json()

            assert data["enabled"] is False
            assert data["provider"] == "dadata"
            assert data["country"] == "BY"
        finally:
            # Восстанавливаем оригинальную конфигурацию
            address_config.address_config = original_config

    def test_address_config_cache_headers(self, monkeypatch):
        """Тест кэш-заголовков"""
        monkeypatch.delenv("ADDRESS_AUTOCOMPLETE_ENABLED", raising=False)
        monkeypatch.delenv("ADDRESS_AUTOCOMPLETE_PROVIDER", raising=False)
        monkeypatch.delenv("ADDRESS_DEFAULT_COUNTRY", raising=False)

        response = client.get("/api/v1/meta/address-config")

        assert response.status_code == 200
        assert "Cache-Control" in response.headers
        assert response.headers["Cache-Control"] == "public, max-age=60"
        assert "ETag" in response.headers


class TestAddressSuggestEndpoint:
    """Тесты для эндпоинта GET /utils/address/suggest"""

    def test_suggest_address_success(self, monkeypatch):
        """Тест успешного запроса подсказок адресов"""
        monkeypatch.setenv("ADDRESS_AUTOCOMPLETE_ENABLED", "true")
        monkeypatch.setenv("DADATA_API_KEY", "test_key")
        monkeypatch.setenv("DADATA_SECRET", "test_secret")
        monkeypatch.setenv("DADATA_BASE_URL", "https://suggestions.dadata.ru/suggestions/api/4_1/rs")

        # Патчим глобальный объект конфигурации
        from src.core import address_config
        original_config = address_config.address_config
        address_config.address_config = AddressConfig()

        try:
            with patch("src.core.services.dadata_client.get_dadata_client") as mock_get_client:
                mock_client = MagicMock()
                mock_suggestion = AddressSuggestion(
                    display="г Москва, ул Ленина, д 1",
                    country="RU",
                    postal_code="123456",
                    region="Москва",
                    city="г Москва",
                    street="ул Ленина",
                    house="1",
                    geo_lat=55.7558,
                    geo_lon=37.6173,
                )
                mock_client.suggest_address = AsyncMock(return_value=[mock_suggestion])
                mock_get_client.return_value = mock_client

                response = client.get("/api/v1/utils/address/suggest?q=Москва&country=RU&limit=10")

                assert response.status_code == 200
                data = response.json()
                assert len(data) == 1
                assert data[0]["display"] == "г Москва, ул Ленина, д 1"
                assert data[0]["country"] == "RU"
                assert data[0]["postal_code"] == "123456"
        finally:
            address_config.address_config = original_config

    def test_suggest_address_disabled(self, monkeypatch):
        """Тест отключённого автодополнения"""
        monkeypatch.setenv("ADDRESS_AUTOCOMPLETE_ENABLED", "false")

        # Патчим глобальный объект конфигурации
        from src.core import address_config
        original_config = address_config.address_config
        address_config.address_config = AddressConfig()

        try:
            response = client.get("/api/v1/utils/address/suggest?q=Москва")

            assert response.status_code == 503
            assert "address_autocomplete_disabled" in response.json()["detail"]
        finally:
            address_config.address_config = original_config

    def test_suggest_address_query_too_short(self, monkeypatch):
        """Тест слишком короткого запроса"""
        monkeypatch.setenv("ADDRESS_AUTOCOMPLETE_ENABLED", "true")
        monkeypatch.setenv("ADDRESS_MIN_QUERY_LENGTH", "3")

        # Патчим глобальный объект конфигурации
        from src.core import address_config
        original_config = address_config.address_config
        address_config.address_config = AddressConfig()

        try:
            response = client.get("/api/v1/utils/address/suggest?q=Мо")

            assert response.status_code == 400
            assert "query_too_short" in response.json()["detail"]
        finally:
            address_config.address_config = original_config

    def test_suggest_address_rate_limit(self, monkeypatch):
        """Тест rate limiting"""
        monkeypatch.setenv("ADDRESS_AUTOCOMPLETE_ENABLED", "true")
        monkeypatch.setenv("ADDRESS_MAX_QPS_PER_IP", "1.0")
        monkeypatch.setenv("DADATA_API_KEY", "test_key")
        monkeypatch.setenv("DADATA_SECRET", "test_secret")

        # Патчим глобальный объект конфигурации
        from src.core import address_config
        original_config = address_config.address_config
        address_config.address_config = AddressConfig()

        # Очищаем кэш rate limiters
        from src.core.api.address import _address_rate_limiters

        _address_rate_limiters.clear()

        try:
            with patch("src.core.services.dadata_client.get_dadata_client") as mock_get_client:
                mock_client = MagicMock()
                mock_client.suggest_address = AsyncMock(return_value=[])
                mock_get_client.return_value = mock_client

                # Первый запрос должен пройти
                response1 = client.get("/api/v1/utils/address/suggest?q=Москва")
                assert response1.status_code == 200

                # Второй запрос должен быть заблокирован (rate limit)
                response2 = client.get("/api/v1/utils/address/suggest?q=Санкт")
                assert response2.status_code == 429
        finally:
            address_config.address_config = original_config

    def test_suggest_address_rate_limit_headers(self, monkeypatch):
        """Тест заголовков rate limit"""
        monkeypatch.setenv("ADDRESS_AUTOCOMPLETE_ENABLED", "true")
        monkeypatch.setenv("DADATA_API_KEY", "test_key")
        monkeypatch.setenv("DADATA_SECRET", "test_secret")
        monkeypatch.setenv("ADDRESS_MAX_QPS_PER_IP", "10.0")

        # Патчим глобальный объект конфигурации
        from src.core import address_config
        original_config = address_config.address_config
        address_config.address_config = AddressConfig()

        from src.core.api.address import _address_rate_limiters

        _address_rate_limiters.clear()

        try:
            with patch("src.core.services.dadata_client.get_dadata_client") as mock_get_client:
                mock_client = MagicMock()
                mock_client.suggest_address = AsyncMock(return_value=[])
                mock_get_client.return_value = mock_client

                response = client.get("/api/v1/utils/address/suggest?q=Москва")

                assert response.status_code == 200
                assert "RateLimit-Limit" in response.headers
                assert "RateLimit-Remaining" in response.headers
                assert "RateLimit-Reset" in response.headers
        finally:
            address_config.address_config = original_config

    def test_suggest_address_cache(self, monkeypatch):
        """Тест кэширования"""
        monkeypatch.setenv("ADDRESS_AUTOCOMPLETE_ENABLED", "true")
        monkeypatch.setenv("DADATA_API_KEY", "test_key")
        monkeypatch.setenv("DADATA_SECRET", "test_secret")

        # Патчим глобальный объект конфигурации
        from src.core import address_config
        original_config = address_config.address_config
        address_config.address_config = AddressConfig()

        from src.core.api.address import _address_cache

        _address_cache.clear()

        try:
            with patch("src.core.services.dadata_client.get_dadata_client") as mock_get_client:
                mock_client = MagicMock()
                mock_suggestion = AddressSuggestion(display="Москва", country="RU")
                mock_client.suggest_address = AsyncMock(return_value=[mock_suggestion])
                mock_get_client.return_value = mock_client

                # Первый запрос - должен идти в DaData
                response1 = client.get("/api/v1/utils/address/suggest?q=Москва&country=RU")
                assert response1.status_code == 200
                assert mock_client.suggest_address.call_count == 1

                # Второй запрос - должен быть из кэша
                response2 = client.get("/api/v1/utils/address/suggest?q=Москва&country=RU")
                assert response2.status_code == 200
                # DaData не должен вызываться повторно (call_count остаётся 1)
                assert mock_client.suggest_address.call_count == 1
        finally:
            address_config.address_config = original_config

    def test_suggest_address_validation(self, monkeypatch):
        """Тест валидации параметров"""
        monkeypatch.setenv("ADDRESS_AUTOCOMPLETE_ENABLED", "true")

        # Отсутствует обязательный параметр q
        response = client.get("/api/v1/utils/address/suggest")
        assert response.status_code == 422

        # q слишком длинный
        long_query = "a" * 257
        response = client.get(f"/api/v1/utils/address/suggest?q={long_query}")
        assert response.status_code == 422

        # limit вне диапазона
        response = client.get("/api/v1/utils/address/suggest?q=Москва&limit=0")
        assert response.status_code == 422

        response = client.get("/api/v1/utils/address/suggest?q=Москва&limit=21")
        assert response.status_code == 422

