from __future__ import annotations

import os
from enum import Enum


class AddressProvider(str, Enum):
    DADATA = "dadata"


class AddressConfig:
    """Конфигурация автодополнения адресов"""

    def __init__(self):
        # Включено ли автодополнение адресов
        enabled_str = os.getenv("ADDRESS_AUTOCOMPLETE_ENABLED", "true")
        self.enabled = enabled_str.lower() in ("true", "1", "yes")

        # Провайдер (по умолчанию dadata)
        provider_str = os.getenv("ADDRESS_AUTOCOMPLETE_PROVIDER", "dadata")
        try:
            self.provider = AddressProvider(provider_str.lower())
        except ValueError:
            raise ValueError(f"Неизвестный ADDRESS_AUTOCOMPLETE_PROVIDER: {provider_str}. Доступные: dadata")

        # Страна по умолчанию
        self.default_country = os.getenv("ADDRESS_DEFAULT_COUNTRY", "RU")

        # Секреты DaData
        self.dadata_api_key = os.getenv("DADATA_API_KEY", "")
        self.dadata_secret = os.getenv("DADATA_SECRET", "")

        # Настройки таймаутов и ретраев
        self.dadata_timeout_ms = int(os.getenv("DADATA_TIMEOUT_MS", "2000"))  # 2 секунды по умолчанию
        self.dadata_base_url = os.getenv("DADATA_BASE_URL", "https://suggestions.dadata.ru/suggestions/api/4_1/rs")

        # Настройки ретраев
        self.dadata_max_retries = int(os.getenv("DADATA_MAX_RETRIES", "2"))

        # Защита от abuse
        self.min_query_length = int(os.getenv("ADDRESS_MIN_QUERY_LENGTH", "2"))
        self.max_qps_per_ip = float(os.getenv("ADDRESS_MAX_QPS_PER_IP", "10.0"))

        # Кэширование
        self.cache_ttl_seconds = int(os.getenv("ADDRESS_CACHE_TTL_SECONDS", "60"))

    def is_enabled(self) -> bool:
        """Проверяет, включено ли автодополнение"""
        return self.enabled

    def is_dadata_provider(self) -> bool:
        """Проверяет, используется ли DaData"""
        return self.provider == AddressProvider.DADATA


# Глобальный экземпляр конфигурации
address_config = AddressConfig()

