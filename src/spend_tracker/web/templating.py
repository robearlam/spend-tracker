"""Jinja2 environment shared by the routers."""

from pathlib import Path
from urllib.parse import quote

from fastapi.templating import Jinja2Templates
from jinja2 import pass_context
from starlette.requests import HTTPConnection, Request

from spend_tracker.domain.thresholds import MIN_PASSWORD_LENGTH, PHONE_LIST_SHOWN
from spend_tracker.services import review
from spend_tracker.web import formatting
from spend_tracker.web.csrf import current_session, token_for_request

WEB_DIR = Path(__file__).parent
STATIC_DIR = WEB_DIR / "static"


def _version_context(request: Request) -> dict[str, object]:
    """The running app's version, for every page (ADR-015)."""
    return {"app_version": request.app.state.version}


templates = Jinja2Templates(directory=WEB_DIR / "templates", context_processors=[_version_context])
templates.env.globals["phone_list_shown"] = PHONE_LIST_SHOWN
templates.env.globals["min_password_length"] = MIN_PASSWORD_LENGTH


@pass_context
def static_url(context: dict[str, object], path: str) -> str:
    """A static file's address, ending in the running version so an upgrade changes it."""
    request = context["request"]
    if not isinstance(request, HTTPConnection):
        raise TypeError("static_url() needs the request in the template context")
    return f"/static/{path}?v={quote(request.app.state.version, safe='')}"


templates.env.globals["static_url"] = static_url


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

_REVIEW_COUNT_KEY = "review_count"


@pass_context
def unreviewed_count(context: dict[str, object]) -> int:
    """How many flagged transactions await review, for the nav badge. One query per request."""
    request = context["request"]
    if not isinstance(request, HTTPConnection):
        raise TypeError("unreviewed_count() needs the request in the template context")
    state: dict[str, object] = request.scope.setdefault("state", {})
    cached = state.get(_REVIEW_COUNT_KEY)
    if isinstance(cached, int):
        return cached
    with request.app.state.session_factory() as session:
        count = review.unreviewed_count(session)
    state[_REVIEW_COUNT_KEY] = count
    return count


templates.env.globals["unreviewed_count"] = unreviewed_count

templates.env.filters["money"] = formatting.money
templates.env.filters["compact_money"] = formatting.compact_money
templates.env.filters["insight_text"] = formatting.insight_text
templates.env.filters["currency_symbol"] = formatting.currency_symbol
templates.env.filters["amount_field"] = formatting.amount_field
templates.env.filters["date"] = formatting.date
templates.env.filters["percent"] = formatting.percent
templates.env.filters["whole_percent"] = formatting.whole_percent
templates.env.filters["time_utc"] = formatting.time_utc
templates.env.filters["month_label"] = formatting.month_label
templates.env.filters["day_heading"] = formatting.day_heading
