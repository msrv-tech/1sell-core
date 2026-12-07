from __future__ import annotations

from uuid import uuid4

from sqlalchemy import Table
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from .batch import BatchRepository


class ProductBatchRepository(BatchRepository):
    def __init__(self, session: Session, tenant_id: str) -> None:
        super().__init__(session, tenant_id, "products:batch")
        self.products = Table("products", self.metadata, autoload_with=session.connection())

    def upsert(self, external_id: str, product_id: str | None, values: dict) -> str:
        return self.session.execute(
            insert(self.products)
            .values(id=product_id or uuid4().hex, tenant_id=self.tenant_id, external_id=external_id, **values)
            .on_conflict_do_update(
                index_elements=[self.products.c.tenant_id, self.products.c.external_id],
                set_=values,
            )
            .returning(self.products.c.id)
        ).scalar_one()
