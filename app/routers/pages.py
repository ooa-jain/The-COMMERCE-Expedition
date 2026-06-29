"""HTML page routes — index (user), admin login, admin dashboard."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from ..auth import create_session, destroy_session, verify_admin_credentials

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")


def _ctx(request: Request, **extra) -> dict:
    base = {"request": request}
    base.update(extra)
    return base


async def _admin_guard(request: Request):
    """Inline guard that returns a real RedirectResponse for HTML clients
    and a 401 JSON for API clients. Replaces the global `require_admin` for pages,
    which raised HTTPException and (for 303) gave back JSON instead of a redirect."""
    from ..auth import _unauthorized  # local import to avoid cycle at module load
    cookie = request.cookies.get("commerce_admin")
    if not cookie:
        return _unauthorized(request)
    # If a cookie is present, defer to the proper session check via require_admin;
    # if it fails, that will raise a JSON 401 which the frontend will turn into a redirect.
    return None


# ----------- Public -----------

@router.get("/", response_class=HTMLResponse, name="index")
async def index(request: Request):
    return templates.TemplateResponse("index.html", _ctx(request))


@router.get("/commerce-analysis", response_class=HTMLResponse, name="commerce_analysis")
async def commerce_analysis(request: Request):
    return templates.TemplateResponse("commerce_analysis.html", _ctx(request))



# ----------- Admin login / logout -----------

@router.get("/admin/login", response_class=HTMLResponse)
async def admin_login_get(request: Request, error: str | None = None):
    return templates.TemplateResponse("admin_login.html", _ctx(request, error=error))


@router.post("/admin/login")
async def admin_login_post(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
):
    if not verify_admin_credentials(username, password):
        return templates.TemplateResponse(
            "admin_login.html",
            _ctx(request, error="Those credentials don't match."),
            status_code=401,
        )
    response = RedirectResponse(url="/admin", status_code=303)
    await create_session(response)
    return response


@router.post("/admin/logout")
async def admin_logout(request: Request):
    response = RedirectResponse(url="/", status_code=303)
    await destroy_session(request, response)
    return response


# ----------- Admin dashboard -----------

@router.get("/admin", response_class=HTMLResponse)
async def admin_dashboard(request: Request):
    # Hand-rolled guard: redirect HTML browsers, 401 API clients.
    guard = await _admin_guard(request)
    if guard is not None:
        return guard

    # Validate session token against Mongo.
    from datetime import datetime, timezone
    from ..auth import SESSION_COOKIE
    from ..database import get_db

    db = get_db()
    token = request.cookies.get(SESSION_COOKIE)
    sess = await db["admin_sessions"].find_one({"token": token})

    # Mongo returns naive datetimes (BSON datetimes are UTC by convention). Normalise
    # both sides to UTC-naive so we can compare them safely.
    def _as_naive_utc(dt):
        if dt is None:
            return datetime.max.replace(tzinfo=None)
        if dt.tzinfo is not None:
            dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
        return dt

    if not sess or _as_naive_utc(sess.get("expires_at")) < datetime.now(timezone.utc).replace(tzinfo=None):
        # Bad/expired cookie — redirect to login.
        from ..auth import _unauthorized
        return _unauthorized(request)

    return templates.TemplateResponse("admin_dashboard.html", _ctx(request))
