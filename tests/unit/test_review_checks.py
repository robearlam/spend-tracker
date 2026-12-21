"""The unusual amount and new merchant checks of ``flag_batch`` (PRD Feature 5)."""

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date

import pytest
from sqlalchemy import event, select, update
from sqlalchemy.engine import Connection

from spend_tracker.db.models import Category, Flag, ImportBatch, Transaction
from spend_tracker.services import auth, review
from spend_tracker.services.session import Session
from tests.fakes.clock import FakeClock

# (date, merchant, amount_minor, type, category name)
Spec = tuple[date, str, int, str, str]


@pytest.fixture(autouse=True)
def account(db_session: Session) -> None:
    auth.create_account(
        db_session,
        username="owner",
        password="correct-horse-1234",  # noqa: S106
        confirm_password="correct-horse-1234",  # noqa: S106
        currency="AUD",
        date_format="DD/MM/YYYY",
        date_format_set_by_user=False,
    )


def _purchase(day: date, merchant: str, amount: int, category: str = "Groceries") -> Spec:
    return (day, merchant, amount, "purchase", category)


def _load(session: Session, specs: list[Spec]) -> int:
    """Insert ``specs`` as a new batch and return its id (no flags)."""
    batch = ImportBatch(created_at=FakeClock().now(), file_names=["a.pdf"], imported_count=0)
    session.add(batch)
    session.flush()
    categories = {c.name: c.id for c in session.scalars(select(Category))}
    for day, merchant, amount, kind, category in specs:
        session.add(
            Transaction(
                original_date=day,
                original_amount_minor=amount,
                original_description=merchant,
                original_type=kind,
                date=day,
                amount_minor=amount,
                type=kind,
                merchant=merchant,
                category_id=categories[category],
                categorised_by="rule",
                import_batch_id=batch.id,
            )
        )
    session.flush()
    return batch.id


def _history(session: Session, months: int = 5, amount: int = 5000) -> None:
    """Groceries purchases at one merchant, each month from January, on the 10th or the 25th
    alternately so the merchant is not billed monthly (the price-change check ignores it)."""
    _load(
        session,
        [
            _purchase(date(2026, month, 10 if month % 2 else 25), "EXAMPLE GROCER", amount)
            for month in range(1, months + 1)
        ],
    )


def _flags(session: Session) -> dict[tuple[str, date], dict[str, dict[str, int | str]]]:
    rows = session.execute(
        select(Transaction.merchant, Transaction.date, Flag.code, Flag.params).join(
            Flag, Flag.transaction_id == Transaction.id
        )
    )
    found: dict[tuple[str, date], dict[str, dict[str, int | str]]] = {}
    for merchant, day, code, params in rows:
        found.setdefault((merchant, day), {})[code] = params
    return found


def _flag(session: Session, batch: int) -> int:
    return review.flag_batch(session, FakeClock(), batch)


def test_a_purchase_over_three_times_the_median_is_flagged(db_session: Session) -> None:
    _history(db_session)
    batch = _load(db_session, [_purchase(date(2026, 6, 10), "EXAMPLE GROCER", 21000)])

    assert _flag(db_session, batch) == 1

    assert _flags(db_session) == {
        ("EXAMPLE GROCER", date(2026, 6, 10)): {
            "unusual_amount": {"category": "Groceries", "multiple": 3}
        }
    }


@pytest.mark.parametrize(("amount", "flagged"), [(15000, False), (15001, True)])
def test_exactly_three_times_the_median_is_not_flagged(
    db_session: Session, amount: int, flagged: bool
) -> None:
    _history(db_session)
    batch = _load(db_session, [_purchase(date(2026, 6, 10), "EXAMPLE GROCER", amount)])

    assert _flag(db_session, batch) == int(flagged)


def test_an_empty_window_flags_nothing(db_session: Session) -> None:
    _history(db_session)
    batch = _load(db_session, [_purchase(date(2026, 6, 10), "EXAMPLE GROCER", 90000, "Shopping")])

    assert _flag(db_session, batch) == 0


def test_purchases_older_than_twelve_months_are_not_in_the_median(db_session: Session) -> None:
    _load(
        db_session,
        [_purchase(date(2025, month, 10), "EXAMPLE GROCER", 100000) for month in range(1, 5)]
        + [_purchase(date(2026, month, 10), "EXAMPLE GROCER", 5000) for month in range(2, 6)],
    )
    batch = _load(db_session, [_purchase(date(2026, 6, 10), "EXAMPLE GROCER", 16000)])

    # Counting the four old $1,000 rows would lift the median to $525 and hide this one.
    assert _flag(db_session, batch) == 1


def test_earlier_rows_of_the_same_import_count_towards_the_median(db_session: Session) -> None:
    _history(db_session)
    batch = _load(
        db_session,
        [
            _purchase(date(2026, 6, 10), "EXAMPLE GROCER", 100),
            _purchase(date(2026, 6, 10), "EXAMPLE GROCER", 100),
            _purchase(date(2026, 6, 11), "EXAMPLE GROCER", 16000),
        ],
    )

    assert _flag(db_session, batch) == 1


@pytest.mark.parametrize("kind", ["refund", "repayment"])
def test_refunds_and_repayments_are_not_checked(db_session: Session, kind: str) -> None:
    _history(db_session)
    batch = _load(db_session, [(date(2026, 6, 10), "EXAMPLE REFUNDER", 90000, kind, "Groceries")])

    assert _flag(db_session, batch) == 0
    assert _flags(db_session) == {}


def test_nothing_is_flagged_without_three_months_of_history(db_session: Session) -> None:
    _load(db_session, [_purchase(date(2026, 1, 10), "EXAMPLE GROCER", 5000)])
    batch = _load(db_session, [_purchase(date(2026, 4, 9), "EXAMPLE NEW SHOP", 40000, "Shopping")])

    assert _flag(db_session, batch) == 0


def test_a_new_merchant_over_the_limit_is_flagged_with_history(db_session: Session) -> None:
    _history(db_session)
    batch = _load(
        db_session, [_purchase(date(2026, 6, 12), "EXAMPLE APPLIANCES", 40000, "Shopping")]
    )

    assert _flag(db_session, batch) == 1

    assert _flags(db_session) == {
        ("EXAMPLE APPLIANCES", date(2026, 6, 12)): {"new_merchant": {"threshold_minor": 15000}}
    }


@pytest.mark.parametrize(("amount", "flagged"), [(15000, False), (15001, True)])
def test_the_new_merchant_limit_is_strict(db_session: Session, amount: int, flagged: bool) -> None:
    _history(db_session)
    batch = _load(
        db_session, [_purchase(date(2026, 6, 12), "EXAMPLE APPLIANCES", amount, "Shopping")]
    )

    assert _flag(db_session, batch) == int(flagged)


def test_only_the_earliest_row_of_a_new_merchant_counts(db_session: Session) -> None:
    _history(db_session)
    batch = _load(
        db_session,
        [
            _purchase(date(2026, 6, 20), "EXAMPLE APPLIANCES", 50000, "Shopping"),
            _purchase(date(2026, 6, 12), "EXAMPLE APPLIANCES", 40000, "Shopping"),
            _purchase(date(2026, 6, 12), "EXAMPLE APPLIANCES", 45000, "Shopping"),
        ],
    )

    assert _flag(db_session, batch) == 1
    assert list(_flags(db_session)) == [("EXAMPLE APPLIANCES", date(2026, 6, 12))]
    first = db_session.scalars(select(Transaction).where(Transaction.amount_minor == 40000)).one()
    assert db_session.scalars(select(Flag.transaction_id)).all() == [first.id]


def test_a_merchant_known_from_an_older_batch_is_not_new(db_session: Session) -> None:
    _history(db_session)
    _load(db_session, [_purchase(date(2026, 2, 3), "EXAMPLE APPLIANCES", 20000, "Shopping")])
    batch = _load(
        db_session, [_purchase(date(2026, 6, 12), "EXAMPLE APPLIANCES", 40000, "Shopping")]
    )

    assert _flag(db_session, batch) == 0


def test_a_later_import_of_an_earlier_statement_does_not_make_a_newer_row_first(
    db_session: Session,
) -> None:
    _history(db_session)
    _load(db_session, [_purchase(date(2026, 6, 12), "EXAMPLE APPLIANCES", 40000, "Shopping")])
    batch = _load(
        db_session, [_purchase(date(2026, 6, 20), "EXAMPLE APPLIANCES", 40000, "Shopping")]
    )

    assert _flag(db_session, batch) == 0


def test_a_row_inside_the_first_three_months_is_not_checked_in_a_bulk_import(
    db_session: Session,
) -> None:
    batch = _load(
        db_session,
        [_purchase(date(2025, month, 10), "EXAMPLE GROCER", 5000) for month in range(1, 13)]
        + [_purchase(date(2025, 2, 14), "EXAMPLE FURNITURE", 40000, "Shopping")],
    )

    # 14 Feb is before 10 Apr, the first date with three months behind it.
    assert _flag(db_session, batch) == 0


def test_flagging_twice_adds_nothing_twice(db_session: Session) -> None:
    _history(db_session)
    batch = _load(
        db_session,
        [
            _purchase(date(2026, 6, 10), "EXAMPLE GROCER", 21000),
            _purchase(date(2026, 6, 12), "EXAMPLE APPLIANCES", 40000, "Shopping"),
        ],
    )

    assert _flag(db_session, batch) == 2
    assert _flag(db_session, batch) == 0
    assert len(db_session.scalars(select(Flag)).all()) == 2


def test_the_count_is_distinct_transactions(db_session: Session) -> None:
    _history(db_session)
    batch = _load(
        db_session, [_purchase(date(2026, 6, 12), "EXAMPLE APPLIANCES", 40000, "Shopping")]
    )
    db_session.execute(
        update(Transaction)
        .where(Transaction.import_batch_id == batch)
        .values(categorised_by="none")  # also uncategorised
    )

    assert _flag(db_session, batch) == 1
    assert len(db_session.scalars(select(Flag)).all()) == 2


def test_older_rows_are_not_rechecked_when_a_later_import_adds_history(
    db_session: Session,
) -> None:
    early = _load(
        db_session, [_purchase(date(2026, 1, 10), "EXAMPLE APPLIANCES", 40000, "Shopping")]
    )
    assert _flag(db_session, early) == 0
    _load(db_session, [_purchase(date(2026, 5, 10), "EXAMPLE GROCER", 5000)])
    later = _load(db_session, [_purchase(date(2026, 6, 1), "EXAMPLE GROCER", 5000)])

    _flag(db_session, later)

    assert _flags(db_session) == {}


def _series(session: Session, amount: int, months: int = 6, kind: str = "purchase") -> None:
    _load(
        session,
        [
            (date(2026, month, 5), "EXAMPLE STREAMING", amount, kind, "Shopping")
            for month in range(1, months + 1)
        ],
    )


def _price_flags(session: Session) -> list[dict[str, int | str]]:
    return list(session.scalars(select(Flag.params).where(Flag.code == "price_change")))


def test_a_recurring_payment_that_rose_is_flagged(db_session: Session) -> None:
    _series(db_session, 1699)
    batch = _load(db_session, [_purchase(date(2026, 7, 5), "EXAMPLE STREAMING", 1899, "Shopping")])

    assert _flag(db_session, batch) == 1

    assert _flags(db_session) == {
        ("EXAMPLE STREAMING", date(2026, 7, 5)): {"price_change": {"change_percent": 12}}
    }


def test_a_recurring_payment_that_fell_is_flagged_with_a_negative_percent(
    db_session: Session,
) -> None:
    _series(db_session, 1699)
    batch = _load(db_session, [_purchase(date(2026, 7, 5), "EXAMPLE STREAMING", 1500, "Shopping")])

    assert _flag(db_session, batch) == 1
    assert _price_flags(db_session) == [{"change_percent": -12}]


@pytest.mark.parametrize(("amount", "flagged"), [(1100, False), (900, False), (1101, True)])
def test_exactly_ten_percent_is_not_flagged(
    db_session: Session, amount: int, flagged: bool
) -> None:
    _series(db_session, 1000)
    batch = _load(
        db_session, [_purchase(date(2026, 7, 5), "EXAMPLE STREAMING", amount, "Shopping")]
    )

    _flag(db_session, batch)

    assert bool(_price_flags(db_session)) is flagged


def test_a_merchant_without_three_monthly_charges_is_not_recurring(db_session: Session) -> None:
    _load(db_session, [_purchase(date(2026, 1, 5), "EXAMPLE GROCER", 5000)])
    _series(db_session, 1699, months=2)
    batch = _load(db_session, [_purchase(date(2026, 7, 5), "EXAMPLE STREAMING", 1899, "Shopping")])

    _flag(db_session, batch)

    assert _price_flags(db_session) == []


def test_no_price_check_without_three_months_of_history(db_session: Session) -> None:
    _series(db_session, 1699, months=3)
    batch = _load(db_session, [_purchase(date(2026, 4, 4), "EXAMPLE STREAMING", 1899, "Shopping")])

    assert _flag(db_session, batch) == 0


def test_a_refund_in_the_series_is_ignored(db_session: Session) -> None:
    _series(db_session, 1699, months=3)
    _load(
        db_session,
        [
            (date(2026, 4, 5), "EXAMPLE STREAMING", 5000, "refund", "Shopping"),
            (date(2026, 5, 5), "EXAMPLE STREAMING", 1699, "purchase", "Shopping"),
        ],
    )
    batch = _load(
        db_session,
        [
            _purchase(date(2026, 6, 5), "EXAMPLE STREAMING", 1699, "Shopping"),
            (date(2026, 6, 6), "EXAMPLE STREAMING", 9999, "refund", "Shopping"),
        ],
    )

    # The refund breaks the monthly run (Mar 5 to May 5 is 61 days); the new refund is unchecked.
    assert _flag(db_session, batch) == 0


def test_a_price_change_is_added_once(db_session: Session) -> None:
    _series(db_session, 1699)
    batch = _load(db_session, [_purchase(date(2026, 7, 5), "EXAMPLE STREAMING", 1899, "Shopping")])

    assert _flag(db_session, batch) == 1
    assert _flag(db_session, batch) == 0
    assert len(_price_flags(db_session)) == 1


def test_a_price_change_that_is_also_unusual_counts_once(db_session: Session) -> None:
    _series(db_session, 1699)
    batch = _load(db_session, [_purchase(date(2026, 7, 5), "EXAMPLE STREAMING", 9000, "Shopping")])

    assert _flag(db_session, batch) == 1
    assert set(_flags(db_session)[("EXAMPLE STREAMING", date(2026, 7, 5))]) == {
        "unusual_amount",
        "price_change",
    }


def test_months_of_one_bulk_import_count_as_earlier_charges(db_session: Session) -> None:
    batch = _load(
        db_session,
        [
            _purchase(date(2026, month, 5), "EXAMPLE STREAMING", 1699 if month < 7 else 1899)
            for month in range(1, 8)
        ],
    )

    assert _flag(db_session, batch) == 1
    assert _flags(db_session) == {
        ("EXAMPLE STREAMING", date(2026, 7, 5)): {"price_change": {"change_percent": 12}}
    }


@contextmanager
def _count_statements(session: Session) -> Iterator[list[str]]:
    seen: list[str] = []

    def record(conn: Connection, *args: object) -> None:
        seen.append(str(args[0]))

    engine = session.get_bind()
    event.listen(engine, "before_cursor_execute", record)
    try:
        yield seen
    finally:
        event.remove(engine, "before_cursor_execute", record)


def _statements_for(session: Session, rows: int, tag: str) -> int:
    specs = [
        _purchase(date(2026, 6, 1 + number % 28), f"EXAMPLE SHOP {tag}{number % 7}", 1000 + number)
        for number in range(rows)
    ]
    specs.append(_purchase(date(2026, 6, 15), f"EXAMPLE APPLIANCES {tag}", 90000, "Shopping"))
    batch = _load(session, specs)
    with _count_statements(session) as seen:
        assert _flag(session, batch) == 1
    return len(seen)


def test_the_number_of_statements_does_not_grow_with_the_rows(db_session: Session) -> None:
    _history(db_session)

    small = _statements_for(db_session, 20, "A")
    large = _statements_for(db_session, 200, "B")

    assert large == small
