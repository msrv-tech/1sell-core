from typing import Annotated
from urllib.parse import quote

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import MetaData, Table, select


class SaleTermsAcceptance(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    tenant_id: str | None = Field(default=None, alias="tenantId", min_length=1)


class SaleTermsRepository:
    def __init__(self, session, tenant_id):
        self.session = session
        self.tenant_id = tenant_id
        self.metadata = MetaData()

    def table(self, name):
        return Table(name, self.metadata, autoload_with=self.session.connection())

    def current(self, *, lock=True):
        terms = self.table("store_sale_terms")
        query = select(terms).where(terms.c.tenant_id == self.tenant_id)
        if lock:
            query = query.with_for_update(read=True)
        return self.session.execute(query).mappings().one_or_none()

    def find(self, **subject):
        journal = self.table("sale_terms_acceptances")
        return self.session.execute(
            select(journal).filter_by(tenant_id=self.tenant_id, **subject)
        ).mappings().one_or_none()

    def validate(self, acceptance, terms):
        if acceptance is None and terms is None:
            return
        if (
            acceptance is None
            or terms is None
            or acceptance.tenant_id not in (None, self.tenant_id)
            or acceptance.version != terms.version
        ):
            raise HTTPException(409, detail={
                "code": "sale_terms_acceptance_required",
                "message": "Accept the applicable version of the shop's sale terms",
            })

    def record(self, terms, accepted_at, *, request_hash=None, **subject):
        journal = self.table("sale_terms_acceptances")
        self.session.execute(journal.insert().values(
            tenant_id=self.tenant_id, version=terms.version, document_url=terms.document_url,
            accepted_at=accepted_at, request_hash=request_hash, **subject,
        ))


def set_acceptance_version(response, version):
    response.headers["X-Sale-Terms-Version"] = quote(version, safe="")
