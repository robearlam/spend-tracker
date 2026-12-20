"""Request-scoped dependencies shared by the routers, and the login gate."""

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Request
from fastapi.responses import RedirectResponse, Response

from spend_tracker.services.session import Session
from spend_tracker.services.sessions import SessionInfo
from spend_tracker.web import csrf

# The only routes a logged-out visitor may reach. Everything else needs a session (fail closed).
# Matched on the route's path template; ``/static`` is a mount, outside the gate.
PUBLIC_PATHS = frozenset({"/healthz", "/setup", "/login", "/login/forgot"})

LOGIN_PATH = "/login"


class LoginRequired(Exception):  # noqa: N818  # a control-flow signal, not an error condition
    """Raised by ``require_login`` when a protected page is asked for without a session."""


def get_session(request: Request) -> Iterator[Session]:
    """One unit of work per request, opened from the app's session factory."""
    with request.app.state.session_factory() as session:
        yield session


SessionDep = Annotated[Session, Depends(get_session)]


def require_login(request: Request) -> None:
    """App-wide dependency: every route not in ``PUBLIC_PATHS`` needs a logged-in session."""
    route = request.scope.get("route")
    path = getattr(route, "path", None)
    if path in PUBLIC_PATHS:
        return
    if csrf.current_session(request.scope.setdefault("state", {})) is None:
        raise LoginRequired


def get_current_session(request: Request) -> SessionInfo:
    found = csrf.current_session(request.scope.setdefault("state", {}))
    if found is None:
        raise LoginRequired
    return found


CurrentSession = Annotated[SessionInfo, Depends(get_current_session)]


def login_required_handler(request: Request, _error: Exception) -> Response:
    """Send a logged-out visitor to the login page (HTMX gets a client-side redirect)."""
    if request.headers.get("hx-request"):
        return Response(status_code=200, headers={"HX-Redirect": LOGIN_PATH})
    return RedirectResponse(LOGIN_PATH, status_code=303)
