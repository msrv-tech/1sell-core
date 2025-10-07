from __future__ import annotations

from typing import Iterable, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import session_scope


class ProductsRepository:
    def __init__(self, session: Optional[Session] = None) -> None:
        self._external_session = session

    def list_all(self) -> list[dict]:
        from sqlalchemy import Table, MetaData

        md = MetaData()
        t = Table("products", md, autoload_with=self._get_session().bind)
        rows = self._get_session().execute(select(t)).mappings().all()
        return [dict(r) for r in rows]

    def _get_session(self) -> Session:
        if self._external_session is not None:
            return self._external_session
        # fallback scope (short-lived)
        return session_scope().__enter__()  # caller must not rely on lifecycle


class OffersRepository:
    def __init__(self, session: Optional[Session] = None) -> None:
        self._external_session = session

    def list_by_product(self, product_id: str) -> list[dict]:
        from sqlalchemy import Table, MetaData

        md = MetaData()
        t = Table("offers", md, autoload_with=self._get_session().bind)
        rows = (
            self._get_session()
            .execute(select(t).where(t.c.product_id == product_id))
            .mappings()
            .all()
        )
        return [dict(r) for r in rows]

    def _get_session(self) -> Session:
        if self._external_session is not None:
            return self._external_session
        return session_scope().__enter__()


class PricesRepository:
    def __init__(self, session: Optional[Session] = None) -> None:
        self._external_session = session

    def upsert_many(self, items: Iterable[dict]) -> int:
        from sqlalchemy import Table, MetaData

        md = MetaData()
        t = Table("prices", md, autoload_with=self._get_session().bind)
        count = 0
        for it in items:
            stmt = (
                t.insert()
                .values(**it)
                .on_conflict_do_update(index_elements=[t.c.offer_id, t.c.price_type], set_={"amount": it["amount"]})
            )
            self._get_session().execute(stmt)
            count += 1
        return count

    def _get_session(self) -> Session:
        if self._external_session is not None:
            return self._external_session
        return session_scope().__enter__()


class StocksRepository:
    def __init__(self, session: Optional[Session] = None) -> None:
        self._external_session = session

    def upsert_many(self, items: Iterable[dict]) -> int:
        from sqlalchemy import Table, MetaData

        md = MetaData()
        t = Table("stocks", md, autoload_with=self._get_session().bind)
        count = 0
        for it in items:
            stmt = (
                t.insert()
                .values(**it)
                .on_conflict_do_update(index_elements=[t.c.warehouse_id, t.c.offer_id], set_={"qty": it["qty"]})
            )
            self._get_session().execute(stmt)
            count += 1
        return count

    def _get_session(self) -> Session:
        if self._external_session is not None:
            return self._external_session
        return session_scope().__enter__()


