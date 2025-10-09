from __future__ import annotations

import secrets
from typing import List

from fastapi import APIRouter, Form
from fastapi.responses import HTMLResponse, RedirectResponse

from .db import session_scope
from .repositories.api_keys import ApiKeysRepository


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
        "<p>Навигация:</p>"
        "<ul>"
        "<li><a href='/metrics'>/metrics</a></li>"
        "<li><a href='/healthz'>/healthz</a></li>"
        "<li><a href='/readyz'>/readyz</a></li>"
        "<li><a href='/admin/keys'>API Keys</a></li>"
        "<li><a href='/admin/audit'>Audit Logs</a></li>"
        "</ul>"
        "</body></html>"
    )


@router.get("/admin/keys", response_class=HTMLResponse)
def admin_keys() -> str:
    with session_scope() as s:
        repo = ApiKeysRepository(s)
        keys: List[dict] = repo.list_all()
    rows = "".join(
        f"<tr><td>{k['key']}</td><td>{k['role']}</td><td>{'yes' if k['enabled'] else 'no'}</td>"
        f"<td><form method='post' action='/admin/keys/disable'><input type='hidden' name='key' value='{k['key']}'/>"
        f"<button {'disabled' if not k['enabled'] else ''}>Disable</button></form></td></tr>"
        for k in keys
    )
    return (
        "<!doctype html><html><head><meta charset='utf-8'><title>API Keys</title></head><body>"
        "<h1>API Keys</h1>"
        "<form method='post' action='/admin/keys/create'>"
        "Role: <select name='role'><option>read</option><option>write</option><option>readwrite</option></select>"
        "<button>Create</button></form>"
        "<table border='1' cellspacing='0' cellpadding='6'><thead><tr><th>Key</th><th>Role</th><th>Enabled</th><th>Actions</th></tr></thead>"
        f"<tbody>{rows}</tbody></table>"
        "<p><a href='/admin'>Back</a></p>"
        "</body></html>"
    )


@router.post("/admin/keys/create")
def admin_keys_create(role: str = Form(...)):
    key = secrets.token_urlsafe(24)
    with session_scope() as s:
        repo = ApiKeysRepository(s)
        repo.create(key, role)
        s.commit()
    return RedirectResponse(url="/admin/keys", status_code=303)


@router.post("/admin/keys/disable")
def admin_keys_disable(key: str = Form(...)):
    with session_scope() as s:
        repo = ApiKeysRepository(s)
        repo.set_enabled(key, False)
        s.commit()
    return RedirectResponse(url="/admin/keys", status_code=303)


@router.get("/admin/audit", response_class=HTMLResponse)
def admin_audit() -> str:
    from sqlalchemy import MetaData, Table, select

    with session_scope() as s:
        t = Table("audit_logs", MetaData(), autoload_with=s.bind)
        rows = s.execute(select(t).order_by(t.c.created_at.desc()).limit(50)).mappings().all()
    body_rows = "".join(
        f"<tr><td>{r['created_at']}</td><td>{r['level']}</td><td>{r['status']}</td><td>{r['path']}</td><td>{r['trace_id'] or ''}</td></tr>"
        for r in rows
    )
    return (
        "<!doctype html><html><head><meta charset='utf-8'><title>Audit Logs</title></head><body>"
        "<h1>Audit Logs</h1>"
        "<table border='1' cellspacing='0' cellpadding='6'><thead><tr><th>Time</th><th>Level</th><th>Status</th><th>Path</th><th>Trace</th></tr></thead>"
        f"<tbody>{body_rows}</tbody></table>"
        "<p><a href='/admin'>Back</a></p>"
        "</body></html>"
    )


