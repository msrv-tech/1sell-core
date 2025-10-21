from fastapi.testclient import TestClient

from src.core.app import create_app


client = TestClient(create_app())


def test_issue_refresh_and_rotate(monkeypatch):
    monkeypatch.setenv("EXPOSE_CONFIRM_CODE", "1")
    # создаём пользователя напрямую через signup для простоты
    r = client.post(
        "/api/v1/auth/signup", json={"email": "t@example.com", "password": "p"}
    )
    assert r.status_code == 200
    # подтверждаем email
    code = r.json()["code"]
    r_confirm = client.post(
        "/api/v1/auth/confirm", json={"email": "t@example.com", "code": code}
    )
    assert r_confirm.status_code == 200
    # логин
    r2 = client.post(
        "/api/v1/auth/login", json={"email": "t@example.com", "password": "p"}
    )
    assert r2.status_code == 200
    refresh = r2.json()["refresh_token"]
    # рефреш (ротация)
    r3 = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh})
    assert r3.status_code == 200
    new_refresh = r3.json()["refresh_token"]
    assert new_refresh != refresh
    # логаут (ревок)
    r4 = client.post("/api/v1/auth/logout", json={"refresh_token": new_refresh})
    assert r4.status_code == 200
    # попытка рефреша с ревокнутым токеном
    r5 = client.post("/api/v1/auth/refresh", json={"refresh_token": new_refresh})
    assert r5.status_code == 401
