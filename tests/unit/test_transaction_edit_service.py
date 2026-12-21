"""The edit drawer's service: what it shows and what saving a category does."""

from datetime import UTC, date, datetime

import pytest
from sqlalchemy import func, select

from spend_tracker.db.models import Category, Flag, ImportBatch, LearnedRule, Transaction
from spend_tracker.domain.errors import TransactionNotFoundError, UnknownCategoryError
from spend_tracker.services import auth, rules, transactions
from spend_tracker.services.session import Session
from tests.fakes.clock import FakeClock
from tests.support.starter import starter

SUB_MERCHANT = f"{starter('subscriptions').keyword}.COM"  # a shipped starter rule's merchant


@pytest.fixture
def batch_id(db_session: Session) -> int:
    auth.create_account(
        db_session,
        username="owner",
        password="correct-horse-1234",  # noqa: S106
        confirm_password="correct-horse-1234",  # noqa: S106
        currency="AUD",
        date_format="DD/MM/YYYY",
        date_format_set_by_user=False,
    )
    batch = ImportBatch(
        created_at=datetime(2026, 12, 1, tzinfo=UTC),
        file_names=["a.pdf"],
        imported_count=0,
        duplicate_count=0,
    )
    db_session.add(batch)
    db_session.commit()
    return batch.id


def _category(session: Session, name: str) -> int:
    return session.scalars(select(Category.id).where(Category.name == name)).one()


def _add(
    session: Session,
    batch: int,
    description: str,
    merchant: str,
    *,
    kind: str = "purchase",
    category: str = "Other",
    by: str = "none",
    note: str | None = None,
) -> int:
    transaction = Transaction(
        original_date=date(2026, 11, 3),
        original_amount_minor=1800,
        original_description=description,
        original_type=kind,
        date=date(2026, 11, 3),
        amount_minor=1800,
        type=kind,
        merchant=merchant,
        category_id=_category(session, category),
        note=note,
        edited=False,
        categorised_by=by,
        reviewed=False,
        import_batch_id=batch,
    )
    session.add(transaction)
    session.commit()
    return transaction.id


def _save(
    session: Session,
    clock: FakeClock,
    transaction_id: int,
    category: str,
    *,
    note: str | None = None,
    remember: bool = True,
    keyword: str = "",
) -> transactions.SaveResult:
    return transactions.save_edit(
        session,
        clock,
        transaction_id,
        category_id=_category(session, category),
        note=note,
        remember_rule=remember,
        rule_keyword=keyword,
    )


def _row(session: Session, transaction_id: int) -> Transaction:
    session.expire_all()
    return session.get(Transaction, transaction_id) or Transaction()


def _rule_count(session: Session) -> int:
    return session.scalar(select(func.count()).select_from(LearnedRule)) or 0


# -- the view ------------------------------------------------------------------------------------


def test_the_edit_view_carries_the_printed_description_and_the_category_choices(
    db_session: Session, batch_id: int
) -> None:
    found = _add(db_session, batch_id, "SQ *JOES BARBERS HILLTON", "JOES BARBERS", note="hair")

    view = transactions.get_edit_view(db_session, found)

    assert (view.description, view.merchant, view.amount_minor) == (
        "SQ *JOES BARBERS HILLTON",
        "JOES BARBERS",
        1800,
    )
    assert (view.category_name, view.note, view.type) == ("Other", "hair", "purchase")
    assert view.categories[0].name == "Groceries"
    assert len(view.categories) == 13


def test_a_repayment_has_an_edit_view_and_a_missing_transaction_does_not(
    db_session: Session, batch_id: int
) -> None:
    repayment = _add(db_session, batch_id, "PAYMENT - THANK YOU", "PAYMENT", kind="repayment")
    assert transactions.get_edit_view(db_session, repayment).type == "repayment"
    with pytest.raises(TransactionNotFoundError):
        transactions.get_edit_view(db_session, 9999)


def test_the_newest_editable_id_skips_repayments(db_session: Session, batch_id: int) -> None:
    assert transactions.newest_editable_id(db_session) is None
    first = _add(db_session, batch_id, "EXAMPLE A", "EXAMPLE A")
    _add(db_session, batch_id, "PAYMENT", "PAYMENT", kind="repayment")
    assert transactions.newest_editable_id(db_session) == first


# -- saving a category ---------------------------------------------------------------------------


def test_a_changed_category_is_the_users_choice_and_learns_the_merchant(
    db_session: Session, fake_clock: FakeClock, batch_id: int
) -> None:
    edited = _add(db_session, batch_id, "SQ *JOES BARBERS HILLTON", "JOES BARBERS")
    sibling = _add(db_session, batch_id, "SQ *JOES BARBERS NORTHTOWN", "JOES BARBERS")
    elsewhere = _add(db_session, batch_id, "EXAMPLE SHOP", "EXAMPLE SHOP")

    result = _save(db_session, fake_clock, edited, "Health & Personal Care")

    health = _category(db_session, "Health & Personal Care")
    assert result == transactions.SaveResult(True, True, 1)
    assert (_row(db_session, edited).category_id, _row(db_session, edited).categorised_by) == (
        health,
        "user",
    )
    assert (_row(db_session, sibling).category_id, _row(db_session, sibling).categorised_by) == (
        health,
        "learned",
    )
    assert _row(db_session, elsewhere).category_id == _category(db_session, "Other")
    rule = db_session.scalars(select(LearnedRule)).one()
    assert (rule.kind, rule.value, rule.category_id) == ("merchant", "JOES BARBERS", health)


def test_an_edited_keyword_makes_a_keyword_rule_that_moves_matching_descriptions(
    db_session: Session, fake_clock: FakeClock, batch_id: int
) -> None:
    edited = _add(db_session, batch_id, "CLIPPERS BARBER CO", "CLIPPERS BARBER CO")
    sibling = _add(db_session, batch_id, "CLIPPERS BARBER NORTH", "CLIPPERS BARBER NORTH")

    result = _save(
        db_session, fake_clock, edited, "Health & Personal Care", keyword="clippers barber"
    )

    rule = db_session.scalars(select(LearnedRule)).one()
    assert (rule.kind, rule.value) == ("keyword", "CLIPPERS BARBER")
    assert result.recategorised == 1
    assert _row(db_session, sibling).category_id == _category(db_session, "Health & Personal Care")


def test_just_this_once_changes_only_that_transaction(
    db_session: Session, fake_clock: FakeClock, batch_id: int
) -> None:
    edited = _add(db_session, batch_id, "EXAMPLE HARDWARE 0123 NORTHTOWN", "EXAMPLE HARDWARE")
    sibling = _add(db_session, batch_id, "EXAMPLE HARDWARE 0456 HILLTON", "EXAMPLE HARDWARE")

    result = _save(db_session, fake_clock, edited, "Gifts & Charity", remember=False)

    assert result == transactions.SaveResult(True, False, 0)
    assert _rule_count(db_session) == 0
    assert _row(db_session, edited).category_id == _category(db_session, "Gifts & Charity")
    assert _row(db_session, edited).categorised_by == "user"
    assert _row(db_session, sibling).category_id == _category(db_session, "Other")


def test_an_unchanged_category_makes_no_rule_but_saves_the_note(
    db_session: Session, fake_clock: FakeClock, batch_id: int
) -> None:
    found = _add(db_session, batch_id, "EXAMPLE SHOP", "EXAMPLE SHOP")

    result = _save(db_session, fake_clock, found, "Other", note="  a gift  ")

    assert result == transactions.SaveResult(False, False, 0)
    assert _rule_count(db_session) == 0
    assert _row(db_session, found).note == "a gift"
    assert _row(db_session, found).categorised_by == "none"


@pytest.mark.parametrize(("sent", "stored"), [(None, "keep me"), ("", None), ("new", "new")])
def test_the_note_is_kept_cleared_or_replaced(
    db_session: Session,
    fake_clock: FakeClock,
    batch_id: int,
    sent: str | None,
    stored: str | None,
) -> None:
    found = _add(db_session, batch_id, "EXAMPLE SHOP", "EXAMPLE SHOP", note="keep me")
    _save(db_session, fake_clock, found, "Other", note=sent)
    assert _row(db_session, found).note == stored


def test_teaching_the_same_merchant_again_updates_the_rule(
    db_session: Session, fake_clock: FakeClock, batch_id: int
) -> None:
    first = _add(db_session, batch_id, "SQ *JOES BARBERS HILLTON", "JOES BARBERS")
    second = _add(db_session, batch_id, "SQ *JOES BARBERS NORTHTOWN", "JOES BARBERS")
    _save(db_session, fake_clock, first, "Health & Personal Care")

    result = _save(db_session, fake_clock, second, "Shopping")

    rule = db_session.scalars(select(LearnedRule)).one()
    assert rule.category_id == _category(db_session, "Shopping")
    assert result.rule_created is False
    # The first row was categorised by hand, so the second teaching leaves it alone.
    assert _row(db_session, first).category_id == _category(db_session, "Health & Personal Care")


def test_an_unknown_category_is_refused_and_nothing_changes(
    db_session: Session, fake_clock: FakeClock, batch_id: int
) -> None:
    found = _add(db_session, batch_id, "EXAMPLE SHOP", "EXAMPLE SHOP")
    with pytest.raises(UnknownCategoryError) as raised:
        transactions.save_edit(
            db_session,
            fake_clock,
            found,
            category_id=9999,
            note="changed",
            remember_rule=True,
            rule_keyword="",
        )
    assert raised.value.message == "Choose a category"
    assert _row(db_session, found).note is None
    assert _rule_count(db_session) == 0


def test_a_repayment_never_takes_a_category_or_makes_a_rule(
    db_session: Session, fake_clock: FakeClock, batch_id: int
) -> None:
    repayment = _add(db_session, batch_id, "PAYMENT - THANK YOU", "PAYMENT", kind="repayment")
    result = _save(db_session, fake_clock, repayment, "Shopping", note="thanks")
    assert result == transactions.SaveResult(False, False, 0)
    assert _row(db_session, repayment).category_id == _category(db_session, "Other")
    assert _row(db_session, repayment).note == "thanks"
    assert _rule_count(db_session) == 0


def test_a_missing_transaction_cannot_be_saved(
    db_session: Session, fake_clock: FakeClock, batch_id: int
) -> None:
    with pytest.raises(TransactionNotFoundError):
        _save(db_session, fake_clock, 9999, "Shopping")


def test_the_learned_rule_applies_to_the_next_import_via_the_categoriser(
    db_session: Session, fake_clock: FakeClock, batch_id: int
) -> None:
    found = _add(db_session, batch_id, SUB_MERCHANT, SUB_MERCHANT, category="Subscriptions")
    _save(db_session, fake_clock, found, "Fun & Entertainment")
    assignment = rules.load_categoriser(db_session).assign(SUB_MERCHANT, SUB_MERCHANT, "purchase")
    assert (assignment.name, assignment.categorised_by) == ("Fun & Entertainment", "learned")


def test_the_log_records_counts_and_ids_only(
    db_session: Session,
    fake_clock: FakeClock,
    batch_id: int,
    caplog: pytest.LogCaptureFixture,
) -> None:
    found = _add(db_session, batch_id, "SQ *SECRET MERCHANT HILLTON", "SECRET MERCHANT")
    with caplog.at_level("INFO"):
        _save(db_session, fake_clock, found, "Shopping")
    assert "Rule learned: id 1, 0 transactions moved" in caplog.text
    assert "SECRET" not in caplog.text


def _flag(session: Session, transaction_id: int) -> None:
    session.add(
        Flag(
            transaction_id=transaction_id,
            code="uncategorised",
            params={},
            created_at=datetime(2026, 12, 1, tzinfo=UTC),
        )
    )
    session.commit()


def _flagged_ids(session: Session) -> list[int]:
    return list(session.scalars(select(Flag.transaction_id).order_by(Flag.transaction_id)))


def test_saving_a_category_clears_the_flag_of_the_row_and_of_the_rows_the_rule_moves(
    db_session: Session, fake_clock: FakeClock, batch_id: int
) -> None:
    edited = _add(db_session, batch_id, "EXAMPLE BAKERY HILLTON", "EXAMPLE BAKERY HILLTON")
    sibling = _add(db_session, batch_id, "EXAMPLE BAKERY HILLTON", "EXAMPLE BAKERY HILLTON")
    elsewhere = _add(db_session, batch_id, "EXAMPLE SHOP", "EXAMPLE SHOP")
    for found in (edited, sibling, elsewhere):
        _flag(db_session, found)

    _save(db_session, fake_clock, edited, "Groceries", keyword="EXAMPLE BAKERY HILLTON")

    assert _flagged_ids(db_session) == [elsewhere]
    assert _row(db_session, sibling).reviewed is False


def test_saving_just_this_once_clears_only_the_edited_rows_flag(
    db_session: Session, fake_clock: FakeClock, batch_id: int
) -> None:
    edited = _add(db_session, batch_id, "EXAMPLE BAKERY HILLTON", "EXAMPLE BAKERY HILLTON")
    sibling = _add(db_session, batch_id, "EXAMPLE BAKERY HILLTON", "EXAMPLE BAKERY HILLTON")
    _flag(db_session, edited)
    _flag(db_session, sibling)

    _save(db_session, fake_clock, edited, "Groceries", remember=False)

    assert _flagged_ids(db_session) == [sibling]


def test_saving_only_a_note_leaves_the_flag(
    db_session: Session, fake_clock: FakeClock, batch_id: int
) -> None:
    waiting = _add(db_session, batch_id, "EXAMPLE SHOP", "EXAMPLE SHOP")
    _flag(db_session, waiting)

    _save(db_session, fake_clock, waiting, "Other", note="to look at")

    assert _flagged_ids(db_session) == [waiting]
