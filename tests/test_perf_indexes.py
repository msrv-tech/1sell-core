from sqlalchemy import text
from src.core.db import session_scope


def test_perf_indexes_exist():
    with session_scope() as s:
        rows = s.execute(text("""
            SELECT indexname
            FROM pg_indexes
            WHERE schemaname = 'public'
              AND indexname IN ('ix_products_updated_at','ix_orders_updated_at')
        """)).fetchall()
        names = {r[0] for r in rows}
        assert {'ix_products_updated_at','ix_orders_updated_at'}.issubset(names)


