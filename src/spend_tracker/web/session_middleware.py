"""Reads the session cookie and puts the logged-in session in the request state (ADR-006)."""

from datetime import timedelta
from typing import Any

from starlette.concurrency import run_in_threadpool
from starlette.datastructures import MutableHeaders
from starlette.requests import HTTPConnection
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from spend_tracker.domain.thresholds import SESSION_IDLE_DAYS
from spend_tracker.services import sessions
from spend_tracker.web import csrf

COOKIE_NAME = "st_session"
COOKIE_MAX_AGE = int(timedelta(days=SESSION_IDLE_DAYS).total_seconds())

# Paths that never need a session, so they cost no database lookup.
SKIPPED_PREFIXES = ("/static", "/healthz")


def session_cookie_line(token: str, *, secure: bool) -> str:
    flags = "; Secure" if secure else ""
    return f"{COOKIE_NAME}={token}; Max-Age={COOKIE_MAX_AGE}; HttpOnly; Path=/; SameSite=lax{flags}"


def _skipped(path: str) -> bool:
    return any(path == prefix or path.startswith(f"{prefix}/") for prefix in SKIPPED_PREFIXES)


class SessionMiddleware:
    """Resolves ``st_session`` to a ``SessionInfo`` in ``scope["state"]["session"]`` (pure ASGI).

    When the session's last-seen time was moved forward, the same cookie is sent again so its
    30 day lifetime slides with use.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or _skipped(scope["path"]):
            await self.app(scope, receive, send)
            return
        connection = HTTPConnection(scope)
        token = connection.cookies.get(COOKIE_NAME)
        if not token:
            await self.app(scope, receive, send)
            return
        app = scope["app"]
        info = await run_in_threadpool(self._resolve, app, token)
        if info is None:
            await self.app(scope, receive, send)
            return
        state: dict[str, object] = scope.setdefault("state", {})
        state[csrf.STATE_SESSION] = info
        if not info.refreshed:
            await self.app(scope, receive, send)
            return
        secure: bool = app.state.settings.secure_cookies

        async def send_with_cookie(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                if not any(
                    value.startswith(f"{COOKIE_NAME}=") for value in headers.getlist("set-cookie")
                ):
                    headers.append("set-cookie", session_cookie_line(token, secure=secure))
            await send(message)

        await self.app(scope, receive, send_with_cookie)

    @staticmethod
    def _resolve(app: Any, token: str) -> sessions.SessionInfo | None:
        state = app.state
        with state.session_factory() as db:
            found: sessions.SessionInfo | None = sessions.resolve(db, state.clock, token)
        return found
