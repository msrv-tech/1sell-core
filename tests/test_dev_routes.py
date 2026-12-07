import asyncio

import pytest
from starlette.routing import Match

from src.core.app import create_app
from src.core.services import ttl_cleanup


# The shared autouse fixtures migrate, seed, and clean the database.
@pytest.fixture(scope="session")
def setup_test_database():
    pass


@pytest.fixture
def clean_database():
    pass


@pytest.mark.parametrize("env", ["dev", None, "test", "production"])
def test_reset_route_registration(monkeypatch, env):
    if env is None:
        monkeypatch.delenv("ENV", raising=False)
    else:
        monkeypatch.setenv("ENV", env)
    monkeypatch.setattr(ttl_cleanup, "start_cleanup_scheduler", lambda loop: asyncio.Event())

    app = create_app()
    scope = {"type": "http", "path": "/dev/reset", "method": "POST"}
    matches = [route.matches(scope)[0] for route in app.routes]
    paths = app.openapi()["paths"]

    if env == "dev":
        assert Match.FULL in matches
        assert "post" in paths["/dev/reset"]
    else:
        assert all(match == Match.NONE for match in matches)
        assert "/dev/reset" not in paths
