import asyncio
from concurrent.futures import ThreadPoolExecutor
from threading import Event

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.core.app import create_app
from src.core.services import ttl_cleanup


# Эти тесты проверяют только жизненный цикл приложения.
@pytest.fixture(scope="session", autouse=True)
def setup_test_database():
    pass


@pytest.fixture(autouse=True)
def clean_database():
    pass


def test_create_app_without_event_loop():
    # У нового потока нет текущего event loop.
    with ThreadPoolExecutor(max_workers=1) as executor:
        app = executor.submit(create_app).result()

    assert isinstance(app, FastAPI)


def test_cart_cleanup_runs_once_during_testclient_lifespan(monkeypatch):
    started = Event()
    events = []

    async def cleanup_loop(stop_event):
        events.append("started")
        started.set()
        await asyncio.wait_for(stop_event.wait(), timeout=5)
        await asyncio.sleep(0.01)
        events.append("stopped")

    monkeypatch.setattr(ttl_cleanup, "_cleanup_loop", cleanup_loop)
    app = create_app()
    assert events == []

    with TestClient(app):
        assert started.wait(timeout=5)
        assert events == ["started"]

    assert events == ["started", "stopped"]
