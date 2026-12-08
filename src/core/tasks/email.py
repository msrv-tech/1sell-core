"""Send each store's pending outbox messages."""

from __future__ import annotations

import os

from ..celery_app import celery_app
from ..db import session_scope
from ..repositories.email_outbox import EmailOutboxRepository, email_expired
from ..repositories.tenants import maintenance_tenants
from ..services.email_sender import EmailSender


def _send_pending(limit: int, priority: int | None = None) -> dict:
    try:
        sender = EmailSender()
        if not sender.smtp_host or not sender.smtp_username:
            return {"status": "error", "error": "SMTP credentials not configured", "sent": 0, "failed": 0}

        sent = 0
        failed = 0
        errors = []
        for tenant_id in maintenance_tenants():
            with session_scope(tenant_id=tenant_id) as session:
                outbox = EmailOutboxRepository(session)
                for message in outbox.get_pending(limit=limit, priority=priority, lock=True):
                    if email_expired(message):
                        continue
                    try:
                        delivered = sender.send_email(
                            to_email=message["to_email"], subject=message["subject"], body=message["body"],
                        )
                    except Exception:
                        delivered = False
                    if delivered:
                        outbox.mark_as_sent(message["id"])
                        sent += 1
                    else:
                        failed += 1
                        errors.append(f"Failed to send email {message['id']}")
        return {"status": "success", "processed": sent + failed, "sent": sent, "failed": failed, "errors": errors[:10]}
    except Exception as exc:
        return {"status": "error", "error": str(exc), "sent": 0, "failed": 0}


@celery_app.task(name="src.core.tasks.email.send_high_priority_emails")
def send_high_priority_emails() -> dict:
    return _send_pending(int(os.getenv("EMAIL_HIGH_PRIORITY_BATCH_SIZE", "20")), priority=1)


@celery_app.task(name="src.core.tasks.email.send_pending_emails")
def send_pending_emails() -> dict:
    return _send_pending(int(os.getenv("EMAIL_BATCH_SIZE", "50")))
