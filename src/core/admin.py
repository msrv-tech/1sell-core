from __future__ import annotations

from fastapi import APIRouter
from fastapi.responses import HTMLResponse


router = APIRouter()


@router.get("/admin", response_class=HTMLResponse)
def admin_index() -> str:
    # Простой read-only скелет админки без зависимостей от шаблонизаторов
    return (
        "<!doctype html>"
        "<html><head><meta charset='utf-8'><title>Admin portal</title>"
        "<style>body{font-family:Inter,system-ui,-apple-system,Segoe UI,Roboto,Arial;padding:24px;}"
        "h1{margin:0 0 12px;}ul{line-height:1.8}</style>"
        "</head><body>"
        "<h1>Admin portal</h1>"
        "<p>Read-only навигация:</p>"
        "<ul>"
        "<li><a href='/metrics'>/metrics</a></li>"
        "<li><a href='/healthz'>/healthz</a></li>"
        "<li><a href='/readyz'>/readyz</a></li>"
        "</ul>"
        "</body></html>"
    )


