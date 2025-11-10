from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Mapping, Optional

from sqlalchemy import MetaData, Table, select, update
from sqlalchemy.orm import Session

from ..repositories.payments import PaymentsRepository
from .schemas import (
    NextAction,
    PaymentIntentCreateSchema,
    PaymentIntentSchema,
    PaymentStatus,
    PaymentRefundCreateSchema,
    PaymentRefundSchema,
)
from .connectors import get_connector


TERMINAL_STATUSES: set[PaymentStatus] = {"succeeded", "failed", "cancelled", "refunded"}
ORDER_STATUS_SUCCESS = "paid"
ORDER_STATUS_FAILED = "payment_failed"
ORDER_STATUS_REFUNDED = "refunded"


class PaymentService:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.repo = PaymentsRepository(session)
        md = MetaData()
        self._orders = Table("orders", md, autoload_with=session.bind)

    # -------------------------------------------------------------------------
    # Payment intents
    def create_intent(
        self,
        payload: PaymentIntentCreateSchema,
        *,
        provider: Optional[str] = None,
    ) -> PaymentIntentSchema:
        order_row = self._get_order(payload.order_id)
        if not order_row:
            raise ValueError("order_not_found")

        normalized_provider = (provider or payload.provider or "dev").lower()
        connector = get_connector(normalized_provider)

        payment_id = f"pi_{uuid.uuid4().hex[:18]}"
        amount = float(payload.amount)
        currency = payload.currency.upper()

        connector_result = connector.create_intent(
            payment_id=payment_id,
            order_id=payload.order_id,
            amount=amount,
            currency=currency,
            metadata=payload.metadata,
        )

        next_action_payload = connector_result.next_action or None
        provider_payload = connector_result.provider_payload or {}

        self.repo.create_intent(
            payment_id=payment_id,
            order_id=payload.order_id,
            amount=amount,
            currency=currency,
            provider=connector.name,
            status=connector_result.status,
            metadata=dict(payload.metadata),
            provider_payload=provider_payload,
            client_secret=connector_result.client_secret,
            provider_intent_id=connector_result.provider_intent_id,
            next_action=next_action_payload,
        )
        self.repo.add_event(
            payment_id, "intent.created", {"payload": payload.model_dump()}, None
        )

        if connector_result.status in TERMINAL_STATUSES:
            self._apply_order_status(payload.order_id, connector_result.status)

        created_row = self.repo.get_by_id(payment_id)
        if not created_row:
            raise RuntimeError("payment_intent_not_persisted")
        return self._build_intent_model(created_row)

    def get_intent(self, payment_id: str) -> PaymentIntentSchema:
        row = self.repo.get_by_id(payment_id)
        if not row:
            raise ValueError("payment_not_found")
        return self._build_intent_model(row)

    def cancel_intent(self, payment_id: str) -> PaymentIntentSchema:
        row = self.repo.get_by_id(payment_id)
        if not row:
            raise ValueError("payment_not_found")
        if row["status"] in TERMINAL_STATUSES:
            return self._build_intent_model(row)

        connector = get_connector(row["provider"])
        result = connector.cancel_intent(
            payment_id=payment_id, provider_intent_id=row.get("provider_intent_id")
        )

        merged_payload = dict(row.get("provider_payload") or {})
        if result.provider_payload:
            merged_payload.update(result.provider_payload)

        self.repo.update_intent(
            payment_id,
            status=result.status,
            provider_payload=merged_payload,
            next_action=None,
        )
        self.repo.add_event(
            payment_id,
            "intent.cancelled",
            {"provider_payload": result.provider_payload},
            None,
        )
        self._apply_order_status(row["order_id"], result.status)
        updated = self.repo.get_by_id(payment_id)
        if not updated:
            raise RuntimeError("payment_not_found_after_cancel")
        return self._build_intent_model(updated)

    # -------------------------------------------------------------------------
    # Refunds
    def create_refund(
        self,
        payload: PaymentRefundCreateSchema,
        *,
        provider: Optional[str] = None,
    ) -> PaymentRefundSchema:
        payment_row = self.repo.get_by_id(payload.payment_id)
        if not payment_row:
            raise ValueError("payment_not_found")

        normalized_provider = provider or payment_row["provider"]
        connector = get_connector(normalized_provider)

        amount = float(payload.amount)
        currency = payment_row["currency"]
        refund_id = f"pr_{uuid.uuid4().hex[:18]}"

        connector_result = connector.create_refund(
            payment_id=payload.payment_id,
            provider_intent_id=payment_row.get("provider_intent_id"),
            amount=amount,
            currency=currency,
        )

        payload_dict = connector_result.payload or {}
        self.repo.create_refund(
            refund_id=refund_id,
            payment_id=payload.payment_id,
            amount=amount,
            currency=currency,
            status=connector_result.status,
            payload=payload_dict,
            provider_refund_id=connector_result.provider_refund_id,
        )

        self.repo.add_event(
            payload.payment_id,
            "refund.created",
            {"refund_id": refund_id, "payload": payload_dict},
            None,
        )

        if connector_result.status == "succeeded":
            self.repo.update_intent(
                payload.payment_id,
                status="refunded",
                provider_payload=_merge_payloads(
                    payment_row.get("provider_payload"), {"refund_id": refund_id}
                ),
                next_action=None,
            )
            self._apply_order_status(payment_row["order_id"], "refunded")

        refund_row = self.repo.get_refund(refund_id)
        if not refund_row:
            raise RuntimeError("refund_not_persisted")
        return self._build_refund_model(refund_row)

    def get_refund(self, refund_id: str) -> PaymentRefundSchema:
        row = self.repo.get_refund(refund_id)
        if not row:
            raise ValueError("refund_not_found")
        return self._build_refund_model(row)

    # -------------------------------------------------------------------------
    # Webhooks
    def process_webhook(
        self,
        provider: str,
        *,
        raw_body: bytes,
        body: Mapping[str, Any],
        headers: Mapping[str, str],
    ) -> PaymentIntentSchema:
        connector = get_connector(provider)
        if not connector.verify_signature(body=raw_body, headers=headers):
            raise ValueError("invalid_signature")

        event = connector.parse_webhook(body=body, headers=headers)
        payment_row = None
        if event.provider_intent_id:
            payment_row = self.repo.get_by_provider_intent(
                connector.name, event.provider_intent_id
            )
        if not payment_row and "payment_id" in event.payload:
            payment_row = self.repo.get_by_id(str(event.payload["payment_id"]))

        if not payment_row:
            raise ValueError("payment_not_found")

        merged_payload = _merge_payloads(payment_row.get("provider_payload"), event.payload)
        next_action = payment_row.get("next_action")
        if event.status in TERMINAL_STATUSES:
            next_action = None

        self.repo.update_intent(
            payment_row["id"],
            status=event.status,
            provider_payload=merged_payload,
            next_action=next_action,
        )
        self.repo.add_event(
            payment_row["id"],
            event.event_type,
            event.payload,
            event.provider_event_id,
        )
        self._apply_order_status(payment_row["order_id"], event.status)

        updated = self.repo.get_by_id(payment_row["id"])
        if not updated:
            raise RuntimeError("payment_not_found_after_webhook")
        return self._build_intent_model(updated)

    # -------------------------------------------------------------------------
    # Helpers
    def _get_order(self, order_id: str) -> Optional[Dict[str, Any]]:
        row = (
            self.session.execute(
                select(self._orders).where(self._orders.c.id == order_id)
            )
            .mappings()
            .first()
        )
        return dict(row) if row else None

    def _apply_order_status(self, order_id: str, payment_status: PaymentStatus) -> None:
        new_status: Optional[str] = None
        if payment_status == "succeeded":
            new_status = ORDER_STATUS_SUCCESS
        elif payment_status in {"failed", "cancelled"}:
            new_status = ORDER_STATUS_FAILED
        elif payment_status == "refunded":
            new_status = ORDER_STATUS_REFUNDED

        if new_status is None:
            return

        self.session.execute(
            update(self._orders)
            .where(self._orders.c.id == order_id)
            .values(status=new_status, updated_at=datetime.now(timezone.utc))
        )

    def _build_intent_model(self, row: Dict[str, Any]) -> PaymentIntentSchema:
        next_action_payload = row.get("next_action")
        next_action = None
        if isinstance(next_action_payload, dict) and next_action_payload:
            next_action = NextAction(**next_action_payload)

        metadata = dict(row.get("metadata") or {})

        return PaymentIntentSchema(
            id=row["id"],
            order_id=row["order_id"],
            amount=row["amount"],
            currency=row["currency"],
            provider=row["provider"],
            provider_intent_id=row.get("provider_intent_id"),
            status=row["status"],
            metadata=metadata,
            next_action=next_action,
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def _build_refund_model(self, row: Dict[str, Any]) -> PaymentRefundSchema:
        return PaymentRefundSchema(
            id=row["id"],
            payment_id=row["payment_id"],
            amount=row["amount"],
            currency=row["currency"],
            status=row["status"],
            provider_refund_id=row.get("provider_refund_id"),
            payload=row.get("payload") or {},
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )


def _merge_payloads(
    original: Optional[Mapping[str, Any]], incoming: Optional[Mapping[str, Any]]
) -> Dict[str, Any]:
    result: Dict[str, Any] = {}
    if isinstance(original, Mapping):
        result.update(original)
    if isinstance(incoming, Mapping):
        result.update(incoming)
    return result

