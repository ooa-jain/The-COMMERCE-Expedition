"""Admin authentication — session tokens stored in MongoDB, cookie-based."""
from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import Cookie, Depends, HTTPException, Request, Response, status
from fastapi.responses import JSONResponse, RedirectResponse

from .config import settings
from .database import get_db

SESSION_COOKIE = "commerce_admin"
SESSION_TTL = timedelta(hours=8)


def _hash(password: str) -> str:
    """Hash a password with the app's SECRET_KEY as a pepper (not a replacement for bcrypt,
    but good enough for the dashboard gate on a trusted local network)."""
    return hashlib.sha256(f"{settings.SECRET_KEY}:{password}".encode("utf-8")).hexdigest()


def verify_admin_credentials(username: str, password: str) -> bool:
    """Constant-time check against the configured admin username + password."""
    if not hmac.compare_digest(username, settings.ADMIN_USERNAME):
        return False
    expected = _hash(settings.ADMIN_PASSWORD)
    candidate = _hash(password)
    return hmac.compare_digest(expected, candidate)


async def create_session(response: Response) -> str:
    token = secrets.token_urlsafe(32)
    expires = datetime.now(timezone.utc) + SESSION_TTL
    await get_db()[settings.ADMIN_SESSIONS_COLLECTION].insert_one(
        {"token": token, "expires_at": expires}
    )
    response.set_cookie(
        key=SESSION_COOKIE,
        value=token,
        max_age=int(SESSION_TTL.total_seconds()),
        httponly=True,
        samesite="lax",
        secure=False,  # Set True behind HTTPS in production.
    )
    return token


async def destroy_session(request: Request, response: Response) -> None:
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        await get_db()[settings.ADMIN_SESSIONS_COLLECTION].delete_one({"token": token})
    response.delete_cookie(SESSION_COOKIE)


async def require_admin(request: Request) -> None:
    """Dependency that 401s for the API and 302-redirects for HTML pages."""
    token: Optional[str] = request.cookies.get(SESSION_COOKIE)
    if not token:
        raise _unauthorized(request)
    sess = await get_db()[settings.ADMIN_SESSIONS_COLLECTION].find_one({"token": token})

    # Normalise both sides to naive-UTC so we can compare them regardless of whether
    # Motor returned a tz-aware or tz-naive datetime.
    def _as_naive_utc(dt):
        if dt is None:
            return datetime.max.replace(tzinfo=None)
        if dt.tzinfo is not None:
            dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
        return dt

    if not sess or _as_naive_utc(sess.get("expires_at")) < datetime.now(timezone.utc).replace(tzinfo=None):
        raise _unauthorized(request)


def _unauthorized(request: Request):
    """Return either a real HTML redirect (for browsers) or a 401 JSON (for API clients).

    Returning a RedirectResponse directly (not raising HTTPException) is the only way
    FastAPI will actually send a Location header with a proper 3xx status — raising
    HTTPException(303) just gives the client the JSON detail as the body.
    """
    accept = request.headers.get("accept", "")
    if "text/html" in accept:
        return RedirectResponse(url="/admin/login", status_code=status.HTTP_303_SEE_OTHER)
    return JSONResponse(
        status_code=status.HTTP_401_UNAUTHORIZED,
        content={"detail": "Login required"},
    )
