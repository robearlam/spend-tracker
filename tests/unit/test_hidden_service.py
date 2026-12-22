"""Hiding (ADR-011): only ``hidden`` changes, and a hidden row still counts where it must."""

from datetime import date

import pytest
from sqlalchemy import func, select

from spend_tracker.db.models import Category, Flag, ImportBatch, LearnedRule, Transaction
from spend_tracker.db.repositories import flags as flag_queries
from spend_tracker.db.repositories import transactions as tx_queries
from spend_tracker.domain.errors import TransactionNotFoundError
from spend_tracker.domain.merchant import merchant_key
from spend_tracker.domain.thresholds import TRANSACTIONS_PAGE_SIZE
from spend_tracker.services import auth, categories, hidden, imports, merchants, review, rules
from spend_tracker.services.session import Session
from tests.fakes.clock import FakeClock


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


@pytest.fixture
def batch(db_session: Session) -> int:
    record = ImportBatch(created_at=FakeClock().now(), file_names=["a.pdf"], imported_count=2)
    db_session.add(record)
    db_session.commit()
    return record.id


def _category_id(session: Session, name: str) -> int:
    return session.scalars(select(Category.id).where(Category.name == name)).one()


def _row(
    session: Session,
    batch: int,
    day: int,
    *,
    merchant: str = "Acme Widgets",
    category: str = "Shopping",
    flagged: bool = False,
    reviewed: bool = False,
) -> Transaction:
    row = Transaction(
        original_date=date(2026, 11, day),
        original_amount_minor=4500,
        original_description=merchant.upper(),
        original_type="purchase",
        date=date(2026, 11, day),
        amount_minor=4500,
        type="purchase",
        merchant=merchant,
        category_id=_category_id(session, category),
        import_batch_id=batch,
        note="spare part",
        reviewed=reviewed,
    )
    session.add(row)
    session.flush()
    if flagged:
        session.add(
            Flag(
                transaction_id=row.id,
                code="uncategorised",
                params={},
                created_at=FakeClock().now(),
            )
        )
    session.commit()
    return row


def _flags(session: Session) -> int:
    return session.scalar(select(func.count()).select_from(Flag)) or 0


def _values(row: Transaction) -> dict[str, object]:
    return {column.key: getattr(row, column.key) for column in Transaction.__table__.columns}


def test_hiding_changes_only_hidden(db_session: Session, batch: int) -> None:
    row = _row(db_session, batch, 5, flagged=True)
    before = _values(row)

    assert hidden.hide(db_session, [row.id]) == 1

    db_session.expire_all()
    assert _values(row) == {**before, "hidden": True}
    assert _flags(db_session) == 1
    assert db_session.scalars(select(LearnedRule)).all() == []


def test_hiding_counts_only_the_visible_ids(db_session: Session, batch: int) -> None:
    first = _row(db_session, batch, 5)
    second = _row(db_session, batch, 6)
    hidden.hide(db_session, [first.id])

    assert hidden.hide(db_session, [first.id, second.id, 999]) == 1


@pytest.mark.parametrize("ids", [[], [999]])
def test_hiding_nothing_visible_is_not_found(db_session: Session, ids: list[int]) -> None:
    with pytest.raises(TransactionNotFoundError):
        hidden.hide(db_session, ids)


def test_a_hidden_transaction_cannot_be_hidden_again(db_session: Session, batch: int) -> None:
    row = _row(db_session, batch, 5)
    hidden.hide(db_session, [row.id])

    with pytest.raises(TransactionNotFoundError):
        hidden.hide(db_session, [row.id])


def _as_refund(session: Session, row: Transaction, amount_minor: int) -> None:
    row.type = "refund"
    row.amount_minor = amount_minor
    session.commit()


@pytest.mark.parametrize(
    ("kinds", "total"),
    [
        (("purchase",), 4500),
        (("refund",), -1500),
        (("purchase", "refund", "purchase"), 7500),
    ],
)
def test_hide_rows_reports_what_it_hid(
    db_session: Session, batch: int, kinds: tuple[str, ...], total: int
) -> None:
    rows = [_row(db_session, batch, 5 + index) for index in range(len(kinds))]
    for row, kind in zip(rows, kinds, strict=True):
        if kind == "refund":
            _as_refund(db_session, row, 1500)

    result = hidden.hide_rows(db_session, [row.id for row in reversed(rows)])

    assert result == hidden.HideResult(
        transaction_ids=tuple(row.id for row in rows),
        key=merchant_key("Acme Widgets"),
        merchant="Acme Widgets",
        description="ACME WIDGETS",
        total_minor=total,
    )


def test_hide_rows_words_the_newest_row_and_leaves_out_what_was_already_hidden(
    db_session: Session, batch: int
) -> None:
    newest = _row(db_session, batch, 9, merchant="Bolt Co")
    older = _row(db_session, batch, 5)
    gone = _row(db_session, batch, 6)
    hidden.hide(db_session, [gone.id])

    result = hidden.hide_rows(db_session, [newest.id, gone.id, older.id, 999])

    assert result.transaction_ids == (older.id, newest.id)
    assert (result.merchant, result.description, result.total_minor) == (
        "Bolt Co",
        "BOLT CO",
        9000,
    )


def test_unhiding_changes_only_hidden_and_only_the_given_ids(
    db_session: Session, batch: int
) -> None:
    earlier = _row(db_session, batch, 5)
    row = _row(db_session, batch, 6, flagged=True)
    before = _values(row)
    hidden.hide(db_session, [earlier.id])
    hidden.hide(db_session, [row.id])

    assert hidden.unhide(db_session, [row.id, 999]) == 1

    db_session.expire_all()
    assert _values(row) == before
    assert earlier.hidden is True
    assert _flags(db_session) == 1
    assert db_session.scalars(select(LearnedRule)).all() == []


@pytest.mark.parametrize("ids", ["none", "unknown", "visible"])
def test_unhiding_nothing_hidden_is_not_found(db_session: Session, batch: int, ids: str) -> None:
    row = _row(db_session, batch, 5)
    wanted = {"none": [], "unknown": [999], "visible": [row.id]}[ids]

    with pytest.raises(TransactionNotFoundError):
        hidden.unhide(db_session, wanted)


def test_review_actions_do_not_find_hidden_transactions(db_session: Session, batch: int) -> None:
    clock = FakeClock()
    open_row = _row(db_session, batch, 5, flagged=True)
    done = _row(db_session, batch, 6, flagged=True, reviewed=True)
    hidden.hide(db_session, [open_row.id, done.id])

    with pytest.raises(TransactionNotFoundError):
        review.update_card(
            db_session,
            clock,
            open_row.id,
            category_id=None,
            note="x",
            reviewed=True,
            remember_rule=False,
            rule_keyword="",
        )
    with pytest.raises(TransactionNotFoundError):
        review.update_group(
            db_session,
            clock,
            [open_row.id],
            category_id=None,
            note="x",
            reviewed=True,
            remember_rule=False,
            rule_keyword="",
        )
    with pytest.raises(TransactionNotFoundError):
        review.undo_group(db_session, [done.id])
    with pytest.raises(TransactionNotFoundError):
        review.undo_reviewed(db_session, done.id)
    with pytest.raises(TransactionNotFoundError):
        review.card_of(db_session, "AUD", [open_row.id])


def test_a_group_with_a_hidden_member_acts_on_the_rest(db_session: Session, batch: int) -> None:
    gone = _row(db_session, batch, 5, flagged=True)
    kept = _row(db_session, batch, 6, flagged=True)
    hidden.hide(db_session, [gone.id])

    result = review.update_group(
        db_session,
        FakeClock(),
        [gone.id, kept.id],
        category_id=None,
        note="checked",
        reviewed=True,
        remember_rule=False,
        rule_keyword="",
    )

    db_session.expire_all()
    assert result.transaction_ids == (kept.id,)
    assert (gone.reviewed, gone.note) == (False, "spare part")
    assert (kept.reviewed, kept.note) == (True, "checked")


def test_the_flag_checks_leave_a_hidden_row_of_the_batch_out(
    db_session: Session, batch: int
) -> None:
    """No flow checks a batch that already holds a hidden row, so this is asked directly."""
    gone = _row(db_session, batch, 5)
    kept = _row(db_session, batch, 6)
    hidden.hide(db_session, [gone.id])

    assert flag_queries.uncategorised_ids(db_session, batch) == [kept.id]
    assert [row.id for row in flag_queries.batch_purchases(db_session, batch)] == [kept.id]


# -- the "Show hidden" list ----------------------------------------------------------------------


def test_list_hidden_holds_only_hidden_rows_newest_date_then_newest_id(
    db_session: Session, batch: int
) -> None:
    early = _row(db_session, batch, 3)
    tie_first = _row(db_session, batch, 9, merchant="Bolt Co", category="Groceries")
    tie_second = _row(db_session, batch, 9)
    _row(db_session, batch, 12)  # stays visible
    hidden.hide(db_session, [early.id, tie_first.id, tie_second.id])

    listing = hidden.list_hidden(db_session, 1)

    assert [row.id for row in listing.rows] == [tie_second.id, tie_first.id, early.id]
    assert listing.pagination.total == 3
    bolt = listing.rows[1]
    assert (bolt.date, bolt.description, bolt.amount_minor, bolt.type, bolt.category_name) == (
        date(2026, 11, 9),
        "BOLT CO",
        4500,
        "purchase",
        "Groceries",
    )


@pytest.mark.parametrize(
    ("asked", "page", "count"),
    [(1, 1, TRANSACTIONS_PAGE_SIZE), (2, 2, 1), (0, 1, TRANSACTIONS_PAGE_SIZE), (99, 2, 1)],
)
def test_list_hidden_pages_and_clamps(
    db_session: Session, batch: int, asked: int, page: int, count: int
) -> None:
    rows = [_row(db_session, batch, 5) for _ in range(TRANSACTIONS_PAGE_SIZE + 1)]
    hidden.hide(db_session, [row.id for row in rows])

    listing = hidden.list_hidden(db_session, asked)

    assert (listing.pagination.page, listing.pagination.page_count) == (page, 2)
    assert len(listing.rows) == count


def test_list_hidden_with_nothing_hidden_is_empty(db_session: Session, batch: int) -> None:
    _row(db_session, batch, 5)

    listing = hidden.list_hidden(db_session, 3)

    assert listing.rows == []
    assert (listing.pagination.page, listing.pagination.total) == (1, 0)


# -- hidden rows are still included --------------------------------------------------------------


def test_a_hidden_row_is_still_a_duplicate(db_session: Session, batch: int) -> None:
    row = _row(db_session, batch, 5)
    hidden.hide(db_session, [row.id])

    counts = tx_queries.original_row_counts(db_session, date(2026, 11, 1), date(2026, 11, 30))

    assert counts == [(date(2026, 11, 5), 4500, "ACME WIDGETS", 1)]


def test_deleting_an_import_counts_and_deletes_hidden_rows(db_session: Session, batch: int) -> None:
    row = _row(db_session, batch, 5)
    _row(db_session, batch, 6)
    hidden.hide(db_session, [row.id])

    assert imports.get_delete_import_prompt(db_session, batch).transaction_count == 2
    assert imports.delete_import(db_session, batch) == 2
    assert db_session.scalar(select(func.count(Transaction.id))) == 0


def test_a_category_delete_counts_and_moves_hidden_rows(db_session: Session, batch: int) -> None:
    row = _row(db_session, batch, 5)
    hidden.hide(db_session, [row.id])
    shopping = _category_id(db_session, "Shopping")
    groceries = _category_id(db_session, "Groceries")

    assert categories.delete_prompt(db_session, shopping).transaction_count == 1
    categories.delete_category(db_session, shopping, groceries)

    db_session.expire_all()
    assert (row.category_id, row.hidden) == (groceries, True)


def test_a_merchant_rename_counts_and_renames_hidden_rows(db_session: Session, batch: int) -> None:
    row = _row(db_session, batch, 5)
    hidden.hide(db_session, [row.id])

    assert merchants.count_for_merchant(db_session, "Acme Widgets") == 1
    assert merchants.rename_all(db_session, FakeClock(), "Acme Widgets", "Acme") == 1
    db_session.commit()

    db_session.expire_all()
    assert (row.merchant, row.hidden) == ("Acme", True)


def test_a_learned_rule_moves_hidden_rows_sweeps_their_flag_and_counts_them(
    db_session: Session, batch: int
) -> None:
    gone = _row(db_session, batch, 5, flagged=True)
    chosen = _row(db_session, batch, 6)
    hidden.hide(db_session, [gone.id])
    groceries = _category_id(db_session, "Groceries")

    change = rules.set_user_category(
        db_session,
        FakeClock(),
        chosen,
        groceries,
        remember_rule=True,
        keyword="",
        merchant_before=chosen.merchant,
    )
    db_session.commit()

    db_session.expire_all()
    assert change.moved == 1
    assert (gone.category_id, gone.categorised_by, gone.hidden) == (groceries, "learned", True)
    assert _flags(db_session) == 0
    [rule] = rules.list_rules(db_session, search="", source="yours", page=1).rows
    assert rule.matches == 2
