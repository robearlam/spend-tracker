"""SQLAlchemy models. Money columns end in ``_minor`` and hold integer hundredths."""

import datetime as dt
from datetime import datetime

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    false,
)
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


class ImportBatch(Base):
    """One confirmed import: the statements read together and saved in one go."""

    __tablename__ = "import_batch"

    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime)
    file_names: Mapped[list[str]] = mapped_column(JSON)
    period_start: Mapped[dt.date | None] = mapped_column(Date)
    period_end: Mapped[dt.date | None] = mapped_column(Date)
    imported_count: Mapped[int]
    duplicate_count: Mapped[int] = mapped_column(default=0)


class Transaction(Base):
    """A transaction. The ``original_*`` columns never change (duplicate detection and revert);
    the effective columns are what every report reads. ``amount_minor`` is positive: the sign
    lives in ``type``."""

    __tablename__ = "transaction"
    __table_args__ = (
        Index("ix_transaction_date", "date"),
        Index("ix_transaction_merchant", "merchant"),
        Index("ix_transaction_category_id_date", "category_id", "date"),
        Index(
            "ix_transaction_original",
            "original_date",
            "original_amount_minor",
            "original_description",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    original_date: Mapped[dt.date] = mapped_column(Date)
    original_amount_minor: Mapped[int]
    original_description: Mapped[str] = mapped_column(String(512))
    original_type: Mapped[str] = mapped_column(String(16))
    date: Mapped[dt.date] = mapped_column(Date)
    amount_minor: Mapped[int]
    type: Mapped[str] = mapped_column(String(16))
    merchant: Mapped[str] = mapped_column(String(255))
    category_id: Mapped[int] = mapped_column(ForeignKey("category.id", ondelete="RESTRICT"))
    note: Mapped[str | None] = mapped_column(Text)
    edited: Mapped[bool] = mapped_column(Boolean, default=False)
    categorised_by: Mapped[str] = mapped_column(String(16), default="none")
    reviewed: Mapped[bool] = mapped_column(Boolean, default=False)
    hidden: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    import_batch_id: Mapped[int] = mapped_column(ForeignKey("import_batch.id", ondelete="CASCADE"))


class Budget(Base):
    """A category's optional monthly budget, in hundredths. At most one per category; it goes with
    the category."""

    __tablename__ = "budget"
    __table_args__ = (CheckConstraint("amount_minor > 0", name="ck_budget_amount_positive"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    category_id: Mapped[int] = mapped_column(
        ForeignKey("category.id", ondelete="CASCADE"), unique=True
    )
    amount_minor: Mapped[int]


class DismissedRecommendation(Base):
    """A recommendation or subscription the user marked "Not relevant". It stays hidden while the
    entry's amount equals ``amount_minor``. ``key`` is a merchant, a category id or ``fees``;
    there are no foreign keys, so a deleted category's dismissal is just never matched."""

    __tablename__ = "dismissed_recommendation"
    __table_args__ = (UniqueConstraint("kind", "key"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(32))
    key: Mapped[str] = mapped_column(String(255))
    amount_minor: Mapped[int]


class Flag(Base):
    """Why a transaction is on the Review page. One row per (transaction, reason code); ``params``
    holds the numbers the reason's wording needs (ints and strings only)."""

    __tablename__ = "flag"
    __table_args__ = (UniqueConstraint("transaction_id", "code"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    transaction_id: Mapped[int] = mapped_column(ForeignKey("transaction.id", ondelete="CASCADE"))
    code: Mapped[str] = mapped_column(String(32))
    params: Mapped[dict[str, int | str]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime)


class LearnedRule(Base):
    """A rule the user taught: a merchant name (exact) or a keyword (contained in the description).
    ``value`` is upper case and single-spaced."""

    __tablename__ = "learned_rule"
    __table_args__ = (UniqueConstraint("kind", "value"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(16))
    value: Mapped[str] = mapped_column(String(255))
    category_id: Mapped[int] = mapped_column(ForeignKey("category.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(UtcDateTime)


class MerchantAlias(Base):
    """A merchant the user renamed ("and future ones"). ``source_key`` is the old name upper-cased
    with spaces collapsed; ``target_name`` is the new name as typed."""

    __tablename__ = "merchant_alias"

    id: Mapped[int] = mapped_column(primary_key=True)
    source_key: Mapped[str] = mapped_column(String(255), unique=True)
    target_name: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(UtcDateTime)


class StarterRuleSetting(Base):
    """What the user changed about a shipped starter rule. No row: enabled, default category."""

    __tablename__ = "starter_rule_setting"

    rule_key: Mapped[str] = mapped_column(String(64), primary_key=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    category_id: Mapped[int | None] = mapped_column(
        ForeignKey("category.id", ondelete="SET NULL"), nullable=True
    )


class StatementLayout(Base):
    """What the user corrected for statements with this header row. NULL means no override."""

    __tablename__ = "statement_layout"

    id: Mapped[int] = mapped_column(primary_key=True)
    signature: Mapped[str] = mapped_column(String(512), unique=True)
    date_choice: Mapped[str | None] = mapped_column(String(8))
    has_balance_column: Mapped[bool | None] = mapped_column(Boolean)


class PendingImport(Base):
    """A parsed preview waiting for Import or Cancel. Only parsed rows are kept, never PDFs."""

    __tablename__ = "pending_import"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime)
    expires_at: Mapped[datetime] = mapped_column(UtcDateTime, index=True)
    payload: Mapped[dict[str, object]] = mapped_column(JSON)
