"""SaaS entitlements and resource usage, independent of customer payments."""

from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Literal

from sqlalchemy import text

from ..mw.tenant import integration_access_mode


class HostingPlan(str, Enum):
    FREE = "free"
    PRO = "pro"
    ENTERPRISE = "enterprise"


ORDER_LIMITS = {HostingPlan.FREE: 300, HostingPlan.PRO: 5000, HostingPlan.ENTERPRISE: None}
SKU_LIMITS = {HostingPlan.FREE: 3000, HostingPlan.PRO: 100_000, HostingPlan.ENTERPRISE: None}
HostingPeriodStatus = Literal["unpaid", "scheduled", "active", "expired"]



class HostingSkuLimitReached(ValueError):
    """The tenant cannot allocate another SKU under its current plan."""

def lock_hosting(session, tenant_id):
    # Serialize receipt activation, plan changes and new resource allocations.
    session.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"),
        {"key": f"hosting:{tenant_id}"},
    )


def utc_month(at):
    start = at.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    end = (start + timedelta(days=32)).replace(day=1)
    return start, end


def hosting_plan(session, tenant_id, at):
    if integration_access_mode() == "saas":
        period = session.execute(text("""
            SELECT id, plan, period_start, period_end FROM hosting_invoices
            WHERE tenant_id = :tenant AND paid_at IS NOT NULL AND period_start <= :at
            ORDER BY (period_end > :at) DESC, period_start DESC, paid_at DESC, id
            LIMIT 1
        """), {"tenant": tenant_id, "at": at}).mappings().one_or_none()
        if period is not None:
            if at < period["period_end"]:
                return HostingPlan(period["plan"]), period
            return HostingPlan.FREE, None

    assigned = session.scalar(
        text("SELECT plan FROM tenant_hosting_plans WHERE tenant_id = :tenant"), {"tenant": tenant_id},
    )
    return HostingPlan(assigned or "free"), None


def hosting_period_status(invoice, at: datetime) -> HostingPeriodStatus:
    if invoice["paid_at"] is None:
        return "unpaid"
    if at < invoice["period_start"]:
        return "scheduled"
    if at >= invoice["period_end"]:
        return "expired"
    return "active"


def order_usage(session, tenant_id, start, end):
    return session.execute(text("""
        SELECT count(*), count(*) FILTER (WHERE channel = 'agent')
        FROM orders
        WHERE tenant_id = :tenant AND created_at >= :start AND created_at < :end
    """), {"tenant": tenant_id, "start": start, "end": end}).one()


def sku_usage(session, tenant_id):
    return session.scalar(text("""
        SELECT count(*) FROM offers JOIN products ON products.id = offers.product_id
        WHERE products.tenant_id = :tenant
    """), {"tenant": tenant_id})


def order_slot_available(session, tenant_id, at):
    plan, _ = hosting_plan(session, tenant_id, at)
    limit = ORDER_LIMITS[plan]
    return limit is None or order_usage(session, tenant_id, *utc_month(at))[0] < limit


def sku_slot_available(session, tenant_id, product_id, sku):
    if integration_access_mode() != "saas":
        return True
    lock_hosting(session, tenant_id)
    plan, _ = hosting_plan(session, tenant_id, datetime.now(timezone.utc))
    limit = SKU_LIMITS[plan]
    if limit is None:
        return True
    exists = session.scalar(text("""
        SELECT EXISTS (
            SELECT 1 FROM offers WHERE product_id = :product_id AND sku = :sku
        )
    """), {"product_id": product_id, "sku": sku})
    return exists or sku_usage(session, tenant_id) < limit


def record_notifications(session, tenant_id, at):
    session.execute(text("""
        INSERT INTO hosting_notifications (tenant_id, kind, reference)
        SELECT tenant_id,
               CASE WHEN period_end <= :at THEN 'period_expired' ELSE 'period_ending' END,
               CAST(id AS text)
        FROM hosting_invoices
        WHERE tenant_id = :tenant AND paid_at IS NOT NULL AND period_start <= :at
          AND period_end <= :threshold
          AND NOT EXISTS (
              SELECT 1 FROM hosting_invoices AS renewal
              WHERE renewal.tenant_id = :tenant AND renewal.paid_at IS NOT NULL
                AND renewal.period_start = hosting_invoices.period_end
          )
        ON CONFLICT DO NOTHING
    """), {"tenant": tenant_id, "at": at, "threshold": at + timedelta(days=7)})

    plan, _ = hosting_plan(session, tenant_id, at)
    start, end = utc_month(at)
    order_limit, sku_limit = ORDER_LIMITS[plan], SKU_LIMITS[plan]
    notices = []
    if order_limit is not None and order_usage(session, tenant_id, start, end)[0] >= order_limit:
        notices.append("order_limit_reached")
    if sku_limit is not None and sku_usage(session, tenant_id) >= sku_limit:
        notices.append("sku_limit_reached")
    for kind in notices:
        session.execute(text("""
            INSERT INTO hosting_notifications (tenant_id, kind, reference)
            VALUES (:tenant, :kind, :reference) ON CONFLICT DO NOTHING
        """), {"tenant": tenant_id, "kind": kind, "reference": f"{start:%Y-%m}:{plan.value}"})
