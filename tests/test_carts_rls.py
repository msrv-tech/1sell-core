from fastapi.testclient import TestClient

from src.core.app import create_app
from src.core.db import session_scope
from sqlalchemy import MetaData, Table, text
from sqlalchemy.dialects.postgresql import insert as pg_insert


client = TestClient(create_app())


def test_rls_policies_exist_for_carts():
    md = MetaData()
    # ensure base catalog and tables exist (idempotent prepare)
    with session_scope() as s:
        t_products = Table("products", md, autoload_with=s.bind)
        t_offers = Table("offers", md, autoload_with=s.bind)
        s.execute(
            pg_insert(t_products)
            .values(id="p-100", external_id="p-100", title="T-Shirt")
            .on_conflict_do_nothing(index_elements=["id"])
        )
        s.execute(
            pg_insert(t_offers)
            .values(id="p-100-s", product_id="p-100", sku="p-100-s")
            .on_conflict_do_nothing(index_elements=["id"])
        )

    # check RLS policies presence in catalog
    with session_scope() as s:
        rows = list(
            s.execute(
                text(
                    """
                    select policyname, tablename
                    from pg_policies
                    where tablename in ('carts','cart_items')
                    order by tablename, policyname
                    """
                )
            )
        )
        policy_map = {(r._mapping["tablename"], r._mapping["policyname"]) for r in rows}
        assert ("carts", "carts_tenant_isolation") in policy_map
        assert ("cart_items", "cart_items_tenant_isolation") in policy_map


