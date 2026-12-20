"""The Settings use cases against a real migrated SQLite database."""

import datetime as dt

import pytest
from sqlalchemy import select

from spend_tracker.db.models import Account, Category, ImportBatch, Transaction
from spend_tracker.domain.errors import InvalidAccountDetailsError
from spend_tracker.services import auth
from spend_tracker.services import settings as settings_service
from spend_tracker.services.session import Session
from tests.fakes.clock import FakeClock

PASSWORD = "correct-horse-1234"  # noqa: S105


def _account(
    session: Session, *, currency: str = "AUD", date_format: str = "DD/MM/YYYY", flag: bool = False
) -> None:
    auth.create_account(
        session,
        username="owner",
        password=PASSWORD,
        confirm_password=PASSWORD,
        currency=currency,
        date_format=date_format,
        date_format_set_by_user=flag,
    )


def _transactions(session: Session, clock: FakeClock, days: list[dt.date]) -> None:
    batch = ImportBatch(
        created_at=clock.now(), file_names=["a.pdf"], imported_count=len(days), duplicate_count=0
    )
    session.add(batch)
    session.flush()
    other = session.scalars(select(Category).where(Category.is_other)).one()
    for day in days:
        session.add(
            Transaction(
                original_date=day,
                original_amount_minor=1000,
                original_description="EXAMPLE SHOP",
                original_type="purchase",
                date=day,
                amount_minor=1000,
                type="purchase",
                merchant="Example Shop",
                category_id=other.id,
                import_batch_id=batch.id,
            )
        )
    session.commit()


def _stored(session: Session) -> Account:
    return session.scalars(select(Account)).one()


def test_the_view_without_transactions(db_session: Session) -> None:
    _account(db_session, currency="USD", date_format="MM/DD/YYYY")
    view = settings_service.get_settings(db_session)
    assert (view.username, view.currency, view.date_format) == ("owner", "USD", "MM/DD/YYYY")
    assert view.date_format_set_by_user is False
    assert (view.transaction_count, view.first_date, view.last_date) == (0, None, None)


def test_the_view_counts_transactions_and_finds_the_date_range(
    db_session: Session, fake_clock: FakeClock
) -> None:
    _account(db_session)
    days = [dt.date(2026, 11, 28), dt.date(2023, 12, 1), dt.date(2026, 1, 15)]
    _transactions(db_session, fake_clock, days)
    view = settings_service.get_settings(db_session)
    assert view.transaction_count == 3
    assert (view.first_date, view.last_date) == (dt.date(2023, 12, 1), dt.date(2026, 11, 28))


def test_update_display_stores_both_values(db_session: Session) -> None:
    _account(db_session)
    settings_service.update_display(
        db_session, currency="NZD", date_format="YYYY-MM-DD", date_format_set_by_user=False
    )
    account = _stored(db_session)
    assert (account.currency, account.date_format) == ("NZD", "YYYY-MM-DD")


def test_changing_the_display_never_changes_stored_transactions(
    db_session: Session, fake_clock: FakeClock
) -> None:
    _account(db_session)
    _transactions(db_session, fake_clock, [dt.date(2026, 4, 3)])
    settings_service.update_display(
        db_session, currency="JPY", date_format="MM/DD/YYYY", date_format_set_by_user=False
    )
    row = db_session.scalars(select(Transaction)).one()
    assert (row.amount_minor, row.date) == (1000, dt.date(2026, 4, 3))


@pytest.mark.parametrize(
    ("currency", "date_format", "errors"),
    [
        ("XXX", "DD/MM/YYYY", {"currency": "Choose a currency"}),
        ("AUD", "YY/MM/DD", {"date_format": "Choose a date format"}),
        ("", "", {"currency": "Choose a currency", "date_format": "Choose a date format"}),
    ],
)
def test_invalid_display_values_are_refused_and_nothing_changes(
    db_session: Session, currency: str, date_format: str, errors: dict[str, str]
) -> None:
    _account(db_session, currency="GBP")
    with pytest.raises(InvalidAccountDetailsError) as caught:
        settings_service.update_display(
            db_session, currency=currency, date_format=date_format, date_format_set_by_user=False
        )
    assert caught.value.field_errors == errors
    assert _stored(db_session).currency == "GBP"


@pytest.mark.parametrize(
    ("stored", "currency", "date_format", "submitted", "expected"),
    [
        (False, "USD", "MM/DD/YYYY", False, False),  # the prefilled suggestion stays automatic
        (False, "USD", "DD/MM/YYYY", False, True),  # a format that differs from the suggestion
        (False, "EUR", "DD/MM/YYYY", True, True),  # the browser reported a hand-made choice
        (True, "USD", "MM/DD/YYYY", False, True),  # once chosen by hand, it never reverts
        (True, "AUD", "DD/MM/YYYY", False, True),
    ],
)
def test_date_format_set_by_user_only_turns_on(
    db_session: Session,
    stored: bool,
    currency: str,
    date_format: str,
    submitted: bool,
    expected: bool,
) -> None:
    _account(db_session, flag=stored)
    settings_service.update_display(
        db_session,
        currency=currency,
        date_format=date_format,
        date_format_set_by_user=submitted,
    )
    assert _stored(db_session).date_format_set_by_user is expected
