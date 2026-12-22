"""Review tidy-ups: unknown flag codes, sibling cards after a save, repayments carry no flags."""

import logging
from datetime import date

import pytest
from sqlalchemy import func, select, update

from spend_tracker.db.models import Category, Flag, ImportBatch, Transaction
from spend_tracker.services import auth, review, transactions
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


def _batch(session: Session) -> int:
    batch = ImportBatch(created_at=FakeClock().now(), file_names=["a.pdf"], imported_count=0)
    session.add(batch)
    session.flush()
    return batch.id


def _category_id(session: Session, name: str) -> int:
    return session.scalars(select(Category.id).where(Category.name == name)).one()


def _card(session: Session, batch: int, description: str, day: int) -> Transaction:
    row = Transaction(
        original_date=date(2026, 11, day),
        original_amount_minor=4500,
        original_description=description,
        original_type="purchase",
        date=date(2026, 11, day),
        amount_minor=4500,
        type="purchase",
        merchant=description.title(),
        category_id=_category_id(session, "Shopping"),
        import_batch_id=batch,
    )
    session.add(row)
    session.flush()
    session.add(
        Flag(transaction_id=row.id, code="uncategorised", params={}, created_at=FakeClock().now())
    )
    session.flush()
    return row


def _single(card: review.Card) -> review.ReviewItem:
    assert isinstance(card, review.ReviewItem)
    return card


def _extra_flag(session: Session, row: Transaction) -> None:
    session.add(
        Flag(
            transaction_id=row.id,
            code="new_merchant",
            params={"threshold_minor": 15000},
            created_at=FakeClock().now(),
        )
    )
    session.flush()


def test_an_unknown_flag_code_is_skipped_with_a_warning(
    db_session: Session, caplog: pytest.LogCaptureFixture
) -> None:
    row = _card(db_session, _batch(db_session), "ACME WIDGETS", 5)
    db_session.add(
        Flag(transaction_id=row.id, code="legacy_code", params={}, created_at=FakeClock().now())
    )
    db_session.commit()

    with caplog.at_level(logging.WARNING):
        page = review.review_items(db_session, "AUD", 1)
        card = review.card_of(db_session, "AUD", [row.id])

    assert [reason.code for reason in _single(page.items[0]).reasons] == ["uncategorised"]
    assert [reason.code for reason in _single(card.item).reasons] == ["uncategorised"]
    assert "legacy_code" in caplog.text
    assert "ACME" not in caplog.text


def test_params_the_wording_cannot_use_do_not_raise(db_session: Session) -> None:
    row = _card(db_session, _batch(db_session), "ACME WIDGETS", 5)
    db_session.add(
        Flag(transaction_id=row.id, code="price_change", params={}, created_at=FakeClock().now())
    )
    db_session.commit()

    page = review.review_items(db_session, "AUD", 1)

    assert [reason.code for reason in _single(page.items[0]).reasons] == ["uncategorised"]


def test_a_card_whose_only_flag_is_unknown_still_lists_without_chips(db_session: Session) -> None:
    row = _card(db_session, _batch(db_session), "ACME WIDGETS", 5)
    db_session.execute(update(Flag).values(code="legacy_code"))
    db_session.commit()

    page = review.review_items(db_session, "AUD", 1)

    assert page.items == (_single(page.items[0]),)
    assert _single(page.items[0]).id == row.id
    assert _single(page.items[0]).reasons == ()


def _save_with_acme_rule(
    session: Session, clock: FakeClock, saved: Transaction
) -> review.CardResult:
    return review.update_card(
        session,
        clock,
        saved.id,
        category_id=_category_id(session, "Groceries"),
        note=None,
        reviewed=False,
        remember_rule=True,
        rule_keyword="Acme",
    )


def test_the_snapshot_and_card_changes_see_a_resolved_sibling(
    db_session: Session, fake_clock: FakeClock
) -> None:
    batch = _batch(db_session)
    saved = _card(db_session, batch, "ACME WIDGETS", 6)
    other = _card(db_session, batch, "ACME DEPOT", 5)
    db_session.commit()
    snapshot = review.page_snapshot(db_session, 1)

    result = _save_with_acme_rule(db_session, fake_clock, saved)
    changes = review.card_changes(db_session, "AUD", snapshot, result.key)

    assert [card.element_id for card in snapshot.cards.values()] == [
        f"review-card-{saved.id}",
        f"review-card-{other.id}",
    ]
    assert changes.saved is None
    assert changes.removed == (f"review-card-{other.id}",)
    assert changes.changed == ()


def test_a_sibling_with_another_flag_stays_open_with_its_new_category(
    db_session: Session, fake_clock: FakeClock
) -> None:
    batch = _batch(db_session)
    saved = _card(db_session, batch, "ACME WIDGETS", 6)
    other = _card(db_session, batch, "ACME DEPOT", 5)
    _extra_flag(db_session, other)
    db_session.commit()
    snapshot = review.page_snapshot(db_session, 1)

    result = _save_with_acme_rule(db_session, fake_clock, saved)
    changes = review.card_changes(db_session, "AUD", snapshot, result.key)

    assert changes.removed == ()
    [(old_id, card)] = changes.changed
    assert old_id == card.element_id == f"review-card-{other.id}"
    assert card.category_name == "Groceries"


def _edit_to(session: Session, clock: FakeClock, row: Transaction, kind: str) -> None:
    transactions.save_edit(
        session,
        clock,
        row.id,
        category_id=row.category_id,
        note=None,
        remember_rule=False,
        rule_keyword="",
        details=transactions.EditDetails(
            date=row.date.isoformat(), amount="45.00", type=kind, merchant=row.merchant
        ),
    )


def _flags_of(session: Session, row: Transaction) -> int:
    return (
        session.scalar(select(func.count()).select_from(Flag).where(Flag.transaction_id == row.id))
        or 0
    )


def test_editing_to_a_repayment_removes_its_flags_and_going_back_does_not_return_them(
    db_session: Session, fake_clock: FakeClock
) -> None:
    row = _card(db_session, _batch(db_session), "ACME WIDGETS", 5)
    _extra_flag(db_session, row)
    db_session.commit()
    assert review.unreviewed_count(db_session) == 1

    _edit_to(db_session, fake_clock, row, "repayment")

    assert _flags_of(db_session, row) == 0
    assert review.unreviewed_count(db_session) == 0

    _edit_to(db_session, fake_clock, row, "purchase")

    assert _flags_of(db_session, row) == 0
    assert review.unreviewed_count(db_session) == 0


def test_reverting_to_a_repayment_removes_its_flags(
    db_session: Session, fake_clock: FakeClock
) -> None:
    row = _card(db_session, _batch(db_session), "ACME PAYMENT", 5)
    row.original_type = "repayment"
    row.edited = True
    db_session.commit()

    transactions.revert_edit(db_session, row.id)

    assert _flags_of(db_session, row) == 0
    assert review.unreviewed_count(db_session) == 0
