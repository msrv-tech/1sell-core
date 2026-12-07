from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Any, Dict, Mapping, Optional

from ..schemas import PaymentStatus
from .base import (
    ConnectorCancelResult,
    ConnectorIntentResult,
    ConnectorRefundResult,
    PaymentConnector,
    WebhookEvent,
)


DEV_PROVIDER_NAME = "dev"


class DevPaymentConnector(PaymentConnector):
    """Simple development connector that simulates redirect-based payments."""

    name = DEV_PROVIDER_NAME

    def __init__(self, base_redirect_url: Optional[str] = None) -> None:
        # base redirect URL can be overridden for integration tests/frontends
        self.base_redirect_url = (
            base_redirect_url.rstrip("/") if base_redirect_url else "https://dev-payments.local"
        )

    def create_intent(
        self,
        *,
        payment_id: str,
        order_id: str,
        amount: Decimal | float,
        currency: str,
        metadata: Dict[str, Any],
    ) -> ConnectorIntentResult:
        provider_intent_id = f"dev-intent-{payment_id}"
        redirect_url = (
            f"{self.base_redirect_url}/checkout?payment_id={payment_id}"
            "&result=succeeded&provider=dev"
        )
        provider_payload = {
            "order_id": order_id,
            "amount": amount,
            "currency": currency,
            "metadata": metadata,
        }

        return ConnectorIntentResult(
            status="requires_action",
            provider_intent_id=provider_intent_id,
            next_action={
                "type": "redirect",
                "redirect_url": redirect_url,
                "client_secret": None,
            },
            provider_payload=provider_payload,
        )

    def cancel_intent(
        self,
        *,
        payment_id: str,
        provider_intent_id: Optional[str],
    ) -> ConnectorCancelResult:
        return ConnectorCancelResult(
            status="cancelled",
            provider_payload={"provider_intent_id": provider_intent_id, "payment_id": payment_id},
        )

    def create_refund(
        self,
        *,
        payment_id: str,
        provider_intent_id: Optional[str],
        amount: float,
        currency: str,
    ) -> ConnectorRefundResult:
        provider_refund_id = f"dev-refund-{uuid.uuid4().hex[:12]}"
        payload = {
            "payment_id": payment_id,
            "amount": amount,
            "currency": currency,
        }
        return ConnectorRefundResult(
            status="succeeded",
            provider_refund_id=provider_refund_id,
            payload=payload,
        )

    def parse_webhook(
        self,
        *,
        body: Mapping[str, Any],
        headers: Mapping[str, str],
    ) -> WebhookEvent:
        provider_intent_id = str(body.get("provider_intent_id") or "")
        payment_id = str(body.get("payment_id") or "")
        status: PaymentStatus = "pending"
        raw_status = str(body.get("status") or "").lower()
        if raw_status in ("succeeded", "success", "paid"):
            status = "succeeded"
        elif raw_status in ("requires_action", "action_required"):
            status = "requires_action"
        elif raw_status in ("failed", "error"):
            status = "failed"
        elif raw_status in ("cancelled", "canceled"):
            status = "cancelled"
        elif raw_status == "refunded":
            status = "refunded"
        else:
            status = "pending"

        event_type = str(body.get("event_type") or "payment.updated")
        provider_event_id = body.get("event_id")

        payload = dict(body)
        payload["parsed_payment_id"] = payment_id

        return WebhookEvent(
            provider=self.name,
            provider_intent_id=provider_intent_id,
            status=status,
            event_type=event_type,
            payload=payload,
            provider_event_id=provider_event_id,
        )

    def verify_signature(self, *, body: bytes, headers: Mapping[str, str]) -> bool:
        # Development connector trusts all webhooks
        return True

