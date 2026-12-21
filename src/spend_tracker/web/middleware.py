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

from spend_tracker.domain.thresholds import MAX_FORM_BODY_BYTES, MAX_UPLOAD_BODY_BYTES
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
IMPORT_PATH = "/import"
LOGIN_PATH = "/login"
# Responses on these paths carry no ``Cache-Control: no-store`` / ``Vary: Cookie``.
CACHEABLE_PATHS = ("/healthz", "/static")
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
        if not _cacheable(request.url.path):
            # Pages and exports can show transactions, and login pages embed a token: nothing
            # but health checks and static files may be stored.
            response.headers["Cache-Control"] = "no-store"
            add_vary_cookie(response)
        return response


def _cacheable(path: str) -> bool:
    return any(path == prefix or path.startswith(f"{prefix}/") for prefix in CACHEABLE_PATHS)


def add_vary_cookie(response: Response) -> None:
    """Add ``Cookie`` to the response's ``Vary`` (keeping what is there)."""
    existing = response.headers.get("vary", "")
    values = [value.strip() for value in existing.split(",") if value.strip()]
    if not any(value.lower() in ("cookie", "*") for value in values):
        values.append("Cookie")
    response.headers["Vary"] = ", ".join(values)


class BodyTooLargeError(Exception):
    """A request body is bigger than the cap for that request."""


def _body_limit(scope: Scope, logged_in: bool) -> int:
    """The most bytes a request body may hold: the large cap only for a logged-in import."""
    if logged_in and scope["method"] == "POST" and scope["path"] == IMPORT_PATH:
        return MAX_UPLOAD_BODY_BYTES
    return MAX_FORM_BODY_BYTES


async def _read_body(receive: Receive, limit: int) -> bytes:
    """Buffer the request body, refusing one larger than ``limit`` while it streams in."""
    chunks: list[bytes] = []
    size = 0
    while True:
        message = await receive()
        if message["type"] != "http.request":
            break
        chunk: bytes = message.get("body", b"")
        size += len(chunk)
        if size > limit:
            raise BodyTooLargeError
        chunks.append(chunk)
        if not message.get("more_body", False):
            break
    return b"".join(chunks)


class _BodyGuard:
    """Counts the bytes the route reads. Past the limit it raises ``BodyTooLargeError`` and
    remembers it, because the stack below turns that error into some other response (a 400 from
    FastAPI's body parsing); the middleware then replaces whatever response it produced."""

    def __init__(self, receive: Receive, limit: int) -> None:
        self._receive = receive
        self._limit = limit
        self._size = 0
        self.exceeded = False

    async def __call__(self) -> Message:
        message = await self._receive()
        if message["type"] == "http.request":
            self._size += len(message.get("body", b""))
            if self._size > self._limit:
                self.exceeded = True
                raise BodyTooLargeError
        return message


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
        guard: _BodyGuard | None = None
        if scope["method"] in UNSAFE_METHODS:
            connection = HTTPConnection(scope)
            cookie = connection.cookies.get(csrf.COOKIE_NAME)
            submitted = connection.headers.get(csrf.HEADER_NAME)
            content_type = connection.headers.get("content-type", "")
            logged_in = csrf.current_session(state)
            limit = _body_limit(scope, logged_in is not None)
            declared = connection.headers.get("content-length", "")
            if declared.isdigit() and int(declared) > limit:
                await HTMLResponse(TOO_LARGE_PAGE, status_code=413)(scope, receive, send)
                return
            if submitted is None and content_type.startswith(FORM_CONTENT_TYPES):
                try:
                    body = await _read_body(receive, limit)
                except BodyTooLargeError:
                    await HTMLResponse(TOO_LARGE_PAGE, status_code=413)(scope, receive, send)
                    return
                submitted = await _form_token(scope, body, receive)
                receive = _replay(body, receive)
            else:
                # The token came in a header (or there is none): the route may still read a body,
                # so it is cut off at the cap however it is sent.
                guard = _BodyGuard(receive, limit)
                receive = guard
            if logged_in is not None:
                # A logged-in request must carry its session-bound token; the pre-login cookie
                # token is not accepted here, except for a stale login form (see below).
                expected = csrf.session_token(app_state.secret_key, logged_in.csrf_secret)
                valid = submitted is not None and hmac.compare_digest(
                    submitted.encode(), expected.encode()
                )
                if not valid and scope["path"] == LOGIN_PATH and scope["method"] == "POST":
                    # A login form loaded before logging in (another tab) carries the pre-login
                    # token. The route answers with a redirect and does nothing else.
                    valid = csrf.tokens_match(submitted, cookie, app_state.secret_key)
            else:
                valid = csrf.tokens_match(submitted, cookie, app_state.secret_key)
            if not valid:
                await HTMLResponse(CSRF_FAILURE_PAGE, status_code=403)(scope, receive, send)
                return
            if logged_in is None:
                csrf.remember_token(state, cookie)
        secure: bool = app_state.settings.secure_cookies
        replaced = False
        started = False

        async def send_with_cookie(message: Message) -> None:
            nonlocal replaced, started
            if guard is not None and guard.exceeded and not started:
                # The route was cut off mid-body before it answered; whatever it then answers (a
                # 400 from FastAPI's body parsing) is replaced by the "Too large" page, once.
                # A response that has already started cannot be replaced: it goes through.
                if not replaced:
                    replaced = True
                    await HTMLResponse(TOO_LARGE_PAGE, status_code=413)(scope, receive, send)
                return
            if message["type"] == "http.response.start":
                started = True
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
