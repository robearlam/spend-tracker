"""Account use cases."""

import logging
from dataclasses import dataclass

from argon2 import PasswordHasher
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from spend_tracker.db.models import Account, Category
from spend_tracker.domain.categories import DEFAULT_CATEGORIES, OTHER_KEY
from spend_tracker.domain.currencies import DATE_FORMATS, default_date_format, is_currency
from spend_tracker.domain.errors import (
    AccountExistsError,
    InvalidAccountDetailsError,
    PasswordMismatchError,
    PasswordTooShortError,
)
from spend_tracker.domain.thresholds import MAX_USERNAME_LENGTH, MIN_PASSWORD_LENGTH

logger = logging.getLogger(__name__)

_hasher = PasswordHasher()  # argon2id with the library's defaults


@dataclass(frozen=True, slots=True)
class AccountSummary:
    username: str
    currency: str
    date_format: str


def account_exists(session: Session) -> bool:
    return session.scalar(select(func.count()).select_from(Account)) != 0


def _validate(
    *, username: str, password: str, confirm_password: str, currency: str, date_format: str
) -> None:
    errors: dict[str, str] = {}
    if not username.strip():
        errors["username"] = "Username is required"
    elif len(username.strip()) > MAX_USERNAME_LENGTH:
        errors["username"] = f"Username must be {MAX_USERNAME_LENGTH} characters or fewer"
    if len(password) < MIN_PASSWORD_LENGTH:
        errors["password"] = PasswordTooShortError().message
    elif password != confirm_password:
        errors["confirm_password"] = PasswordMismatchError().message
    if not is_currency(currency):
        errors["currency"] = "Choose a currency"
    if date_format not in DATE_FORMATS:
        errors["date_format"] = "Choose a date format"
    if errors:
        raise InvalidAccountDetailsError(errors)


def create_account(
    session: Session,
    *,
    username: str,
    password: str,
    confirm_password: str,
    currency: str,
    date_format: str,
    date_format_set_by_user: bool,
) -> AccountSummary:
    """Create the one account and the default categories. Raises ``AccountExistsError`` if any."""
    if account_exists(session):
        raise AccountExistsError
    _validate(
        username=username,
        password=password,
        confirm_password=confirm_password,
        currency=currency,
        date_format=date_format,
    )
    username = username.strip()
    # A format that differs from the currency's suggestion was chosen on purpose.
    chosen_by_hand = date_format_set_by_user or date_format != default_date_format(currency)
    session.add(
        Account(
            username=username,
            password_hash=_hasher.hash(password),
            currency=currency,
            date_format=date_format,
            date_format_set_by_user=chosen_by_hand,
        )
    )
    for position, default in enumerate(DEFAULT_CATEGORIES, start=1):
        session.add(
            Category(
                name=default.name,
                name_key=default.name.lower(),
                colour_index=position,
                sort_order=position,
                is_other=default.key == OTHER_KEY,
            )
        )
    session.commit()
    logger.info("Account created")
    return AccountSummary(username=username, currency=currency, date_format=date_format)
