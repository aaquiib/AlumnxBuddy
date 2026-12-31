"""Signed cookies: one for guests using the chat, one for the dashboard."""

import hashlib
import hmac
import time
from uuid import UUID, uuid4

from fastapi import HTTPException, Request, Response

from app import db
from app.config import get_settings

GUEST_COOKIE = "guest"
ADMIN_COOKIE = "dashboard"
YEAR = 365 * 24 * 3600
ADMIN_SECONDS = 12 * 3600


def _sign(value: str) -> str:
    key = get_settings().session_secret.get_secret_value().encode()
    return f"{value}.{hmac.new(key, value.encode(), hashlib.sha256).hexdigest()}"


def _verify(cookie: str | None) -> str | None:
    if not cookie or "." not in cookie:
        return None
    value = cookie.rpartition(".")[0]
    return value if hmac.compare_digest(_sign(value).encode(), cookie.encode()) else None


def _set(request: Request, response: Response, name: str, value: str, max_age: int) -> None:
    # Render ends HTTPS at its proxy, so the original scheme is in this header.
    secure = request.headers.get("x-forwarded-proto", request.url.scheme) == "https"
    response.set_cookie(
        name, _sign(value), max_age=max_age, httponly=True, samesite="lax", secure=secure
    )


async def guest(request: Request, response: Response) -> UUID:
    """Returns the current guest, creating one on the first visit."""
    value = _verify(request.cookies.get(GUEST_COOKIE))
    guest_id = UUID(value.removeprefix("guest:")) if value and value[:6] == "guest:" else uuid4()
    if not value:
        _set(request, response, GUEST_COOKIE, f"guest:{guest_id}", YEAR)
    await db.pool().execute("INSERT INTO guests (id) VALUES ($1) ON CONFLICT DO NOTHING", guest_id)
    return guest_id


def log_in(request: Request, response: Response, password: str) -> None:
    expected = get_settings().dashboard_password.get_secret_value()
    if not hmac.compare_digest(password.encode(), expected.encode()):
        raise HTTPException(401, "Wrong password")
    _set(
        request, response, ADMIN_COOKIE, f"admin:{int(time.time()) + ADMIN_SECONDS}", ADMIN_SECONDS
    )


def admin(request: Request) -> None:
    value = _verify(request.cookies.get(ADMIN_COOKIE))
    if not value or value[:6] != "admin:" or int(value[6:]) < time.time():
        raise HTTPException(401, "Please log in")
