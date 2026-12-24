"""Deleting from Review: the question and the delete (ADR-012)."""

import logging
from datetime import date

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from spend_tracker.db.models import Category, Flag, ImportBatch, LearnedRule, Transaction
from spend_tracker.db.repositories import transactions as queries
from spend_tracker.domain.errors import TransactionNotFoundError
from spend_tracker.services import auth, review
from tests.fakes.clock import FakeClock


@pytest.fixture
def batch(db_session: Session) -> int:
    auth.create_account(
        db_session,
        username="owner",
        password="correct-horse-1234",  # noqa: S106
        confirm_password="correct-horse-1234",  # noqa: S106
        currency="AUD",
        date_format="DD/MM/YYYY",
        date_format_set_by_user=False,
    )
    row = ImportBatch(created_at=FakeClock().now(), file_names=["a.pdf"], imported_count=0)
    db_session.add(row)
    db_session.commit()
    return row.id


def _add(
    session: Session,
    batch: int,
    merchant: str,
    day: int,
    *,
    amount: int = 1000,
    kind: str = "purchase",
    reviewed: bool = False,
    flagged: bool = True,
    hidden: bool = False,
) -> Transaction:
    when = date(2026, 11, day)
    row = Transaction(
        import_batch_id=batch,
        date=when,
        original_date=when,
        original_description=merchant,
        original_amount_minor=amount,
        original_type=kind,
        merchant=merchant,
        amount_minor=amount,
        type=kind,
        category_id=session.scalars(select(Category.id).where(Category.name == "Shopping")).one(),
        categorised_by="none",
        reviewed=reviewed,
        hidden=hidden,
    )
    session.add(row)
    session.flush()
    if flagged:
        session.add(
            Flag(
                transaction_id=row.id, code="uncategorised", params={}, created_at=FakeClock().now()
            )
        )
    session.commit()
    return row


def _ids(session: Session) -> list[int]:
    return list(session.scalars(select(Transaction.id).order_by(Transaction.id)))


def _flagged(session: Session) -> list[int]:
    return list(session.scalars(select(Flag.transaction_id).order_by(Flag.transaction_id)))


def test_delete_visible_takes_the_flags_and_leaves_hidden_and_unknown_ids(
    db_session: Session, batch: int
) -> None:
    gone = _add(db_session, batch, "ALPHA", 1).id
    hidden = _add(db_session, batch, "BRAVO", 2, hidden=True).id
    kept = _add(db_session, batch, "CHARLIE", 3).id

    assert queries.delete_visible(db_session, [gone, hidden, 9999]) == 1
    db_session.commit()

    assert _ids(db_session) == [hidden, kept]
    assert _flagged(db_session) == [hidden, kept]


def test_delete_visible_works_across_chunks(db_session: Session, batch: int) -> None:
    first = _add(db_session, batch, "ALPHA", 1).id
    last = _add(db_session, batch, "BRAVO", 2).id
    ids = [first, *range(10_000, 11_000), last]

    assert queries.delete_visible(db_session, ids) == 2


def test_the_question_about_one_row_of_a_group_names_the_group_card(
    db_session: Session, batch: int
) -> None:
    old = _add(db_session, batch, "Acme", 1, amount=500, kind="refund")
    new = _add(db_session, batch, "ACME", 2)
    single = _add(db_session, batch, "BRAVO", 3)

    one = review.delete_question(db_session, [old.id])
    both = review.delete_question(db_session, [new.id, old.id])

    assert one.element_id.startswith("review-group-")
    assert (one.count, one.description, one.date, one.amount_minor, one.type) == (
        1,
        "Acme",
        date(2026, 11, 1),
        500,
        "refund",
    )
    assert (both.count, both.merchant, both.transaction_ids) == (2, "ACME", (old.id, new.id))
    assert both.element_id == one.element_id
    assert review.delete_question(db_session, [single.id]).element_id == f"review-card-{single.id}"
    assert len(_ids(db_session)) == 3


def test_the_question_drops_stale_ids(db_session: Session, batch: int) -> None:
    open_one = _add(db_session, batch, "ALPHA", 1)
    done = _add(db_session, batch, "ALPHA", 2, reviewed=True)

    question = review.delete_question(db_session, [open_one.id, done.id, 9999])

    assert question.transaction_ids == (open_one.id,)
    with pytest.raises(TransactionNotFoundError):
        review.delete_question(db_session, [done.id, 9999])


def test_only_open_transactions_are_deleted_and_the_total_subtracts_refunds(
    db_session: Session, batch: int, caplog: pytest.LogCaptureFixture
) -> None:
    bought = _add(db_session, batch, "ALPHA", 1, amount=1200).id
    refunded = _add(db_session, batch, "ALPHA", 2, amount=500, kind="refund").id
    left = [
        _add(db_session, batch, "ALPHA", 3, reviewed=True).id,
        _add(db_session, batch, "ALPHA", 4, hidden=True).id,
        _add(db_session, batch, "ALPHA", 5, flagged=False).id,
    ]

    with caplog.at_level(logging.INFO, logger="spend_tracker"):
        result = review.delete_rows(db_session, [bought, refunded, *left, 9999])

    assert (result.key, result.merchant, result.count, result.total_minor) == (
        "ALPHA",
        "ALPHA",
        2,
        700,
    )
    assert _ids(db_session) == left
    assert "Transactions deleted: 2" in caplog.text
    assert list(db_session.scalars(select(LearnedRule))) == []


def test_deleting_nothing_open_changes_nothing(db_session: Session, batch: int) -> None:
    done = _add(db_session, batch, "ALPHA", 1, reviewed=True).id

    with pytest.raises(TransactionNotFoundError):
        review.delete_rows(db_session, [done, 9999])

    assert _ids(db_session) == [done]
    assert _flagged(db_session) == [done]
