"""Flagging after an import, the unreviewed count, the review list and the import summary."""

import logging
from datetime import date

import pytest
from sqlalchemy import delete, func, select

from spend_tracker.db.models import Category, Flag, ImportBatch, Transaction
from spend_tracker.domain.statement_reader.models import ExtractedPage
from spend_tracker.domain.thresholds import REVIEW_PAGE_SIZE
from spend_tracker.services import auth, imports, review, rules
from spend_tracker.services.imports import StatementUpload
from spend_tracker.services.session import Session
from tests.fakes.clock import FakeClock
from tests.fakes.pdf import FakePdfExtractor
from tests.support import statements

PDF = b"%PDF-1.7 fake"
MIXED = [
    "2026-11-02  WOOLWORTHS 1234 SYDNEY  15.10",  # starter rule
    "2026-11-03  ACME WIDGETS PTY  45.00",  # no rule
    "2026-11-04  EXAMPLE ONLINE MARKETPLACE  -15.00",  # a refund no rule knows
    "2026-11-10  PAYMENT - THANK YOU  -500.00",  # a repayment
]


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


def _import(
    session: Session, clock: FakeClock, fake_pdf: FakePdfExtractor, lines: list[str]
) -> int:
    fake_pdf.pages = [ExtractedPage(1, [statements.LAYOUT_C_HEADER, *lines])]
    view = imports.preview_import(session, clock, fake_pdf, [StatementUpload("s.pdf", PDF)])
    assert view.preview_id is not None
    return imports.confirm_import(session, clock, view.preview_id)


def _flagged(session: Session) -> dict[str, list[str]]:
    rows = session.execute(
        select(Transaction.original_description, Flag.code).join(
            Flag, Flag.transaction_id == Transaction.id
        )
    )
    flagged: dict[str, list[str]] = {}
    for description, code in rows:
        flagged.setdefault(description, []).append(code)
    return flagged


def _flag_count(session: Session) -> int:
    return session.scalar(select(func.count()).select_from(Flag)) or 0


def test_uncategorised_purchases_and_refunds_are_flagged_and_nothing_else(
    db_session: Session, fake_clock: FakeClock, fake_pdf: FakePdfExtractor
) -> None:
    _import(db_session, fake_clock, fake_pdf, MIXED)

    assert _flagged(db_session) == {
        "ACME WIDGETS PTY": ["uncategorised"],
        "EXAMPLE ONLINE MARKETPLACE": ["uncategorised"],
    }


def test_learned_and_user_rules_leave_a_row_unflagged(
    db_session: Session, fake_clock: FakeClock, fake_pdf: FakePdfExtractor
) -> None:
    other = db_session.scalars(select(Category).where(Category.name == "Shopping")).one()
    rules.learn_rule(
        db_session, fake_clock, merchant="ACME WIDGETS PTY", keyword="ACME", category_id=other.id
    )
    db_session.commit()

    _import(db_session, fake_clock, fake_pdf, MIXED)

    assert list(_flagged(db_session)) == ["EXAMPLE ONLINE MARKETPLACE"]


def test_an_import_with_nothing_to_flag_writes_no_flag_rows(
    db_session: Session, fake_clock: FakeClock, fake_pdf: FakePdfExtractor
) -> None:
    _import(db_session, fake_clock, fake_pdf, [MIXED[0], MIXED[3]])

    assert _flag_count(db_session) == 0


def test_a_second_import_flags_only_its_own_rows(
    db_session: Session, fake_clock: FakeClock, fake_pdf: FakePdfExtractor
) -> None:
    first = _import(db_session, fake_clock, fake_pdf, [MIXED[1]])
    second = _import(db_session, fake_clock, fake_pdf, ["2026-12-01  OTHER THING PTY  9.00"])

    assert review.batch_flag_summary(db_session, first).total == 1
    assert review.batch_flag_summary(db_session, second).total == 1
    assert _flag_count(db_session) == 2


def test_flagging_a_batch_twice_does_not_duplicate(
    db_session: Session, fake_clock: FakeClock, fake_pdf: FakePdfExtractor
) -> None:
    batch = _import(db_session, fake_clock, fake_pdf, MIXED)

    assert review.flag_batch(db_session, fake_clock, batch) == 0
    db_session.commit()

    assert _flag_count(db_session) == 2


def test_flag_batch_does_not_commit(
    db_session: Session, fake_clock: FakeClock, fake_pdf: FakePdfExtractor
) -> None:
    batch = _import(db_session, fake_clock, fake_pdf, MIXED)
    db_session.execute(delete(Flag))
    db_session.commit()

    assert review.flag_batch(db_session, fake_clock, batch) == 2
    db_session.rollback()

    assert _flag_count(db_session) == 0


def test_confirm_import_saves_flags_and_transactions_in_one_commit(
    db_session: Session, fake_clock: FakeClock, fake_pdf: FakePdfExtractor
) -> None:
    _import(db_session, fake_clock, fake_pdf, MIXED)
    db_session.rollback()  # nothing is left uncommitted

    assert db_session.scalar(select(func.count()).select_from(Transaction)) == 4
    assert _flag_count(db_session) == 2


def test_the_flag_log_line_has_counts_and_no_descriptions(
    db_session: Session,
    fake_clock: FakeClock,
    fake_pdf: FakePdfExtractor,
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG)

    _import(db_session, fake_clock, fake_pdf, MIXED)

    assert "2 flagged" in caplog.text
    for secret in ("ACME", "WIDGETS", "45.00", "MARKETPLACE"):
        assert secret not in caplog.text


def _transaction(
    session: Session, batch: int, description: str, day: int, *, reviewed: bool = False
) -> Transaction:
    shopping = session.scalars(select(Category).where(Category.name == "Shopping")).one()
    row = Transaction(
        original_date=date(2026, 11, day),
        original_amount_minor=4500,
        original_description=description,
        original_type="purchase",
        date=date(2026, 11, day),
        amount_minor=4500,
        type="purchase",
        merchant=description.title(),
        category_id=shopping.id,
        reviewed=reviewed,
        import_batch_id=batch,
    )
    session.add(row)
    session.flush()
    return row


def _batch(session: Session) -> int:
    batch = ImportBatch(created_at=FakeClock().now(), file_names=["a.pdf"], imported_count=0)
    session.add(batch)
    session.flush()
    return batch.id


def _flag(session: Session, row: Transaction, code: str, params: dict[str, int | str]) -> None:
    session.add(Flag(transaction_id=row.id, code=code, params=params, created_at=FakeClock().now()))
    session.flush()


def test_the_count_ignores_reviewed_rows_and_counts_a_transaction_once(
    db_session: Session,
) -> None:
    batch = _batch(db_session)
    both = _transaction(db_session, batch, "TWO REASONS", 5)
    _flag(db_session, both, "uncategorised", {})
    _flag(db_session, both, "new_merchant", {"threshold_minor": 15000})
    done = _transaction(db_session, batch, "DONE ALREADY", 6, reviewed=True)
    _flag(db_session, done, "uncategorised", {})
    _transaction(db_session, batch, "NOT FLAGGED", 7)

    assert review.unreviewed_count(db_session) == 1


def test_the_list_is_newest_first_with_reasons_worded(db_session: Session) -> None:
    batch = _batch(db_session)
    older = _transaction(db_session, batch, "OLDER ONE", 3)
    newer = _transaction(db_session, batch, "NEWER ONE", 9)
    _flag(db_session, older, "uncategorised", {})
    _flag(db_session, newer, "new_merchant", {"threshold_minor": 15000})
    _flag(db_session, newer, "price_change", {"change_percent": -8})

    page = review.review_items(db_session, "EUR", 1)

    assert [item.description for item in page.items] == ["NEWER ONE", "OLDER ONE"]
    assert [reason.text for reason in page.items[0].reasons] == [
        "First payment to this merchant, over \u20ac150",
        "Recurring payment decreased 8%",
    ]
    assert page.items[1].reasons[0].text == "Couldn't categorise"
    assert page.total == 2


def test_the_list_pages_at_fifty_and_clamps_the_page(db_session: Session) -> None:
    batch = _batch(db_session)
    for index in range(REVIEW_PAGE_SIZE + 1):
        row = _transaction(db_session, batch, f"ROW {index:03d}", 1 + index % 28)
        _flag(db_session, row, "uncategorised", {})

    first = review.review_items(db_session, "AUD", 1)
    second = review.review_items(db_session, "AUD", 2)
    beyond = review.review_items(db_session, "AUD", 99)

    assert len(first.items) == REVIEW_PAGE_SIZE
    assert len(second.items) == 1
    assert first.pagination.page_count == 2
    assert beyond.pagination.page == 2
    assert {item.id for item in first.items}.isdisjoint(item.id for item in second.items)


def test_the_summary_has_a_bullet_per_reason_present(db_session: Session) -> None:
    batch = _batch(db_session)
    one = _transaction(db_session, batch, "ONE", 1)
    two = _transaction(db_session, batch, "TWO", 2)
    _flag(db_session, one, "uncategorised", {})
    _flag(db_session, two, "uncategorised", {})
    _flag(db_session, two, "price_change", {"change_percent": 12})

    summary = review.batch_flag_summary(db_session, batch)

    assert summary.total == 2
    assert summary.lines == ("2 couldn't be categorised", "1 recurring payment changed in price")


def test_a_batch_without_flags_has_an_empty_summary(db_session: Session) -> None:
    summary = review.batch_flag_summary(db_session, _batch(db_session))

    assert summary.total == 0
    assert summary.lines == ()
