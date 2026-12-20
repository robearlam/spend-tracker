"""Security headers, CSRF protection and the first-run setup gate (ADR-006)."""

import hmac

from starlette.concurrency import run_in_threadpool
from starlette.datastructures import MutableHeaders
from starlette.exceptions import HTTPException
from starlette.formparsers import MultiPartException
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import HTTPConnection, Request
from starlette.responses import HTMLResponse, RedirectResponse, Response
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from spend_tracker.domain.thresholds import MAX_UPLOAD_BODY_BYTES
from spend_tracker.services import auth
from spend_tracker.web import csrf

CONTENT_SECURITY_POLICY = (
    "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
    "font-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'self'; "
    "form-action 'self'; frame-ancestors 'none'"
)

SECURITY_HEADERS = {
    "Content-Security-Policy": CONTENT_SECURITY_POLICY,
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "same-origin",
}

UNSAFE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})
FORM_CONTENT_TYPES = ("application/x-www-form-urlencoded", "multipart/form-data")

CSRF_FAILURE_PAGE = (
    '<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
    "<title>Forbidden · Spend Tracker</title></head><body>"
    "<h1>Forbidden</h1>"
    "<p>Your session expired or the form was invalid. Go back and try again.</p>"
    "</body></html>"
)

TOO_LARGE_PAGE = (
    '<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
    "<title>Too large · Spend Tracker</title></head><body>"
    "<h1>Too large</h1>"
    "<p>That upload is too big. Go back and choose fewer or smaller files.</p>"
    "</body></html>"
)

# Paths that stay reachable before the first account exists.
OPEN_BEFORE_SETUP = ("/healthz", "/static", "/setup")


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        response = await call_next(request)
        for name, value in SECURITY_HEADERS.items():
            response.headers[name] = value
        return response


class BodyTooLargeError(Exception):
    """A form body is bigger than ``MAX_UPLOAD_BODY_BYTES``."""


async def _read_body(receive: Receive) -> bytes:
    """Buffer the request body, refusing one larger than the upload cap while it streams in."""
    chunks: list[bytes] = []
    size = 0
    while True:
        message = await receive()
        if message["type"] != "http.request":
            break
        chunk: bytes = message.get("body", b"")
        size += len(chunk)
        if size > MAX_UPLOAD_BODY_BYTES:
            raise BodyTooLargeError
        chunks.append(chunk)
        if not message.get("more_body", False):
            break
    return b"".join(chunks)


def _replay(body: bytes, receive: Receive) -> Receive:
    """A ``receive`` that hands the buffered body to the next reader, then the real ``receive``."""
    sent = False

    async def replay() -> Message:
        nonlocal sent
        if not sent:
            sent = True
            return {"type": "http.request", "body": body, "more_body": False}
        return await receive()

    return replay


async def _form_token(scope: Scope, body: bytes, receive: Receive) -> str | None:
    """The ``csrf_token`` field of a form body (the one place a token is read from a body)."""
    request = Request(scope, _replay(body, receive))
    try:
        form = await request.form()
    except (HTTPException, MultiPartException, ValueError):
        return None
    try:
        value = form.get(csrf.FORM_FIELD)
    finally:
        await form.close()
    return value if isinstance(value, str) else None


class CsrfMiddleware:
    """Refuses POST, PUT, PATCH and DELETE that lack a matching signed token (pure ASGI, so the
    form body can be read here and replayed to the route)."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        state: dict[str, object] = scope.setdefault("state", {})
        app_state = scope["app"].state
        if scope["method"] in UNSAFE_METHODS:
            connection = HTTPConnection(scope)
            cookie = connection.cookies.get(csrf.COOKIE_NAME)
            submitted = connection.headers.get(csrf.HEADER_NAME)
            content_type = connection.headers.get("content-type", "")
            if submitted is None and content_type.startswith(FORM_CONTENT_TYPES):
                declared = connection.headers.get("content-length", "")
                try:
                    if declared.isdigit() and int(declared) > MAX_UPLOAD_BODY_BYTES:
                        raise BodyTooLargeError
                    body = await _read_body(receive)
                except BodyTooLargeError:
                    await HTMLResponse(TOO_LARGE_PAGE, status_code=413)(scope, receive, send)
                    return
                submitted = await _form_token(scope, body, receive)
                receive = _replay(body, receive)
            logged_in = csrf.current_session(state)
            if logged_in is not None:
                # A logged-in request must carry its session-bound token; the pre-login cookie
                # token is not accepted here.
                expected = csrf.session_token(app_state.secret_key, logged_in.csrf_secret)
                valid = submitted is not None and hmac.compare_digest(
                    submitted.encode(), expected.encode()
                )
            else:
                valid = csrf.tokens_match(submitted, cookie, app_state.secret_key)
            if not valid:
                await HTMLResponse(CSRF_FAILURE_PAGE, status_code=403)(scope, receive, send)
                return
            if logged_in is None:
                csrf.remember_token(state, cookie)
        secure: bool = app_state.settings.secure_cookies

        async def send_with_cookie(message: Message) -> None:
            if message["type"] == "http.response.start":
                token = csrf.cookie_needed(state)
                if token is not None:
                    flags = "; Secure" if secure else ""
                    cookie_line = (
                        f"{csrf.COOKIE_NAME}={token}; HttpOnly; Path=/; SameSite=lax{flags}"
                    )
                    MutableHeaders(scope=message).append("set-cookie", cookie_line)
            await send(message)

        await self.app(scope, receive, send_with_cookie)


class SetupGateMiddleware(BaseHTTPMiddleware):
    """While no account exists, every page but ``/setup``, ``/healthz`` and ``/static``
    redirects to ``/setup``. The answer is cached once true: an account is never deleted."""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        path = request.url.path
        open_path = any(
            path == prefix or path.startswith(f"{prefix}/") for prefix in OPEN_BEFORE_SETUP
        )
        if not open_path and not await self._account_exists(request):
            return RedirectResponse("/setup", status_code=303)
        return await call_next(request)

    @staticmethod
    async def _account_exists(request: Request) -> bool:
        app_state = request.app.state
        if getattr(app_state, "account_exists", False):
            return True

        def check() -> bool:
            with app_state.session_factory() as session:
                found: bool = auth.account_exists(session)
            return found

        found = await run_in_threadpool(check)
        if found:
            app_state.account_exists = True
        return found
