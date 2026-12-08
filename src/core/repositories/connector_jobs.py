"""PostgreSQL storage for a connector's job queue."""

from uuid import uuid4

from sqlalchemy import bindparam, text
from sqlalchemy.dialects.postgresql import JSONB


SCOPE = "tenant_id = :tenant AND channel = :channel"
EXPIRED = "status = 'running' AND lease_end <= clock_timestamp()"


class ConnectorJobsRepository:
    def __init__(self, session, tenant: str, channel: str):
        self.session = session
        self.scope = {"tenant": tenant, "channel": channel}

    def enqueue(self, request_key, job_type, payload, max_attempts):
        row = self.session.execute(text("""
            INSERT INTO connector_jobs (id, tenant_id, channel, request_key, job_type, payload, max_attempts)
            VALUES (:id, :tenant, :channel, :key, :type, :payload, :maximum)
            ON CONFLICT (tenant_id, channel, request_key) DO NOTHING
            RETURNING *
        """).bindparams(bindparam("payload", type_=JSONB)), {
            **self.scope, "id": uuid4(), "key": request_key, "type": job_type, "payload": payload,
            "maximum": max_attempts,
        }).mappings().one_or_none()
        if row is not None:
            return row, True
        previous = self.session.execute(text(f"""
            SELECT * FROM connector_jobs WHERE {SCOPE} AND request_key = :key
        """), {**self.scope, "key": request_key}).mappings().one()
        return previous, False

    def pending(self, job_type, limit):
        type_filter = "AND job_type = :type" if job_type is not None else ""
        return self.session.execute(text(f"""
            SELECT * FROM connector_jobs
            WHERE {SCOPE} AND attempt < max_attempts AND ((status = 'pending' AND not_before <= clock_timestamp())
                OR ({EXPIRED})) {type_filter}
            ORDER BY CASE WHEN status = 'running' THEN lease_end ELSE not_before END, id
            LIMIT :limit
        """), {**self.scope, "type": job_type, "limit": limit}).mappings().all()

    def lock_job(self, job_id):
        return self.session.execute(text(f"""
            SELECT * FROM connector_jobs WHERE {SCOPE} AND id = :id FOR UPDATE
        """), {**self.scope, "id": job_id}).mappings().one_or_none()

    def clock(self):
        return self.session.scalar(text("SELECT clock_timestamp()"))

    def claim(self, job_id, claim_id, lease_end):
        return self.session.execute(text(f"""
            UPDATE connector_jobs SET status = 'running', claim_id = :claim, lease_end = :end,
                attempt = attempt + 1, outcome = NULL
            WHERE {SCOPE} AND id = :id RETURNING *
        """), {**self.scope, "id": job_id, "claim": claim_id, "end": lease_end}).mappings().one()

    def finish(self, job_id, status, outcome, not_before):
        return self.session.execute(text(f"""
            UPDATE connector_jobs SET status = :status, outcome = :outcome, not_before = :due
            WHERE {SCOPE} AND id = :id RETURNING *
        """).bindparams(bindparam("outcome", type_=JSONB)), {
            **self.scope, "id": job_id, "status": status, "outcome": outcome, "due": not_before,
        }).mappings().one()

    def dead_letters(self, limit, offset):
        # A final expired lease is terminal even without a background worker.
        return self.session.execute(text(f"""
            SELECT id, job_type, attempt, max_attempts, created_at,
                CASE WHEN status = 'running' THEN lease_end ELSE not_before END AS failed_at,
                CASE WHEN status = 'running' THEN 'lease_expired' ELSE 'worker_reported' END AS reason
            FROM connector_jobs WHERE {SCOPE} AND (status = 'failed' OR (attempt = max_attempts AND {EXPIRED}))
            ORDER BY failed_at DESC, id LIMIT :limit OFFSET :offset
        """), {**self.scope, "limit": limit, "offset": offset}).mappings().all()
