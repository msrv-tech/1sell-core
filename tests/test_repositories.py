import os

import pytest

from src.core.repositories import ProductsRepository, OffersRepository


RUN_DB = os.getenv("RUN_DB_TESTS") == "1"


@pytest.mark.skipif(not RUN_DB, reason="DB tests are optional")
def test_products_list_all():
    repo = ProductsRepository()
    items = repo.list_all()
    assert isinstance(items, list)


@pytest.mark.skipif(not RUN_DB, reason="DB tests are optional")
def test_offers_list_by_product():
    repo = OffersRepository()
    repo.list_by_product("nonexistent")
    assert True


