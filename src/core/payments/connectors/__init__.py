from __future__ import annotations

from typing import Dict

from .base import PaymentConnector
from .dev import DevPaymentConnector, DEV_PROVIDER_NAME

_REGISTRY: Dict[str, PaymentConnector] = {
    DEV_PROVIDER_NAME: DevPaymentConnector(),
}


def get_connector(provider: str) -> PaymentConnector:
    normalized = provider.lower()
    if normalized not in _REGISTRY:
        raise KeyError(f"Unknown payment provider: {provider}")
    return _REGISTRY[normalized]


def register_connector(provider: str, connector: PaymentConnector) -> None:
    _REGISTRY[provider.lower()] = connector

