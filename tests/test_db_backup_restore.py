from pathlib import Path

from src.core.db import session_scope
from sqlalchemy import MetaData, Table, insert, select

from scripts.db_backup import backup_db
from scripts.db_restore import restore_db


def test_backup_and_restore(tmp_path: Path):
    md = MetaData()
    with session_scope() as s:
        # чистим в порядке внешних ключей
        t_order_items = Table("order_items", md, autoload_with=s.bind)
        s.execute(t_order_items.delete())
        t_cart_items = Table("cart_items", md, autoload_with=s.bind)
        s.execute(t_cart_items.delete())
        t_prices = Table("prices", md, autoload_with=s.bind)
        s.execute(t_prices.delete())
        t_stocks = Table("stocks", md, autoload_with=s.bind)
        s.execute(t_stocks.delete())
        t_offers = Table("offers", md, autoload_with=s.bind)
        s.execute(t_offers.delete())
        t_products = Table("products", md, autoload_with=s.bind)
        s.execute(t_products.delete())
        s.execute(insert(t_products).values(id="p1", external_id="e1", title="P1"))
    dump_path = tmp_path / "dump.json"
    backup_db(dump_path)
    assert dump_path.exists()

    # очистим и восстановим
    with session_scope() as s:
        t = Table("products", md, autoload_with=s.bind)
        s.execute(t.delete())
        assert s.execute(select(t)).fetchall() == []
    restore_db(dump_path)
    with session_scope() as s:
        t = Table("products", md, autoload_with=s.bind)
        rows = s.execute(select(t)).mappings().all()
        assert any(r["id"] == "p1" for r in rows)


