from __future__ import annotations

import secrets
from typing import List

from fastapi import APIRouter, Form
from fastapi.responses import HTMLResponse, RedirectResponse

from .db import session_scope
from .repositories.api_keys import ApiKeysRepository
from .repositories.tenants import TenantsRepository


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
        tenants = TenantsRepository(s).list_all()
    rows = "".join(
        f"<tr><td>{k['key']}</td><td>{k['role']}</td><td>{k.get('tenant_id') or ''}</td><td>{'yes' if k['enabled'] else 'no'}</td>"
        f"<td><form method='post' action='/admin/keys/disable'><input type='hidden' name='key' value='{k['key']}'/>"
        f"<button {'disabled' if not k['enabled'] else ''}>Disable</button></form></td></tr>"
        for k in keys
    )
    tenant_options = "".join(f"<option value='{t['id']}'>{t['id']}</option>" for t in tenants)
    return (
        "<!doctype html><html><head><meta charset='utf-8'><title>API Keys</title></head><body>"
        "<h1>API Keys</h1>"
        "<form method='post' action='/admin/keys/create'>"
        "Role: <select name='role'><option>read</option><option>write</option><option>readwrite</option></select>"
        " Tenant: <select name='tenant_id'><option value=''>-</option>" + tenant_options + "</select>"
        "<button>Create</button></form>"
        "<table border='1' cellspacing='0' cellpadding='6'><thead><tr><th>Key</th><th>Role</th><th>Tenant</th><th>Enabled</th><th>Actions</th></tr></thead>"
        f"<tbody>{rows}</tbody></table>"
        "<p><a href='/admin'>Back</a></p>"
        "</body></html>"
    )


@router.post("/admin/keys/create")
def admin_keys_create(role: str = Form(...), tenant_id: str = Form(default="")):
    key = secrets.token_urlsafe(24)
    with session_scope() as s:
        repo = ApiKeysRepository(s)
        repo.create(key, role, tenant_id or None)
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
def admin_audit(level: str | None = None, status: int | None = None, path: str | None = None) -> HTMLResponse:
    from sqlalchemy import MetaData, Table, select

    with session_scope() as s:
        t = Table("audit_logs", MetaData(), autoload_with=s.bind)
        stmt = select(t)
        if level:
            stmt = stmt.where(t.c.level == level)
        if status is not None:
            stmt = stmt.where(t.c.status == status)
        if path:
            stmt = stmt.where(t.c.path.ilike(f"%{path}%"))
        rows = s.execute(stmt.order_by(t.c.created_at.desc()).limit(200)).mappings().all()
    def safe(v):
        return "" if v is None else str(v)
    body_rows = "".join(
        f"<tr><td>{safe(r['created_at'])}</td><td>{safe(r['level'])}</td><td>{safe(r['status'])}</td><td>{safe(r['path'])}</td><td>{safe(r['trace_id'])}</td></tr>"
        for r in rows
    )
    html = (
        "<!doctype html><html><head><meta charset='utf-8'><title>Audit Logs</title></head><body>"
        "<h1>Audit Logs</h1>"
        "<form method='get' action='/admin/audit'>"
        "Level: <input name='level' value='" + (level or "") + "'/> "
        "Status: <input name='status' value='" + (str(status) if status is not None else "") + "'/> "
        "Path: <input name='path' value='" + (path or "") + "'/> "
        "<button>Filter</button> <a href='/admin/audit'>Reset</a>"
        "</form>"
        "<table border='1' cellspacing='0' cellpadding='6'><thead><tr><th>Time</th><th>Level</th><th>Status</th><th>Path</th><th>Trace</th></tr></thead>"
        f"<tbody>{body_rows}</tbody></table>"
        "<p><a href='/admin/audit/report'>Report</a> · <a href='/admin'>Back</a></p>"
        "</body></html>"
    )
    return HTMLResponse(content=html)


@router.get("/admin/audit/report", response_class=HTMLResponse)
def admin_audit_report() -> HTMLResponse:
    from sqlalchemy import MetaData, Table, select, func

    with session_scope() as s:
        t = Table("audit_logs", MetaData(), autoload_with=s.bind)
        rows = s.execute(select(t.c.status, func.count().label("cnt")).group_by(t.c.status).order_by(t.c.status)).all()
    body_rows = "".join(f"<tr><td>{r.status}</td><td>{r.cnt}</td></tr>" for r in rows)
    html = (
        "<!doctype html><html><head><meta charset='utf-8'><title>Audit Report</title></head><body>"
        "<h1>Audit Report</h1>"
        "<table border='1' cellspacing='0' cellpadding='6'><thead><tr><th>Status</th><th>Count</th></tr></thead>"
        f"<tbody>{body_rows}</tbody></table>"
        "<p><a href='/admin/audit'>Back to audit</a></p>"
        "</body></html>"
    )
    return HTMLResponse(content=html)


@router.get("/admin/tenants", response_class=HTMLResponse)
def admin_tenants() -> str:
    with session_scope() as s:
        tenants = TenantsRepository(s).list_all()
    rows = "".join(
        f"<tr><td>{t['id']}</td><td>{t['name']}</td><td>{'yes' if t['enabled'] else 'no'}</td></tr>" for t in tenants
    )
    return (
        "<!doctype html><html><head><meta charset='utf-8'><title>Tenants</title></head><body>"
        "<h1>Tenants</h1>"
        "<form method='post' action='/admin/tenants/create'>ID: <input name='id'/> Name: <input name='name'/> <button>Create</button></form>"
        "<table border='1' cellspacing='0' cellpadding='6'><thead><tr><th>ID</th><th>Name</th><th>Enabled</th></tr></thead>"
        f"<tbody>{rows}</tbody></table>"
        "<p><a href='/admin'>Back</a></p>"
        "</body></html>"
    )


@router.post("/admin/tenants/create")
def admin_tenants_create(id: str = Form(...), name: str = Form(...)):
    with session_scope() as s:
        TenantsRepository(s).create(id, name)
        s.commit()
    return RedirectResponse(url="/admin/tenants", status_code=303)


