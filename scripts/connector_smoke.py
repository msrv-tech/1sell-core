"""Run the mock connector against a Core with a synthetic tenant."""

import argparse
import json
import os
from hashlib import sha256

from connector_client import ConnectorClient


def run_mock(connector, tenant, run_id, secret):
    marker = sha256(json.dumps([tenant, run_id]).encode()).hexdigest()[:32]
    product, offer, order = (f"mock-{kind}-{marker}" for kind in ("product", "offer", "order"))
    batches = {
        "products": {"id": product, "external_id": product, "title": "Тестовый товар коннектора"},
        "offers": {"id": offer, "product_id": product, "sku": offer},
        "prices": {"offer_id": offer, "price_type": "regular", "amount": 1490.5, "currency": "RUB"},
        "stocks": {"offer_id": offer, "warehouse_id": "main", "qty": 3},
    }
    for batch, item in batches.items():
        connector.publish(batch, [item], key=f"{marker}:{batch}")
    visible = connector.product_offers(product)
    if len(visible) != 1 or visible[0]["id"] != offer or not visible[0]["in_stock"]:
        raise RuntimeError("The published offer is missing from this storefront")

    body = {"id": order, "channel": "mock", "items": [{"offer_id": offer, "qty": 1}]}
    imported = connector.import_order(body, key=f"{marker}:order")
    repeated = connector.import_order(body, key=f"{marker}:order")
    if imported["id"] != order or imported["total"] != 1490.5 or repeated != imported:
        raise RuntimeError("The order import did not replay the same result")
    connector.update_statuses([{"id": order, "status": "shipped"}])
    accepted = {"order_id": order, "status": "shipped"}
    for _ in range(2):
        if connector.send_webhook("orders.status_changed", accepted, secret=secret, key=f"{marker}:event") != {"ok": True}:
            raise RuntimeError("Core did not acknowledge the order status event")

    cursor = None
    while True:
        page, cursor = connector.export_orders(cursor=cursor)
        if any(record["id"] == order and record["status"] == "shipped" for record in page):
            return {"product_id": product, "offer_id": offer, "order_id": order, "status": "shipped"}
        if cursor is None:
            raise RuntimeError("The exported orders do not include the imported order")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--core", default="http://127.0.0.1:18080")
    parser.add_argument("--tenant", required=True, help="Synthetic tenant ID used to derive import IDs")
    parser.add_argument("--store-host", help="Verified storefront Host when using an internal Core URL")
    parser.add_argument("--run-id", required=True, help="Reuse this ID to retry the same import")
    args = parser.parse_args()
    api_key = os.getenv("CONNECTOR_CORE_KEY")
    secret = os.getenv("CONNECTOR_WEBHOOK_SECRET")
    if not api_key or not secret:
        parser.error("Set CONNECTOR_CORE_KEY and CONNECTOR_WEBHOOK_SECRET in the environment")
    with ConnectorClient(args.core, api_key, store_host=args.store_host) as connector:
        print(json.dumps(run_mock(connector, args.tenant, args.run_id, secret), ensure_ascii=False))


if __name__ == "__main__":
    main()
