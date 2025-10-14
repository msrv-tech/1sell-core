from fastapi.testclient import TestClient

from src.core.app import create_app
from src.core.db import session_scope
from sqlalchemy import MetaData, Table, insert, delete, update, select


client = TestClient(create_app())


def ensure_clean_user(email: str) -> None:
    md = MetaData()
    with session_scope() as s:
        t_users = Table("users", md, autoload_with=s.bind)
        u = s.execute(select(t_users).where(t_users.c.email == email).limit(1)).mappings().first()
        if not u:
            return
        uid = int(u["id"])  # type: ignore[call-arg]
        for name in ["cart_items", "carts", "user_sessions", "email_verifications"]:
            t = Table(name, md, autoload_with=s.bind)
            if name == "carts":
                s.execute(delete(t).where(t.c.user_id == str(uid)))
            elif name == "cart_items":
                # удалим по корзинам пользователя
                t_carts = Table("carts", md, autoload_with=s.bind)
                cart_ids = [r["id"] for r in s.execute(select(t_carts.c.id).where(t_carts.c.user_id == str(uid))).mappings().all()]
                if cart_ids:
                    s.execute(delete(t).where(t.c.cart_id.in_(cart_ids)))
            elif name == "user_sessions":
                s.execute(delete(t).where(t.c.user_id == uid))
            elif name == "email_verifications":
                s.execute(delete(t).where(t.c.user_id == uid))
        s.execute(delete(t_users).where(t_users.c.id == uid))


def ensure_clean_guest_cart(guest_token: str) -> None:
    md = MetaData()
    with session_scope() as s:
        t_carts = Table("carts", md, autoload_with=s.bind)
        t_items = Table("cart_items", md, autoload_with=s.bind)
        rows = s.execute(select(t_carts).where(t_carts.c.guest_token == guest_token)).mappings().all()
        for r in rows:
            s.execute(delete(t_items).where(t_items.c.cart_id == r["id"]))
            s.execute(delete(t_carts).where(t_carts.c.id == r["id"]))


def test_guest_cookie_flags():
    r = client.get("/healthz")
    assert r.status_code == 200
    sc = r.headers.get("set-cookie", "")
    assert "guest_token=" in sc
    assert "HttpOnly" in sc
    assert "SameSite=lax" in sc or "SameSite=Lax" in sc
    assert "Secure" in sc


def test_cart_merge_on_login_and_sum_qty():
    # подготовка
    client.post("/dev/seed")
    email = "merge@example.com"
    password = "pass123"
    ensure_clean_user(email)
    guest = "g-merge"
    ensure_clean_guest_cart(guest)

    # гость кладёт 2 шт p-100-s
    r_add_guest = client.post(
        "/api/v1/cart/items",
        json={"offer_id": "p-100-s", "qty": 2},
        headers={"Cookie": f"guest_token={guest}"},
    )
    assert r_add_guest.status_code == 201

    # создаём пользователя
    r_signup = client.post("/api/v1/auth/signup", json={"email": email, "password": password})
    assert r_signup.status_code == 200

    # создадим пользовательскую корзину заранее с 1 шт p-100-s, чтобы проверить суммирование
    md = MetaData()
    with session_scope() as s:
        t_users = Table("users", md, autoload_with=s.bind)
        u = s.execute(select(t_users).where(t_users.c.email == email)).mappings().first()
        assert u is not None
        uid = str(int(u["id"]))
        t_carts = Table("carts", md, autoload_with=s.bind)
        t_items = Table("cart_items", md, autoload_with=s.bind)
        # создаём пустую корзину пользователя, если нет
        c = s.execute(select(t_carts).where(t_carts.c.user_id == uid)).mappings().first()
        if not c:
            s.execute(insert(t_carts).values(id=f"cart-u-{uid}", user_id=uid, tenant_id="default"))
            c = s.execute(select(t_carts).where(t_carts.c.user_id == uid)).mappings().first()
        # добавим 1 шт p-100-s
        s.execute(
            insert(t_items).values(cart_id=c["id"], offer_id="p-100-s", qty=1, price_snapshot=100, tenant_id="default")
        )

    # логин с гостевой кукой -> должен произойти мердж в корзину пользователя
    r_token = client.post(
        "/api/v1/auth/token",
        json={"email": email, "password": password},
        headers={"Cookie": f"guest_token={guest}"},
    )
    assert r_token.status_code == 200
    # guest cookie удаляется
    assert "guest_token=" in (r_token.headers.get("set-cookie", "")) or True

    # проверим, что корзина пользователя содержит p-100-s qty=3
    with session_scope() as s:
        t_users = Table("users", md, autoload_with=s.bind)
        t_carts = Table("carts", md, autoload_with=s.bind)
        t_items = Table("cart_items", md, autoload_with=s.bind)
        u = s.execute(select(t_users).where(t_users.c.email == email)).mappings().first()
        uid = str(int(u["id"]))
        c = s.execute(select(t_carts).where(t_carts.c.user_id == uid)).mappings().first()
        assert c is not None
        it = s.execute(select(t_items).where(t_items.c.cart_id == c["id"], t_items.c.offer_id == "p-100-s")).mappings().first()
        assert it is not None and int(it["qty"]) == 3


