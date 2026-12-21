"""The login-session lifecycle: start, resolve (with idle expiry), end."""

import hashlib
import secrets
from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from spend_tracker.db.models import Account, UserSession
from spend_tracker.domain.thresholds import SESSION_IDLE_DAYS, SESSION_REFRESH_SECONDS
from spend_tracker.services.ports import Clock


@dataclass(frozen=True, slots=True)
class NewSession:
    token: str  # goes in the cookie; only its hash is stored
    csrf_secret: str


@dataclass(frozen=True, slots=True)
class SessionInfo:
    id: int
    username: str
    csrf_secret: str
    refreshed: bool  # last_seen_at was just moved forward, so the cookie should be re-issued


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def start(session: Session, clock: Clock, account_id: int) -> NewSession:
    """Create a session for the account. Commits."""
    token = secrets.token_urlsafe(32)
    csrf_secret = secrets.token_hex(32)
    now = clock.now()
    session.add(
        UserSession(
            account_id=account_id,
            token_hash=hash_token(token),
            csrf_secret=csrf_secret,
            created_at=now,
            last_seen_at=now,
        )
    )
    session.commit()
    return NewSession(token=token, csrf_secret=csrf_secret)


def prune_expired(session: Session, clock: Clock) -> None:
    """Delete every session idle for longer than ``SESSION_IDLE_DAYS``. Does not commit."""
    cutoff = clock.now() - timedelta(days=SESSION_IDLE_DAYS)
    session.execute(delete(UserSession).where(UserSession.last_seen_at < cutoff))


def resolve(session: Session, clock: Clock, token: str) -> SessionInfo | None:
    """The session a cookie token belongs to, or None when unknown or idle for too long.

    An expired session's row is deleted. A live one has ``last_seen_at`` refreshed, at most once
    per ``SESSION_REFRESH_SECONDS``.
    """
    row = session.scalars(
        select(UserSession).where(UserSession.token_hash == hash_token(token))
    ).one_or_none()
    if row is None:
        return None
    now = clock.now()
    age = now - row.last_seen_at
    if age > timedelta(days=SESSION_IDLE_DAYS):
        session.delete(row)
        session.commit()
        return None
    refreshed = age >= timedelta(seconds=SESSION_REFRESH_SECONDS)
    if refreshed:
        row.last_seen_at = now
        session.commit()
    username = session.scalars(select(Account.username).where(Account.id == row.account_id)).one()
    return SessionInfo(
        id=row.id, username=username, csrf_secret=row.csrf_secret, refreshed=refreshed
    )


def end(session: Session, session_id: int) -> None:
    """Delete one session (logout). Commits."""
    session.execute(delete(UserSession).where(UserSession.id == session_id))
    session.commit()


def end_all(session: Session, except_id: int | None = None) -> None:
    """Delete every session, keeping ``except_id`` when given. Commits."""
    statement = delete(UserSession)
    if except_id is not None:
        statement = statement.where(UserSession.id != except_id)
    session.execute(statement)
    session.commit()
