"""Jinja2 environment shared by the routers."""

from pathlib import Path

from fastapi.templating import Jinja2Templates
from jinja2 import pass_context
from starlette.requests import HTTPConnection

from spend_tracker.version import get_version
from spend_tracker.web import formatting
from spend_tracker.web.csrf import current_session, token_for_request

WEB_DIR = Path(__file__).parent
STATIC_DIR = WEB_DIR / "static"

templates = Jinja2Templates(directory=WEB_DIR / "templates")
templates.env.globals["app_version"] = get_version()


@pass_context
def csrf_token(context: dict[str, object]) -> str:
    """The CSRF token for the page being rendered (sets the ``st_csrf`` cookie when new)."""
    request = context["request"]
    if not isinstance(request, HTTPConnection):
        raise TypeError("csrf_token() needs the request in the template context")
    return token_for_request(request)


templates.env.globals["csrf_token"] = csrf_token


@pass_context
def signed_in_username(context: dict[str, object]) -> str:
    """The logged-in account's username, for the frame's "Signed in as" line."""
    request = context["request"]
    if not isinstance(request, HTTPConnection):
        raise TypeError("signed_in_username() needs the request in the template context")
    found = current_session(request.scope.setdefault("state", {}))
    return found.username if found is not None else ""


templates.env.globals["signed_in_username"] = signed_in_username

templates.env.filters["money"] = formatting.money
templates.env.filters["date"] = formatting.date
templates.env.filters["percent"] = formatting.percent
templates.env.filters["time_utc"] = formatting.time_utc
templates.env.filters["month_label"] = formatting.month_label
templates.env.filters["day_heading"] = formatting.day_heading
