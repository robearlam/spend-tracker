"""The bulk changes (``services/bulk.py``): what they cover, change and refuse."""

import datetime as dt
from collections.abc import Callable
from dataclasses import replace

import pytest
from sqlalchemy import select

from spend_tracker.db.models import Category, Flag, ImportBatch, LearnedRule, Transaction
from spend_tracker.domain.errors import BulkStaleError
from spend_tracker.services import auth, bulk
from spend_tracker.services.session import Session

NOTHING = bulk.BulkSelection(
    ids=(),
    all_matching=False,
    date_from="",
    date_to="",
    search="",
    category="",
    kind="",
    total="",
)


@pytest.fixture(autouse=True)
def account(db_session: Session) -> None:
    """Creating the account seeds the default categories."""
    auth.create_account(
        db_session,
        username="owner",
        password="correct-horse-1234",  # noqa: S106
        confirm_password="correct-horse-1234",  # noqa: S106
        currency="AUD",
        date_format="DD/MM/YYYY",
        date_format_set_by_user=False,
    )


def _category(session: Session, name: str) -> int:
    return session.scalars(select(Category.id).where(Category.name == name)).one()


def _add(
    session: Session,
    merchant: str = "EXAMPLE CAFE",
    *,
    day: dt.date = dt.date(2026, 11, 2),
    category: str = "Other",
    kind: str = "purchase",
    categorised_by: str = "none",
    hidden: bool = False,
    flags: tuple[str, ...] = (),
) -> int:
    batch = session.scalars(select(ImportBatch)).first()
    if batch is None:
        batch = ImportBatch(
            created_at=dt.datetime(2026, 12, 1, tzinfo=dt.UTC),
            file_names=["rows.pdf"],
            imported_count=1,
            duplicate_count=0,
        )
        session.add(batch)
        session.flush()
    row = Transaction(
        original_date=day,
        original_amount_minor=500,
        original_description=merchant,
        original_type=kind,
        date=day,
        amount_minor=500,
        type=kind,
        merchant=merchant,
        category_id=_category(session, category),
        categorised_by=categorised_by,
        reviewed=False,
        hidden=hidden,
        import_batch_id=batch.id,
    )
    session.add(row)
    session.flush()
    for code in flags:
        session.add(
            Flag(
                transaction_id=row.id,
                code=code,
                params={},
                created_at=dt.datetime(2026, 12, 1, tzinfo=dt.UTC),
            )
        )
    session.commit()
    return row.id


def _state(session: Session) -> list[tuple[int, int, str, bool]]:
    session.expire_all()
    return [
        (row.id, row.category_id, row.categorised_by, row.reviewed)
        for row in session.scalars(select(Transaction).order_by(Transaction.id))
    ]


def _flags(session: Session) -> set[tuple[int, str]]:
    return {(row.transaction_id, row.code) for row in session.scalars(select(Flag))}


def _ticked(*ids: int) -> bulk.BulkSelection:
    return replace(NOTHING, ids=tuple(str(i) for i in ids))


def test_ticked_rows_get_the_category_and_nothing_else_changes(db_session: Session) -> None:
    groceries = _category(db_session, "Groceries")
    plain = _add(db_session, flags=("uncategorised", "new_merchant"))
    already = _add(db_session, category="Groceries", categorised_by="starter")
    repayment = _add(db_session, "PAYMENT - THANK YOU", kind="repayment")
    unticked = _add(db_session)

    result = bulk.assign_category(db_session, _ticked(plain, already, repayment), str(groceries))

    assert result == bulk.BulkResult(moved=2, skipped=1, category_id=groceries)
    other = _category(db_session, "Other")
    assert _state(db_session) == [
        (plain, groceries, "user", False),
        (already, groceries, "starter", False),
        (repayment, other, "none", False),
        (unticked, other, "none", False),
    ]
    assert _flags(db_session) == {(plain, "new_merchant")}
    assert db_session.scalars(select(LearnedRule)).all() == []


def test_choosing_other_for_an_uncategorised_row_keeps_its_flag(db_session: Session) -> None:
    other = _category(db_session, "Other")
    row = _add(db_session, flags=("uncategorised",))

    result = bulk.assign_category(db_session, _ticked(row), str(other))

    assert result == bulk.BulkResult(moved=1, skipped=0, category_id=other)
    assert _state(db_session) == [(row, other, "none", False)]
    assert _flags(db_session) == {(row, "uncategorised")}


def test_all_matching_covers_every_page_and_only_what_matches(db_session: Session) -> None:
    groceries = _category(db_session, "Groceries")
    other = _category(db_session, "Other")
    matching = [_add(db_session) for _ in range(60)]
    outside = [
        _add(db_session, day=dt.date(2026, 10, 31)),
        _add(db_session, day=dt.date(2026, 12, 1)),
        _add(db_session, "EXAMPLE HARDWARE"),
        _add(db_session, category="Shopping"),
        _add(db_session, kind="refund"),
        _add(db_session, hidden=True),
    ]
    before = {row[0]: row for row in _state(db_session)}
    selection = replace(
        NOTHING,
        all_matching=True,
        ids=("not read",),
        date_from="2026-11-01",
        date_to="2026-11-30",
        search=" cafe ",
        category=str(other),
        kind="purchase",
        total="60",
    )

    result = bulk.assign_category(db_session, selection, str(groceries))

    assert result == bulk.BulkResult(moved=60, skipped=0, category_id=groceries)
    after = {row[0]: row for row in _state(db_session)}
    assert [after[i] for i in matching] == [(i, groceries, "user", False) for i in matching]
    assert [after[i] for i in outside] == [before[i] for i in outside]


def test_all_matching_over_all_time(db_session: Session) -> None:
    groceries = _category(db_session, "Groceries")
    _add(db_session, day=dt.date(2020, 1, 1))
    _add(db_session, day=dt.date(2026, 11, 1))
    selection = replace(NOTHING, all_matching=True, total="2")

    result = bulk.assign_category(db_session, selection, str(groceries))

    assert result is not None
    assert result.moved == 2


REFUSED: list[dict[str, object]] = [
    {"ids": ("1", "999")},
    {"ids": ("1", "2")},  # 2 is hidden
    {"ids": ("1", "x")},
    {"ids": ("1", "-1")},
    {"ids": ("1", "1" * 19)},
    {"ids": ("1", "")},
    {"ids": ("1",), "date_from": "2026-13-01", "date_to": "2026-11-30"},
    {"ids": ("1",), "date_from": "2026-11-01"},
    {"ids": ("1",), "date_from": "2026-11-30", "date_to": "2026-11-01"},
    {"ids": ("1",), "category": "999"},
    {"ids": ("1",), "category": "x"},
    {"ids": ("1",), "kind": "transfer"},
    {"all_matching": True, "total": "2"},
    {"all_matching": True, "total": ""},
    {"all_matching": True, "total": "one"},
    {"all_matching": True, "total": "1", "kind": "transfer"},
]


@pytest.mark.parametrize("function", [bulk.count_selected, bulk.delete_selected])
@pytest.mark.parametrize("changes", REFUSED)
def test_counting_and_deleting_refuse_the_same_selections(
    db_session: Session,
    changes: dict[str, object],
    function: Callable[[Session, bulk.BulkSelection], int],
) -> None:
    _add(db_session)
    _add(db_session, hidden=True)
    before = _state(db_session)

    with pytest.raises(BulkStaleError):
        function(db_session, replace(NOTHING, **changes))  # type: ignore[arg-type]  # table of fields

    assert _state(db_session) == before


@pytest.mark.parametrize(
    "selection",
    [NOTHING, replace(NOTHING, all_matching=True, search="nothing like it", total="0")],
)
def test_deleting_nothing_selected_does_nothing(
    db_session: Session, selection: bulk.BulkSelection
) -> None:
    _add(db_session)
    before = _state(db_session)

    assert bulk.count_selected(db_session, selection) == 0
    assert bulk.delete_selected(db_session, selection) == 0
    assert _state(db_session) == before


def test_ticked_rows_are_deleted_with_their_flags_repayments_included(
    db_session: Session,
) -> None:
    flagged = _add(db_session, flags=("uncategorised", "new_merchant"))
    repayment = _add(db_session, "PAYMENT - THANK YOU", kind="repayment")
    kept = _add(db_session, flags=("uncategorised",))
    before = _state(db_session)

    assert bulk.count_selected(db_session, _ticked(flagged, repayment)) == 2
    assert _state(db_session) == before
    assert bulk.delete_selected(db_session, _ticked(flagged, repayment)) == 2

    db_session.rollback()  # it was committed
    assert [row[0] for row in _state(db_session)] == [kept]
    assert _flags(db_session) == {(kept, "uncategorised")}


def test_deleting_all_matching_covers_every_page_and_only_what_matches(
    db_session: Session,
) -> None:
    other = _category(db_session, "Other")
    for _ in range(60):
        _add(db_session, flags=("uncategorised",))
    outside = [
        _add(db_session, day=dt.date(2026, 10, 31)),
        _add(db_session, day=dt.date(2026, 12, 1)),
        _add(db_session, "EXAMPLE HARDWARE"),
        _add(db_session, category="Shopping"),
        _add(db_session, kind="refund"),
        _add(db_session, hidden=True),
    ]
    selection = replace(
        NOTHING,
        all_matching=True,
        date_from="2026-11-01",
        date_to="2026-11-30",
        search=" cafe ",
        category=str(other),
        kind="purchase",
        total="60",
    )

    assert bulk.delete_selected(db_session, selection) == 60

    assert [row[0] for row in _state(db_session)] == outside
    assert _flags(db_session) == set()


@pytest.mark.parametrize("changes", REFUSED)
def test_a_selection_that_no_longer_fits_is_refused(
    db_session: Session, changes: dict[str, object]
) -> None:
    _add(db_session)
    _add(db_session, hidden=True)
    before = _state(db_session)
    groceries = str(_category(db_session, "Groceries"))

    with pytest.raises(BulkStaleError):
        bulk.assign_category(db_session, replace(NOTHING, **changes), groceries)  # type: ignore[arg-type]  # table of fields

    assert _state(db_session) == before


@pytest.mark.parametrize("category", ["x", "999", "\u00b2"])
def test_an_unusable_category_choice_is_refused(db_session: Session, category: str) -> None:
    row = _add(db_session)
    before = _state(db_session)

    with pytest.raises(BulkStaleError):
        bulk.assign_category(db_session, _ticked(row), category)

    assert _state(db_session) == before


@pytest.mark.parametrize(
    ("selection", "category"),
    [
        (NOTHING, "1"),
        (replace(NOTHING, ids=("1",)), ""),
        (replace(NOTHING, all_matching=True, total="1"), ""),
        (replace(NOTHING, all_matching=True, search="nothing like it", total="0"), "1"),
    ],
)
def test_without_rows_or_a_category_nothing_happens(
    db_session: Session, selection: bulk.BulkSelection, category: str
) -> None:
    _add(db_session)
    before = _state(db_session)

    assert bulk.assign_category(db_session, selection, category) is None
    assert _state(db_session) == before
