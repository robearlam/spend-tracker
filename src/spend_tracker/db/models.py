"""SQLAlchemy models. Money columns end in ``_minor`` and hold integer hundredths."""

from sqlalchemy import Boolean, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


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


class Category(Base):
    """A spending category. ``name_key`` is the lower-cased name: unique ignoring case."""

    __tablename__ = "category"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(64))
    name_key: Mapped[str] = mapped_column(String(64), unique=True)
    colour_index: Mapped[int]
    sort_order: Mapped[int]
    is_other: Mapped[bool] = mapped_column(Boolean, default=False)
