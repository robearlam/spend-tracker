"""SQLAlchemy models. Money columns end in ``_minor`` and hold integer hundredths."""

from datetime import datetime

from sqlalchemy import Boolean, ForeignKey, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from spend_tracker.db.types import UtcDateTime


class Base(DeclarativeBase):
    pass


class Account(Base):
    """The single user's account (ADR-004)."""

    __tablename__ = "account"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(64), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    currency: Mapped[str] = mapped_column(String(3), default="AUD")
    date_format: Mapped[str] = mapped_column(String(16), default="DD/MM/YYYY")
    date_format_set_by_user: Mapped[bool] = mapped_column(Boolean, default=False)


class UserSession(Base):
    """A server-side login session. Only the SHA-256 of the cookie token is stored."""

    __tablename__ = "user_session"

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("account.id", ondelete="CASCADE"))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    csrf_secret: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(UtcDateTime)
    last_seen_at: Mapped[datetime] = mapped_column(UtcDateTime)


class LoginAttempt(Base):
    """One failed login. No username is kept: the lockout is installation-wide."""

    __tablename__ = "login_attempt"

    id: Mapped[int] = mapped_column(primary_key=True)
    attempted_at: Mapped[datetime] = mapped_column(UtcDateTime, index=True)


class Category(Base):
    """A spending category. ``name_key`` is the lower-cased name: unique ignoring case."""

    __tablename__ = "category"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(64))
    name_key: Mapped[str] = mapped_column(String(64), unique=True)
    colour_index: Mapped[int]
    sort_order: Mapped[int]
    is_other: Mapped[bool] = mapped_column(Boolean, default=False)
