from __future__ import annotations

import time
import logging
import asyncio
from typing import Optional, List, Dict, Any

import httpx

from .. import address_config as address_config_module


logger = logging.getLogger(__name__)


class AddressSuggestion:
    """Модель подсказки адреса из DaData"""

    def __init__(
        self,
        display: str,
        country: str,
        postal_code: Optional[str] = None,
        region: Optional[str] = None,
        city: Optional[str] = None,
        street: Optional[str] = None,
        house: Optional[str] = None,
        block: Optional[str] = None,
        apartment: Optional[str] = None,
        fias_id: Optional[str] = None,
        kladr_id: Optional[str] = None,
        geo_lat: Optional[float] = None,
        geo_lon: Optional[float] = None,
    ):
        self.display = display
        self.country = country
        self.postal_code = postal_code
        self.region = region
        self.city = city
        self.street = street
        self.house = house
        self.block = block
        self.apartment = apartment
        self.fias_id = fias_id
        self.kladr_id = kladr_id
        self.geo_lat = geo_lat
        self.geo_lon = geo_lon

    def to_dict(self) -> Dict[str, Any]:
        """Преобразует в словарь для JSON-ответа"""
        return {
            "display": self.display,
            "country": self.country,
            "postal_code": self.postal_code,
            "region": self.region,
            "city": self.city,
            "street": self.street,
            "house": self.house,
            "block": self.block,
            "apartment": self.apartment,
            "fias_id": self.fias_id,
            "kladr_id": self.kladr_id,
            "geo_lat": self.geo_lat,
            "geo_lon": self.geo_lon,
        }


class DaDataClient:
    """Клиент для работы с DaData API"""

    def __init__(self):
        config = address_config_module.address_config

        self.api_key = config.dadata_api_key
        self.secret = config.dadata_secret
        self.base_url = config.dadata_base_url
        self.timeout_ms = config.dadata_timeout_ms
        self.max_retries = config.dadata_max_retries
        self.min_query_length = config.min_query_length

        # Создаём HTTP-клиент с таймаутом
        timeout = httpx.Timeout(self.timeout_ms / 1000.0, connect=5.0)
        self.client = httpx.AsyncClient(timeout=timeout)

    def _map_dadata_response(self, dadata_item: Dict[str, Any], country: str) -> AddressSuggestion:
        """Маппит ответ DaData в AddressSuggestion"""
        data = dadata_item.get("data", {})
        value = dadata_item.get("value", "")

        # Извлекаем координаты
        geo_lat = None
        geo_lon = None
        if "geo_lat" in data and data["geo_lat"]:
            try:
                geo_lat = float(data["geo_lat"])
            except (ValueError, TypeError):
                pass
        if "geo_lon" in data and data["geo_lon"]:
            try:
                geo_lon = float(data["geo_lon"])
            except (ValueError, TypeError):
                pass

        return AddressSuggestion(
            display=value,
            country=country,
            postal_code=data.get("postal_code"),
            region=data.get("region_with_type"),
            city=data.get("city_with_type"),
            street=data.get("street_with_type"),
            house=data.get("house"),
            block=data.get("block"),
            apartment=data.get("flat"),
            fias_id=data.get("fias_id"),
            kladr_id=data.get("kladr_id"),
            geo_lat=geo_lat,
            geo_lon=geo_lon,
        )

    async def suggest_address(
        self,
        query: str,
        country: str = "RU",
        limit: int = 10,
    ) -> List[AddressSuggestion]:
        """
        Получает подсказки адресов из DaData

        Args:
            query: Строка запроса (минимум 2 символа)
            country: ISO-код страны (по умолчанию RU)
            limit: Максимальное количество результатов (1-20)

        Returns:
            Список подсказок адресов

        Raises:
            httpx.HTTPError: При ошибках HTTP-запроса
            ValueError: При некорректных параметрах
        """
        if not self.api_key or not self.secret:
            raise ValueError("DaData API ключи не настроены (DADATA_API_KEY, DADATA_SECRET)")

        if len(query) < self.min_query_length:
            raise ValueError(f"Минимальная длина запроса: {self.min_query_length} символов")

        if limit < 1 or limit > 20:
            raise ValueError("Лимит должен быть от 1 до 20")

        url = f"{self.base_url}/suggest/address"
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Token {self.api_key}",
            "X-Secret": self.secret,
        }
        payload = {
            "query": query,
            "count": limit,
        }

        # Добавляем фильтр по стране, если указана
        if country:
            # DaData ожидает ISO-код страны в поле country_iso_code
            # (строка country принимает полное название страны и не работает для "RU")
            payload["locations"] = [{"country_iso_code": country}]

        last_error: Optional[Exception] = None
        for attempt in range(self.max_retries + 1):
            try:
                start_time = time.perf_counter()
                response = await self.client.post(url, json=payload, headers=headers)
                duration_ms = int((time.perf_counter() - start_time) * 1000)

                response.raise_for_status()
                data = response.json()

                suggestions = data.get("suggestions", [])
                result = [self._map_dadata_response(item, country) for item in suggestions]

                logger.info(
                    "dadata_request_success",
                    extra={
                        "query_length": len(query),
                        "country": country,
                        "limit": limit,
                        "results_count": len(result),
                        "duration_ms": duration_ms,
                        "attempt": attempt + 1,
                    },
                )

                return result

            except httpx.HTTPStatusError as e:
                last_error = e
                status_code = e.response.status_code

                # Не повторяем запросы при 4xx ошибках (кроме 429)
                if status_code < 500 and status_code != 429:
                    logger.warning(
                        "dadata_request_client_error",
                        extra={
                            "status_code": status_code,
                            "query_length": len(query),
                            "attempt": attempt + 1,
                        },
                    )
                    raise

                # Для 5xx и 429 повторяем с экспоненциальной задержкой
                if attempt < self.max_retries:
                    wait_time = 2 ** attempt  # 1s, 2s, 4s...
                    logger.warning(
                        "dadata_request_retry",
                        extra={
                            "status_code": status_code,
                            "attempt": attempt + 1,
                            "wait_time": wait_time,
                            "query_length": len(query),
                        },
                    )
                    await asyncio.sleep(wait_time)
                else:
                    logger.error(
                        "dadata_request_failed",
                        extra={
                            "status_code": status_code,
                            "attempts": attempt + 1,
                            "query_length": len(query),
                        },
                    )
                    raise

            except httpx.RequestError as e:
                last_error = e
                if attempt < self.max_retries:
                    wait_time = 2 ** attempt
                    logger.warning(
                        "dadata_request_network_error",
                        extra={
                            "error": str(e),
                            "attempt": attempt + 1,
                            "wait_time": wait_time,
                        },
                    )
                    await asyncio.sleep(wait_time)
                else:
                    logger.error(
                        "dadata_request_network_failed",
                        extra={
                            "error": str(e),
                            "attempts": attempt + 1,
                        },
                    )
                    raise

        # Если все попытки исчерпаны
        if last_error:
            raise last_error

        return []

    async def close(self):
        """Закрывает HTTP-клиент"""
        await self.client.aclose()


# Глобальный экземпляр клиента (будет создан при первом использовании)
_dadata_client: Optional[DaDataClient] = None


def get_dadata_client() -> DaDataClient:
    """Получает глобальный экземпляр клиента DaData"""
    global _dadata_client
    if _dadata_client is None:
        _dadata_client = DaDataClient()
    return _dadata_client


async def close_dadata_client():
    """Закрывает глобальный клиент DaData"""
    global _dadata_client
    if _dadata_client:
        await _dadata_client.close()
        _dadata_client = None

