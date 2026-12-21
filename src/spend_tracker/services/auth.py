"""Account use cases."""

import logging
import threading
from dataclasses import dataclass

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from spend_tracker.db.models import Account, Category, LoginAttempt, UserSession
from spend_tracker.domain.categories import DEFAULT_CATEGORIES, OTHER_KEY
from spend_tracker.domain.currencies import DATE_FORMATS, default_date_format, is_currency
from spend_tracker.domain.errors import (
    AccountExistsError,
    IncorrectPasswordError,
    InvalidAccountDetailsError,
    InvalidCredentialsError,
    LockedOutError,
    NoAccountError,
    PasswordMismatchError,
    PasswordTooLongError,
    PasswordTooShortError,
)
from spend_tracker.domain.lockout import RETENTION, is_locked
from spend_tracker.domain.thresholds import (
    MAX_PASSWORD_LENGTH,
    MAX_USERNAME_LENGTH,
    MIN_PASSWORD_LENGTH,
)
from spend_tracker.services import sessions
from spend_tracker.services.ports import Clock

logger = logging.getLogger(__name__)

_hasher = PasswordHasher()  # argon2id with the library's defaults

# Verified against when the username is unknown, so both failures cost about the same.
_DUMMY_HASH = _hasher.hash("not-a-real-password")

# Serialises the lockout check with recording the attempt (one process serves the one user).
_attempt_lock = threading.Lock()

# Serialises the first-run account check with its insert.
_setup_lock = threading.Lock()


@dataclass(frozen=True, slots=True)
class AccountSummary:
    username: str
    currency: str
    date_format: str


def account_exists(session: Session) -> bool:
    return session.scalar(select(func.count()).select_from(Account)) != 0


def _password_matches(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


def login(session: Session, clock: Clock, username: str, password: str) -> sessions.NewSession:
    """Check the credentials and start a session.

    Raises ``LockedOutError`` while login is locked (without checking the password or recording
    anything) and ``InvalidCredentialsError`` for a wrong username or password.
    """
    now = clock.now()
    # The check and the recording of this attempt happen together under one lock, before the slow
    # password check, so concurrent requests cannot all pass the check before any is counted.
    # The attempt is recorded as a failure and removed again if the password turns out right.
    with _attempt_lock:
        session.execute(delete(LoginAttempt).where(LoginAttempt.attempted_at <= now - RETENTION))
        failures = list(
            session.scalars(select(LoginAttempt.attempted_at).order_by(LoginAttempt.attempted_at))
        )
        if is_locked(failures, now):
            session.commit()
            logger.warning("Login refused while locked")
            raise LockedOutError
        attempt = LoginAttempt(attempted_at=now)
        session.add(attempt)
        session.commit()
        attempt_id = attempt.id

    if len(password) > MAX_PASSWORD_LENGTH:
        # No password this long was ever accepted, so skip the slow hash. It stays a counted
        # failure: an over-long guess is not a free way to probe the lockout.
        logger.warning("Failed login attempt")
        raise PasswordTooLongError

    account = session.scalars(select(Account).where(Account.username == username.strip())).first()
    if account is None:
        _password_matches(_DUMMY_HASH, password)
        matched = False
    else:
        matched = _password_matches(account.password_hash, password)
    if account is None or not matched:
        logger.warning("Failed login attempt")
        raise InvalidCredentialsError

    session.execute(delete(LoginAttempt).where(LoginAttempt.id == attempt_id))
    if _hasher.check_needs_rehash(account.password_hash):
        account.password_hash = _hasher.hash(password)
    # Sessions idle past the limit are never used again; start() commits this with the new one.
    sessions.prune_expired(session, clock)
    return sessions.start(session, clock, account.id)


def validate_new_password(password: str, confirm: str) -> None:
    """Raise ``PasswordTooShortError``, ``PasswordTooLongError``, else ``PasswordMismatchError``."""
    if len(password) < MIN_PASSWORD_LENGTH:
        raise PasswordTooShortError
    if len(password) > MAX_PASSWORD_LENGTH:
        raise PasswordTooLongError
    if password != confirm:
        raise PasswordMismatchError


def _validate(
    *, username: str, password: str, confirm_password: str, currency: str, date_format: str
) -> None:
    errors: dict[str, str] = {}
    if not username.strip():
        errors["username"] = "Username is required"
    elif len(username.strip()) > MAX_USERNAME_LENGTH:
        errors["username"] = f"Username must be {MAX_USERNAME_LENGTH} characters or fewer"
    try:
        validate_new_password(password, confirm_password)
    except (PasswordTooShortError, PasswordTooLongError) as error:
        errors["password"] = error.message
    except PasswordMismatchError as error:
        errors["confirm_password"] = error.message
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
    password_hash = _hasher.hash(password)
    # The check, the inserts and the commit happen under one lock, so two simultaneous set-ups end
    # as one account. A second process is caught by the database's unique username instead.
    with _setup_lock:
        if account_exists(session):
            raise AccountExistsError
        session.add(
            Account(
                username=username,
                password_hash=password_hash,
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
        try:
            session.commit()
        except IntegrityError as error:
            session.rollback()
            raise AccountExistsError from error
    logger.info("Account created")
    return AccountSummary(username=username, currency=currency, date_format=date_format)


def _the_account(session: Session) -> Account | None:
    return session.scalars(select(Account)).first()


def account_username(session: Session) -> str | None:
    """The one account's username, or None before it exists."""
    account = _the_account(session)
    return account.username if account is not None else None


def change_password(
    session: Session, current_session_id: int, current: str, new: str, confirm: str
) -> None:
    """Change the password from Settings: check the current one, then the new one.

    Every other login session ends; ``current_session_id`` stays. A wrong current password is not
    a login attempt, so it does not count toward the lockout.
    """
    account = _the_account(session)
    if account is None:
        raise NoAccountError
    if not _password_matches(account.password_hash, current):
        raise IncorrectPasswordError
    validate_new_password(new, confirm)
    account.password_hash = _hasher.hash(new)
    # end_all commits once: the new hash and the other sessions' deletion land together.
    sessions.end_all(session, except_id=current_session_id)
    logger.info("Password changed")


def reset_password(session: Session, new: str, confirm: str) -> str:
    """Set a new password from the command line; returns the account's username.

    Clears the lockout and ends every login session.
    """
    account = _the_account(session)
    if account is None:
        raise NoAccountError
    validate_new_password(new, confirm)
    account.password_hash = _hasher.hash(new)
    session.execute(delete(LoginAttempt))
    session.execute(delete(UserSession))
    session.commit()
    logger.info("Password reset")
    return account.username
