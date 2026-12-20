"""The account service against a real migrated SQLite database."""

import logging

import pytest
from argon2 import PasswordHasher
from sqlalchemy import select

from spend_tracker.db.models import Account, Category
from spend_tracker.domain.categories import DEFAULT_CATEGORIES
from spend_tracker.domain.errors import AccountExistsError, InvalidAccountDetailsError
from spend_tracker.services import auth
from spend_tracker.services.session import Session

PASSWORD = "correct-horse-1234"  # noqa: S105
SHORT = "short"
OTHER = "a-different-password-1"


def _create(session: Session, **overrides: object) -> auth.AccountSummary:
    details: dict[str, object] = {
        "username": "owner",
        "password": PASSWORD,
        "confirm_password": PASSWORD,
        "currency": "AUD",
        "date_format": "DD/MM/YYYY",
        "date_format_set_by_user": False,
    }
    details.update(overrides)
    return auth.create_account(session, **details)  # type: ignore[arg-type]  # test helper


def test_no_account_and_no_categories_before(db_session: Session) -> None:
    assert not auth.account_exists(db_session)
    assert db_session.scalars(select(Category)).all() == []


def test_the_password_is_stored_as_an_argon2id_hash(db_session: Session) -> None:
    _create(db_session)
    account = db_session.scalars(select(Account)).one()
    assert account.password_hash.startswith("$argon2id$")
    assert PASSWORD not in account.password_hash
    assert PasswordHasher().verify(account.password_hash, PASSWORD)


def test_the_summary_and_account_row(db_session: Session) -> None:
    summary = _create(db_session, username="  owner  ", currency="USD", date_format="MM/DD/YYYY")
    assert (summary.username, summary.currency, summary.date_format) == (
        "owner",
        "USD",
        "MM/DD/YYYY",
    )
    account = db_session.scalars(select(Account)).one()
    assert account.username == "owner"
    assert auth.account_exists(db_session)


def test_the_thirteen_default_categories_are_created_in_order(db_session: Session) -> None:
    _create(db_session)
    categories = db_session.scalars(select(Category).order_by(Category.sort_order)).all()
    assert [c.name for c in categories] == [d.name for d in DEFAULT_CATEGORIES]
    assert [c.colour_index for c in categories] == list(range(1, 14))
    assert [c.sort_order for c in categories] == list(range(1, 14))
    assert [c.name for c in categories if c.is_other] == ["Other"]


@pytest.mark.parametrize(
    ("overrides", "field", "message"),
    [
        ({"password": "short", "confirm_password": "short"}, "password", None),
        ({"confirm_password": "a-different-password-1"}, "confirm_password", None),
        ({"username": "   "}, "username", "Username is required"),
        ({"username": "x" * 65}, "username", "Username must be 64 characters or fewer"),
        ({"currency": "XXX"}, "currency", "Choose a currency"),
        ({"date_format": "YY/MM/DD"}, "date_format", "Choose a date format"),
    ],
)
def test_invalid_details_create_nothing(
    db_session: Session, overrides: dict[str, object], field: str, message: str | None
) -> None:
    with pytest.raises(InvalidAccountDetailsError) as caught:
        _create(db_session, **overrides)
    assert field in caught.value.field_errors
    if message:
        assert caught.value.field_errors[field] == message
    assert not auth.account_exists(db_session)
    assert db_session.scalars(select(Category)).all() == []


def test_exact_wording_of_password_errors(db_session: Session) -> None:
    with pytest.raises(InvalidAccountDetailsError) as short:
        _create(db_session, password=SHORT, confirm_password=SHORT)
    errors = short.value.field_errors
    assert errors["password"] == "Password must be at least 12 characters"  # noqa: S105
    with pytest.raises(InvalidAccountDetailsError) as mismatch:
        _create(db_session, confirm_password=OTHER)
    errors = mismatch.value.field_errors
    assert errors["confirm_password"] == "Passwords don't match"  # noqa: S105


def test_a_twelve_character_password_is_enough(db_session: Session) -> None:
    _create(db_session, password="x" * 12, confirm_password="x" * 12)
    assert auth.account_exists(db_session)


def test_all_field_errors_are_collected(db_session: Session) -> None:
    with pytest.raises(InvalidAccountDetailsError) as caught:
        _create(db_session, username="", password=SHORT, currency="XXX", date_format="")
    assert set(caught.value.field_errors) == {"username", "password", "currency", "date_format"}


def test_only_one_account_can_exist(db_session: Session) -> None:
    _create(db_session)
    with pytest.raises(AccountExistsError):
        _create(db_session, username="someone-else")
    assert len(db_session.scalars(select(Account)).all()) == 1
    assert len(db_session.scalars(select(Category)).all()) == 13


@pytest.mark.parametrize(
    ("currency", "date_format", "flag", "expected"),
    [
        ("USD", "MM/DD/YYYY", False, False),
        ("USD", "DD/MM/YYYY", False, True),
        ("USD", "MM/DD/YYYY", True, True),
        ("AUD", "DD/MM/YYYY", False, False),
    ],
)
def test_date_format_set_by_user(
    db_session: Session, currency: str, date_format: str, flag: bool, expected: bool
) -> None:
    _create(db_session, currency=currency, date_format=date_format, date_format_set_by_user=flag)
    account = db_session.scalars(select(Account)).one()
    assert account.date_format_set_by_user is expected


def test_the_log_has_no_username_or_password(
    db_session: Session, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.DEBUG):
        _create(db_session, username="distinctive-name")
    assert "distinctive-name" not in caplog.text
    assert PASSWORD not in caplog.text
