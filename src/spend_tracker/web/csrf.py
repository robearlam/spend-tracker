"""CSRF tokens: a signed double-submit cookie (ADR-006).

The token is ``<nonce>.<hmac_sha256(secret, nonce)>``. The same value is the ``st_csrf`` cookie and
the form field or header; a request is accepted when both match and the signature verifies.
"""

import hashlib
import hmac
import secrets

from starlette.requests import HTTPConnection

from spend_tracker.services.sessions import SessionInfo

STATE_SESSION = "session"  # key in the request state holding the logged-in ``SessionInfo``
COOKIE_NAME = "st_csrf"
FORM_FIELD = "csrf_token"
HEADER_NAME = "x-csrf-token"

_STATE_TOKEN = "csrf_token"  # noqa: S105  # key in the request state, not a secret
_STATE_NEW = "csrf_cookie_needed"


def _sign(secret: str, nonce: str) -> str:
    return hmac.new(secret.encode(), nonce.encode(), hashlib.sha256).hexdigest()


def create_token(secret: str) -> str:
    nonce = secrets.token_hex(16)
    return f"{nonce}.{_sign(secret, nonce)}"


def is_valid_token(token: str | None, secret: str) -> bool:
    """True when ``token`` has the right shape and a signature made with ``secret``."""
    if not token:
        return False
    nonce, separator, signature = token.partition(".")
    if not separator or not nonce:
        return False
    return hmac.compare_digest(signature, _sign(secret, nonce))


def tokens_match(submitted: str | None, cookie: str | None, secret: str) -> bool:
    """The double-submit check: equal to the cookie, and signed by us."""
    if not submitted or not cookie:
        return False
    return hmac.compare_digest(submitted, cookie) and is_valid_token(cookie, secret)


def session_token(app_secret: str, csrf_secret: str) -> str:
    """The token of a logged-in session: an HMAC of the session's own secret."""
    return _sign(app_secret, csrf_secret)


def current_session(state: dict[str, object]) -> SessionInfo | None:
    """The logged-in session the session middleware put in the request state, if any."""
    found = state.get(STATE_SESSION)
    return found if isinstance(found, SessionInfo) else None


def token_for_request(connection: HTTPConnection) -> str:
    """The token a page should embed; marks the response to carry the cookie when it is new.

    A logged-in page gets the session-bound token and needs no cookie. Pre-login pages keep the
    double-submit cookie.
    """
    state: dict[str, object] = connection.scope.setdefault("state", {})
    secret: str = connection.app.state.secret_key
    logged_in = current_session(state)
    if logged_in is not None:
        return session_token(secret, logged_in.csrf_secret)
    existing = state.get(_STATE_TOKEN)
    if isinstance(existing, str):
        return existing
    cookie = connection.cookies.get(COOKIE_NAME)
    if cookie is not None and is_valid_token(cookie, secret):
        token = cookie
    else:
        token = create_token(secret)
        state[_STATE_NEW] = True
    state[_STATE_TOKEN] = token
    return token


def remember_token(state: dict[str, object], token: str | None) -> None:
    """Record the token a verified request carried, so pages rendered for it reuse it."""
    if token is not None:
        state[_STATE_TOKEN] = token


def cookie_needed(state: dict[str, object]) -> str | None:
    """The token to set as a cookie on this response, when a page created a new one."""
    token = state.get(_STATE_TOKEN)
    if state.get(_STATE_NEW) and isinstance(token, str):
        return token
    return None
