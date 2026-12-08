"""Claim and finish one queued synthetic pull_orders job."""

import argparse
import json
import os
from uuid import uuid4

import httpx

from connector_client import ConnectorClient
from connector_smoke import run_mock


def run_one_worker(queue, integration, tenant, webhook_secret):
    integration.require_tenant(tenant)
    for candidate in queue.pending_jobs("pull_orders", tenant=tenant, channel="mock"):
        try:
            lease = queue.claim_job(candidate, claim_id=uuid4())
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code == 409:
                continue
            raise

        try:
            # The same job uses the same catalog, order and event IDs across all attempts.
            report = run_mock(integration, tenant, lease["id"], webhook_secret)
        except httpx.TransportError:
            return queue.finish_job(lease, "retry", data={"code": "core_unavailable"})
        except httpx.HTTPStatusError as exc:
            code = exc.response.status_code
            outcome = "retry" if code in {429, 502, 503, 504} else "failed"
            return queue.finish_job(lease, outcome, data={"code": "integration_http_error", "status": code})
        except (RuntimeError, ValueError):
            return queue.finish_job(lease, "failed", data={"code": "integration_sync_rejected"})
        return queue.finish_job(lease, "succeeded", data=report)
    return {"status": "idle"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--core", default="http://127.0.0.1:18080")
    parser.add_argument("--tenant", required=True)
    parser.add_argument("--store-host")
    args = parser.parse_args()
    job_key = os.getenv("CONNECTOR_JOB_KEY")
    integration_key = os.getenv("CONNECTOR_CORE_KEY")
    webhook_secret = os.getenv("CONNECTOR_WEBHOOK_SECRET")
    if not job_key or not integration_key or not webhook_secret:
        parser.error("Set CONNECTOR_JOB_KEY, CONNECTOR_CORE_KEY and CONNECTOR_WEBHOOK_SECRET")
    with (ConnectorClient(args.core, job_key) as queue,
          ConnectorClient(args.core, integration_key, store_host=args.store_host) as integration):
        print(json.dumps(run_one_worker(queue, integration, args.tenant, webhook_secret)))


if __name__ == "__main__":
    main()
