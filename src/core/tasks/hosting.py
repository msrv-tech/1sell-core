"""Collect durable notifications for the billing operator."""

from datetime import datetime, timezone

from ..celery_app import celery_app
from ..db import session_scope
from ..mw.tenant import integration_access_mode
from ..repositories.tenants import maintenance_tenants
from ..services.hosting import lock_hosting, record_notifications


@celery_app.task
def collect_hosting_notifications():
    if integration_access_mode() != "saas":
        return
    for tenant_id in maintenance_tenants():
        with session_scope(tenant_id=tenant_id) as session:
            lock_hosting(session, tenant_id)
            record_notifications(session, tenant_id, datetime.now(timezone.utc))
