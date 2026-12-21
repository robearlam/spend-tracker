"""Editing date, amount, type and merchant: edit, revert, delete, renames and aliases."""

from datetime import UTC, date, datetime

import pytest
from sqlalchemy import select

from spend_tracker.db.models import Category, ImportBatch, LearnedRule, MerchantAlias, Transaction
from spend_tracker.db.repositories import transactions as queries
from spend_tracker.db.repositories.transactions import TransactionFilters
from spend_tracker.domain.errors import (
    InvalidTransactionError,
    RuleValueTooLongError,
    TransactionNotFoundError,
)
from spend_tracker.domain.merchant import apply_alias
from spend_tracker.services import auth, merchants, rules, transactions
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
    amount: int = 1800,
) -> int:
    transaction = Transaction(
        original_date=date(2026, 11, 3),
        original_amount_minor=amount,
        original_description=description,
        original_type=kind,
        date=date(2026, 11, 3),
        amount_minor=amount,
        type=kind,
        merchant=merchant,
        category_id=_category(session, category),
        note=None,
        edited=False,
        categorised_by=by,
        reviewed=False,
        import_batch_id=batch,
    )
    session.add(transaction)
    session.commit()
    return transaction.id


def _row(session: Session, transaction_id: int) -> Transaction:
    session.expire_all()
    return session.get(Transaction, transaction_id) or Transaction()


def _details(
    *,
    when: str = "2026-11-03",
    amount: str = "18.00",
    kind: str = "purchase",
    merchant: str = "JOES BARBERS",
) -> transactions.EditDetails:
    return transactions.EditDetails(date=when, amount=amount, type=kind, merchant=merchant)


def _save(
    session: Session,
    clock: FakeClock,
    transaction_id: int,
    details: transactions.EditDetails,
    *,
    rename: str | None = None,
    category: str = "Other",
) -> transactions.SaveResult:
    return transactions.save_edit(
        session,
        clock,
        transaction_id,
        category_id=_category(session, category),
        note=None,
        remember_rule=True,
        rule_keyword="",
        details=details,
        rename=rename,
    )


def _spend(session: Session) -> int:
    return queries.count_and_spend(session, TransactionFilters())[1]


# -- edit and revert ------------------------------------------------------------------------------


def test_editing_changes_the_effective_values_and_never_the_originals(
    db_session: Session, fake_clock: FakeClock, batch_id: int
) -> None:
    found = _add(db_session, batch_id, "SQ *JOES BARBERS HILLTON", "JOES BARBERS")
    details = _details(when="2026-10-30", amount="45.35", kind="refund", merchant="JOES BARBERS")

    _save(db_session, fake_clock, found, details)

    row = _row(db_session, found)
    assert (row.date, row.amount_minor, row.type, row.edited) == (
        date(2026, 10, 30),
        4535,
        "refund",
        True,
    )
    assert (row.original_date, row.original_amount_minor, row.original_type) == (
        date(2026, 11, 3),
        1800,
        "purchase",
    )
    assert row.original_description == "SQ *JOES BARBERS HILLTON"


def test_saving_the_same_values_does_not_mark_the_transaction_edited(
    db_session: Session, fake_clock: FakeClock, batch_id: int
) -> None:
    found = _add(db_session, batch_id, "SQ *JOES BARBERS HILLTON", "JOES BARBERS")
    _save(db_session, fake_clock, found, _details())
    assert _row(db_session, found).edited is False


def test_revert_restores_every_original_and_keeps_category_and_note(
    db_session: Session, fake_clock: FakeClock, batch_id: int
) -> None:
    found = _add(db_session, batch_id, "SQ *JOES BARBERS HILLTON", "JOES BARBERS")
    transactions.save_edit(
        db_session,
        fake_clock,
        found,
        category_id=_category(db_session, "Shopping"),
        note="gift",
        remember_rule=False,
        rule_keyword="",
        details=_details(when="2026-10-30", amount="45.35", kind="refund", merchant="New Name"),
        rename="one",
    )

    transactions.revert_edit(db_session, found)

    row = _row(db_session, found)
    assert (row.date, row.amount_minor, row.type, row.merchant, row.edited) == (
        date(2026, 11, 3),
        1800,
        "purchase",
        "JOES BARBERS",
        False,
    )
    assert (row.category_id, row.note) == (_category(db_session, "Shopping"), "gift")


def test_a_refused_edit_changes_nothing(
    db_session: Session, fake_clock: FakeClock, batch_id: int
) -> None:
    found = _add(db_session, batch_id, "SQ *JOES BARBERS HILLTON", "JOES BARBERS")
    with pytest.raises(InvalidTransactionError) as raised:
        _save(db_session, fake_clock, found, _details(amount="0", merchant="Other Name"))
    assert raised.value.field_errors == {"amount": "Enter an amount greater than zero"}
    row = _row(db_session, found)
    assert (row.amount_minor, row.merchant, row.edited) == (1800, "JOES BARBERS", False)


def test_revert_and_delete_of_a_missing_transaction_are_refused(db_session: Session) -> None:
    with pytest.raises(TransactionNotFoundError):
        transactions.revert_edit(db_session, 9999)
    with pytest.raises(TransactionNotFoundError):
        transactions.delete_transaction(db_session, 9999)


# -- type changes ---------------------------------------------------------------------------------


def test_a_purchase_becoming_a_repayment_leaves_spend_and_goes_to_other(
    db_session: Session, fake_clock: FakeClock, batch_id: int
) -> None:
    found = _add(
        db_session, batch_id, "SQ *JOES BARBERS", "JOES BARBERS", category="Shopping", by="learned"
    )
    assert _spend(db_session) == 1800

    _save(db_session, fake_clock, found, _details(kind="repayment"), category="Shopping")

    row = _row(db_session, found)
    assert _spend(db_session) == 0
    assert (row.category_id, row.categorised_by) == (_category(db_session, "Other"), "none")
    assert db_session.scalars(select(LearnedRule)).all() == []


def test_a_repayment_becoming_a_purchase_is_categorised_by_the_rules(
    db_session: Session, fake_clock: FakeClock, batch_id: int
) -> None:
    found = _add(db_session, batch_id, SUB_MERCHANT, SUB_MERCHANT, kind="repayment")
    assert _spend(db_session) == 0

    _save(db_session, fake_clock, found, _details(kind="purchase", merchant=SUB_MERCHANT))

    row = _row(db_session, found)
    assert _spend(db_session) == 1800
    assert row.category_id != _category(db_session, "Other")
    assert row.categorised_by == "starter"


def test_a_refund_and_a_purchase_flip_the_sign_of_spend(
    db_session: Session, fake_clock: FakeClock, batch_id: int
) -> None:
    found = _add(db_session, batch_id, "EXAMPLE SHOP", "EXAMPLE SHOP")
    _save(db_session, fake_clock, found, _details(kind="refund", merchant="EXAMPLE SHOP"))
    assert _spend(db_session) == -1800
    _save(db_session, fake_clock, found, _details(kind="purchase", merchant="EXAMPLE SHOP"))
    assert _spend(db_session) == 1800


def test_reverting_a_type_change_puts_a_repayment_back_in_other(
    db_session: Session, fake_clock: FakeClock, batch_id: int
) -> None:
    found = _add(db_session, batch_id, "PAYMENT - THANK YOU", "PAYMENT", kind="repayment")
    _save(db_session, fake_clock, found, _details(kind="purchase", merchant="PAYMENT"))
    transactions.revert_edit(db_session, found)
    row = _row(db_session, found)
    assert (row.type, row.category_id) == ("repayment", _category(db_session, "Other"))
    assert _spend(db_session) == 0


# -- renames and aliases ----------------------------------------------------------------------


def test_a_changed_merchant_asks_first_and_saves_nothing(
    db_session: Session, fake_clock: FakeClock, batch_id: int
) -> None:
    first = _add(db_session, batch_id, "SQ *EXAMPLE PROVIDORE A", "EXAMPLE PROVIDORE")
    _add(db_session, batch_id, "SQ *EXAMPLE PROVIDORE B", "EXAMPLE PROVIDORE")

    with pytest.raises(transactions.RenameNeedsAnswerError) as raised:
        _save(db_session, fake_clock, first, _details(amount="20.00", merchant="Hilltop Deli"))

    assert (raised.value.current, raised.value.new, raised.value.count) == (
        "EXAMPLE PROVIDORE",
        "Hilltop Deli",
        2,
    )
    assert _row(db_session, first).amount_minor == 1800
    assert db_session.scalars(select(MerchantAlias)).all() == []


def test_yes_renames_every_transaction_stores_an_alias_and_marks_only_the_edited_one(
    db_session: Session, fake_clock: FakeClock, batch_id: int
) -> None:
    first = _add(db_session, batch_id, "SQ *EXAMPLE PROVIDORE A", "EXAMPLE PROVIDORE")
    second = _add(db_session, batch_id, "SQ *EXAMPLE PROVIDORE B", "EXAMPLE PROVIDORE")
    other = _add(db_session, batch_id, "EXAMPLE SHOP", "EXAMPLE SHOP")

    result = _save(db_session, fake_clock, first, _details(merchant="Hilltop Deli"), rename="all")

    assert result.renamed == 1
    assert _row(db_session, first).merchant == "Hilltop Deli"
    assert _row(db_session, second).merchant == "Hilltop Deli"
    assert (_row(db_session, first).edited, _row(db_session, second).edited) == (True, False)
    assert _row(db_session, other).merchant == "EXAMPLE SHOP"
    assert merchants.load_alias_map(db_session) == {"EXAMPLE PROVIDORE": "Hilltop Deli"}


def test_just_this_transaction_renames_one_and_stores_nothing(
    db_session: Session, fake_clock: FakeClock, batch_id: int
) -> None:
    first = _add(db_session, batch_id, "SQ *EXAMPLE PROVIDORE A", "EXAMPLE PROVIDORE")
    second = _add(db_session, batch_id, "SQ *EXAMPLE PROVIDORE B", "EXAMPLE PROVIDORE")

    _save(db_session, fake_clock, first, _details(merchant="Hilltop Deli"), rename="one")

    assert _row(db_session, first).merchant == "Hilltop Deli"
    assert _row(db_session, second).merchant == "EXAMPLE PROVIDORE"
    assert db_session.scalars(select(MerchantAlias)).all() == []


def test_an_alias_applies_to_a_later_import_and_a_learned_rule_follows_the_rename(
    db_session: Session, fake_clock: FakeClock, batch_id: int
) -> None:
    taught = _add(db_session, batch_id, "SQ *OLD NAME HILLTON", "OLD NAME")
    _save(db_session, fake_clock, taught, _details(merchant="OLD NAME"), category="Shopping")
    assert [r.value for r in db_session.scalars(select(LearnedRule))] == ["OLD NAME"]

    _save(
        db_session,
        fake_clock,
        taught,
        _details(merchant="New Name"),
        rename="all",
        category="Shopping",
    )

    rule = db_session.scalars(select(LearnedRule)).one()
    assert (rule.kind, rule.value) == ("merchant", "NEW NAME")
    merchant = apply_alias("OLD NAME", merchants.load_alias_map(db_session))
    assert merchant == "New Name"
    assignment = rules.load_categoriser(db_session).assign(
        "SQ *OLD NAME ELSEWHERE", merchant, "purchase"
    )
    assert (assignment.name, assignment.categorised_by) == ("Shopping", "learned")


def test_a_rename_into_a_merchant_that_has_a_rule_merges_the_rules(
    db_session: Session, fake_clock: FakeClock, batch_id: int
) -> None:
    first = _add(db_session, batch_id, "AAA", "AAA")
    second = _add(db_session, batch_id, "BBB", "BBB")
    _save(db_session, fake_clock, first, _details(merchant="AAA"), category="Shopping")
    _save(db_session, fake_clock, second, _details(merchant="BBB"), category="Groceries")

    _save(
        db_session,
        fake_clock,
        first,
        _details(merchant="BBB"),
        rename="all",
        category="Shopping",
    )

    rule = db_session.scalars(select(LearnedRule)).one()
    assert (rule.value, rule.category_id) == ("BBB", _category(db_session, "Groceries"))


def test_a_chained_rename_repoints_the_first_alias(
    db_session: Session, fake_clock: FakeClock, batch_id: int
) -> None:
    found = _add(db_session, batch_id, "SQ *AAA", "AAA")
    _save(db_session, fake_clock, found, _details(merchant="Bbb"), rename="all")
    _save(db_session, fake_clock, found, _details(merchant="Ccc"), rename="all")
    assert merchants.load_alias_map(db_session) == {"AAA": "Ccc", "BBB": "Ccc"}


def test_a_non_ascii_merchant_is_renamed_every_time(
    db_session: Session, fake_clock: FakeClock, batch_id: int
) -> None:
    ids = [
        _add(db_session, batch_id, "CAFÉ ÉTOILE 1", "CAFÉ ÉTOILE"),
        _add(db_session, batch_id, "Café Étoile 2", "Café Étoile"),
        _add(db_session, batch_id, "café  étoile 3", "café  étoile"),
    ]
    assert merchants.count_for_merchant(db_session, "Café Étoile") == 3

    _save(db_session, fake_clock, ids[0], _details(merchant="Café Noir"), rename="all")
    assert [_row(db_session, i).merchant for i in ids] == ["Café Noir"] * 3
    assert merchants.count_for_merchant(db_session, "CAFÉ NOIR") == 3

    _save(db_session, fake_clock, ids[0], _details(merchant="Café Doré"), rename="all")
    assert [_row(db_session, i).merchant for i in ids] == ["Café Doré"] * 3
    assert merchants.count_for_merchant(db_session, "café doré") == 3
    assert apply_alias("Café Étoile", merchants.load_alias_map(db_session)) == "Café Doré"


def test_a_double_rename_all_shows_the_last_name_everywhere_and_for_future_imports(
    db_session: Session, fake_clock: FakeClock, batch_id: int
) -> None:
    first = _add(db_session, batch_id, "SQ *AAA", "AAA")
    second = _add(db_session, batch_id, "SQ *BBB", "Bbb")
    _save(db_session, fake_clock, first, _details(merchant="Bbb"), rename="all")
    _save(db_session, fake_clock, first, _details(merchant="Ccc"), rename="all")

    assert _row(db_session, first).merchant == "Ccc"
    assert _row(db_session, second).merchant == "Ccc"
    aliases = merchants.load_alias_map(db_session)
    assert aliases == {"AAA": "Ccc", "BBB": "Ccc"}
    assert apply_alias("AAA", aliases) == "Ccc"
    assert apply_alias("AAA", {"AAA": "Bbb", "BBB": "Ccc"}) == "Ccc"


def test_a_too_long_rule_keyword_refuses_the_edit_and_changes_nothing(
    db_session: Session, fake_clock: FakeClock, batch_id: int
) -> None:
    found = _add(db_session, batch_id, "SQ *AAA", "AAA")
    with pytest.raises(RuleValueTooLongError):
        transactions.save_edit(
            db_session,
            fake_clock,
            found,
            category_id=_category(db_session, "Shopping"),
            note="kept out",
            remember_rule=True,
            rule_keyword="K" * 256,
            details=_details(merchant="Renamed"),
            rename="all",
        )
    db_session.rollback()
    row = _row(db_session, found)
    assert (row.merchant, row.note, row.category_id) == (
        "AAA",
        None,
        _category(db_session, "Other"),
    )
    assert db_session.scalars(select(LearnedRule)).all() == []


def test_a_learned_rule_from_an_edit_leaves_a_longer_keywords_row_alone(
    db_session: Session, fake_clock: FakeClock, batch_id: int
) -> None:
    longer = _add(db_session, batch_id, "EXAMPLE BAKERY HILLTON", "EXAMPLE BAKERY HILLTON")
    plain = _add(db_session, batch_id, "EXAMPLE SHOP", "EXAMPLE SHOP")
    edited = _add(db_session, batch_id, "EXAMPLE SHOP TWO", "EXAMPLE SHOP TWO")
    rules.learn_rule(
        db_session,
        fake_clock,
        merchant="X",
        keyword="EXAMPLE BAKERY",
        category_id=_category(db_session, "Groceries"),
    )

    result = transactions.save_edit(
        db_session,
        fake_clock,
        edited,
        category_id=_category(db_session, "Shopping"),
        note=None,
        remember_rule=True,
        rule_keyword="EXAMPLE",
    )

    assert (
        result.recategorised == 1
    )  # only the plain shop: the bakery row belongs to the longer rule
    assert _row(db_session, plain).category_id == _category(db_session, "Shopping")
    assert _row(db_session, longer).category_id == _category(db_session, "Other")


def test_renaming_back_removes_the_loop(
    db_session: Session, fake_clock: FakeClock, batch_id: int
) -> None:
    found = _add(db_session, batch_id, "SQ *AAA", "AAA")
    _save(db_session, fake_clock, found, _details(merchant="Bbb"), rename="all")
    _save(db_session, fake_clock, found, _details(merchant="AAA"), rename="all")
    assert merchants.load_alias_map(db_session) == {"BBB": "AAA"}


def test_a_case_only_rename_is_an_alias_to_the_new_spelling(
    db_session: Session, fake_clock: FakeClock, batch_id: int
) -> None:
    found = _add(db_session, batch_id, "SQ *AAA", "AAA")
    _save(db_session, fake_clock, found, _details(merchant="Aaa"), rename="all")
    assert _row(db_session, found).merchant == "Aaa"
    assert merchants.load_alias_map(db_session) == {"AAA": "Aaa"}


def test_deleting_an_alias_keeps_the_renamed_transactions(
    db_session: Session, fake_clock: FakeClock, batch_id: int
) -> None:
    found = _add(db_session, batch_id, "SQ *AAA", "AAA")
    _save(db_session, fake_clock, found, _details(merchant="Bbb"), rename="all")
    [alias] = merchants.list_aliases(db_session)
    merchants.delete_alias(db_session, alias.id)
    assert merchants.list_aliases(db_session) == []
    assert _row(db_session, found).merchant == "Bbb"


# -- duplicates and delete ------------------------------------------------------------------------


def test_an_edited_transaction_still_counts_by_its_original_values(
    db_session: Session, fake_clock: FakeClock, batch_id: int
) -> None:
    found = _add(db_session, batch_id, "EXAMPLE SHOP", "EXAMPLE SHOP")
    edit = _details(when="2026-10-30", amount="5", merchant="EXAMPLE SHOP")
    _save(db_session, fake_clock, found, edit)
    counts = queries.original_row_counts(db_session, date(2026, 11, 1), date(2026, 11, 30))
    assert counts == [(date(2026, 11, 3), 1800, "EXAMPLE SHOP", 1)]


def test_delete_removes_one_transaction_and_it_is_no_longer_a_duplicate(
    db_session: Session, batch_id: int
) -> None:
    gone = _add(db_session, batch_id, "EXAMPLE SHOP", "EXAMPLE SHOP")
    kept = _add(db_session, batch_id, "PAYMENT", "PAYMENT", kind="repayment")

    transactions.delete_transaction(db_session, gone)

    assert db_session.get(Transaction, gone) is None
    assert db_session.get(Transaction, kept) is not None
    assert queries.original_row_counts(db_session, date(2026, 11, 1), date(2026, 11, 30)) == [
        (date(2026, 11, 3), 1800, "PAYMENT", 1)
    ]
    transactions.delete_transaction(db_session, kept)
    assert db_session.get(Transaction, kept) is None
