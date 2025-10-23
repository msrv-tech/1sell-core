from __future__ import annotations

from fastapi import FastAPI
import asyncio


def create_app() -> FastAPI:
    app = FastAPI(
        title="1sell Platform Core API / Ядро 1sell",
        description=(
            "English: Core API for orders, products and integrations."
            " Optional headers: X-Request-Id, X-Trace-Id."
            "\n\n"
            "Русский: Ядро API для заказов, товаров и интеграций."
            " Необязательные заголовки: X-Request-Id, X-Trace-Id."
        ),
        version="0.1.13",
    )

    # Подключаем middleware
    try:
        from .mw.auth import AuthMiddleware  # type: ignore

        app.add_middleware(AuthMiddleware)
        from .mw.tenant import TenantMiddleware  # type: ignore

        app.add_middleware(TenantMiddleware)
        from .mw.ratelimit import RateLimitMiddleware  # type: ignore

        app.add_middleware(RateLimitMiddleware)
        from .mw.security import SecurityHeadersMiddleware  # type: ignore

        app.add_middleware(SecurityHeadersMiddleware)
        from .mw.guest_cookie import GuestCookieMiddleware  # type: ignore

        app.add_middleware(GuestCookieMiddleware)
        from .mw.user_id import UserIdMiddleware  # type: ignore

        app.add_middleware(UserIdMiddleware)
    except ImportError as e:
        print(f"Warning: Failed to import middleware: {e}")
    except Exception as e:
        print(f"Warning: Failed to setup middleware: {e}")

    # Основные роутеры
    try:
        from .api.health import router as health_router  # type: ignore

        app.include_router(health_router)
        # Глобальные обработчики ошибок
        from .api.errors import register_error_handlers  # type: ignore

        register_error_handlers(app)
    except Exception:
        pass

    # Публичные каталоги/продукты
    try:
        from .api.catalog import router as catalog_router  # type: ignore

        app.include_router(catalog_router, prefix="/api/v1")
        print("✅ Catalog router loaded")
        from .api.products_list import router as products_router  # type: ignore

        app.include_router(products_router, prefix="/api/v1")
        print("✅ Products router loaded")
        from .api.facets import router as facets_router  # type: ignore

        app.include_router(facets_router, prefix="/api/v1")
        print("✅ Facets router loaded")
        from .api.categories import router as categories_router  # type: ignore

        app.include_router(categories_router, prefix="/api/v1")
        print("✅ Categories router loaded")
    except ImportError as e:
        print(f"❌ Failed to import catalog routers: {e}")
    except Exception as e:
        print(f"❌ Failed to setup catalog routers: {e}")

    # Батч‑эндпоинты
    try:
        from .api.products_batch import router as products_batch_router  # type: ignore

        app.include_router(products_batch_router, prefix="/api/v1")
        from .api.offers_batch import router as offers_router  # type: ignore

        app.include_router(offers_router, prefix="/api/v1")
        from .api.prices_batch import router as prices_router  # type: ignore

        app.include_router(prices_router, prefix="/api/v1")
        from .api.stocks_batch import router as stocks_router  # type: ignore

        app.include_router(stocks_router, prefix="/api/v1")
        from .api.cart import router as cart_router  # type: ignore

        app.include_router(cart_router, prefix="/api/v1")
    except Exception:
        pass

    # Заказы/экспорт
    try:
        from .api.orders_list import router as orders_router  # type: ignore

        app.include_router(orders_router, prefix="/api/v1")
        from .api.orders_create import router as orders_create_router  # type: ignore

        app.include_router(orders_create_router, prefix="/api/v1")
        from .api.orders_statuses_batch import router as orders_statuses_router  # type: ignore

        app.include_router(orders_statuses_router, prefix="/api/v1")
        from .api.orders_export import router as orders_export_router  # type: ignore

        app.include_router(orders_export_router, prefix="/api/v1")
        # orders_db удалён
    except Exception:
        pass

    # Внутренние API
    try:
        from .api.internal_api_keys import router as internal_keys_router  # type: ignore

        app.include_router(internal_keys_router)
        from .api.metrics_push import router as metrics_push_router  # type: ignore

        app.include_router(metrics_push_router)
        from .api.webhooks import router as webhooks_router  # type: ignore

        app.include_router(webhooks_router)
        from .api.payments_emulator import router as payments_router  # type: ignore

        app.include_router(payments_router)
        from .api.payments_public import router as payments_public_router  # type: ignore

        app.include_router(payments_public_router, prefix="/api/v1")
        from .api.dev_tools import router as dev_router  # type: ignore

        app.include_router(dev_router)
    except Exception:
        pass

    # Админка
    try:
        from .admin import router as admin_router  # type: ignore

        app.include_router(admin_router)
        from .api.media import router as media_router  # type: ignore

        app.include_router(media_router)
        from .api.media_static import router as media_static_router  # type: ignore

        app.include_router(media_static_router)
        from .api.media_attach import router as media_attach_router  # type: ignore

        app.include_router(media_attach_router)
        from .api.product_types import router as product_types_router  # type: ignore

        app.include_router(product_types_router, prefix="/api/v1")
    except Exception:
        pass

    # Публичные эндпоинты аутентификации
    try:
        from .api.auth import router as auth_router  # type: ignore

        app.include_router(auth_router, prefix="/api/v1")
        from .api.oauth_google import router as oauth_google_router  # type: ignore

        app.include_router(oauth_google_router, prefix="/api/v1")
        from .api.oauth_vk import router as oauth_vk_router  # type: ignore

        app.include_router(oauth_vk_router, prefix="/api/v1")
        from .api.meta import router as meta_router  # type: ignore

        app.include_router(meta_router, prefix="/api/v1")
        from .api.oauth_unified import router as oauth_unified_router  # type: ignore

        app.include_router(oauth_unified_router, prefix="/api/v1")
    except Exception:
        pass

    # Фоновая очистка TTL корзин
    try:
        from .services.ttl_cleanup import start_cleanup_scheduler  # type: ignore

        stop_event = start_cleanup_scheduler(asyncio.get_event_loop())
        # Возможная остановка при завершении (опционально)
        app.state.ttl_cleanup_stop = stop_event  # type: ignore[attr-defined]
    except Exception:
        pass

    return app


