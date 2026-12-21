"""Log in and log out."""

from typing import Annotated

from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from spend_tracker.domain.errors import (
    InvalidCredentialsError,
    LockedOutError,
    PasswordTooLongError,
)
from spend_tracker.services import auth, sessions
from spend_tracker.web import csrf
from spend_tracker.web.dependencies import CurrentSession, SessionDep
from spend_tracker.web.session_middleware import COOKIE_MAX_AGE, COOKIE_NAME
from spend_tracker.web.templating import templates

router = APIRouter()


def _render(request: Request, username: str, error: str, status_code: int = 200) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "auth/login.html",
        {"username": username, "error": error},
        status_code=status_code,
    )


@router.get("/login", response_model=None)
def login_form(request: Request) -> Response:
    if csrf.current_session(request.scope.setdefault("state", {})) is not None:
        return RedirectResponse("/dashboard", status_code=303)
    return _render(request, "", "")


@router.get("/login/forgot", response_class=HTMLResponse)
def forgot_password(request: Request) -> HTMLResponse:
    """How to recover a forgotten password: a command run on the machine hosting the app."""
    return templates.TemplateResponse(request, "auth/forgot.html", {})


@router.post("/login", response_model=None)
def login(
    request: Request,
    session: SessionDep,
    username: Annotated[str, Form()] = "",
    password: Annotated[str, Form()] = "",
) -> Response:
    if csrf.current_session(request.scope.setdefault("state", {})) is not None:
        # A stale form posted while logged in: nothing to do, and no attempt to record.
        return RedirectResponse("/dashboard", status_code=303)
    try:
        started = auth.login(session, request.app.state.clock, username, password)
    except (InvalidCredentialsError, LockedOutError, PasswordTooLongError) as error:
        return _render(request, username, error.message, status_code=400)
    response = RedirectResponse("/dashboard", status_code=303)
    response.set_cookie(
        COOKIE_NAME,
        started.token,
        max_age=COOKIE_MAX_AGE,
        httponly=True,
        samesite="lax",
        path="/",
        secure=request.app.state.settings.secure_cookies,
    )
    return response


@router.post("/logout", response_model=None)
def logout(request: Request, session: SessionDep, current: CurrentSession) -> Response:
    sessions.end(session, current.id)
    response = RedirectResponse("/login", status_code=303)
    response.delete_cookie(
        COOKIE_NAME,
        path="/",
        httponly=True,
        samesite="lax",
        secure=request.app.state.settings.secure_cookies,
    )
    return response
