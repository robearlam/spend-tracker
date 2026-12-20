"""Jinja2 environment shared by the routers."""

from pathlib import Path

from fastapi.templating import Jinja2Templates
from jinja2 import pass_context
from starlette.requests import HTTPConnection

from spend_tracker.version import get_version
from spend_tracker.web.csrf import token_for_request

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
