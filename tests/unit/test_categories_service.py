"""Adding, renaming, deleting and ordering categories against a real migrated SQLite database."""

from collections.abc import Iterator
from datetime import UTC, date, datetime

import pytest
from sqlalchemy import event, select
from sqlalchemy.exc import SQLAlchemyError

from spend_tracker.db.models import (
    Budget,
    Category,
    ImportBatch,
    LearnedRule,
    StarterRuleSetting,
    Transaction,
)
from spend_tracker.db.repositories import budgets as budget_store
from spend_tracker.domain.categorisation import CategorisedBy
from spend_tracker.domain.errors import (
    CategoryNameError,
    CategoryNotFoundError,
    DuplicateCategoryError,
    InvalidColourError,
    OtherProtectedError,
    UnknownCategoryError,
)
from spend_tracker.services import auth, categories, rules
from spend_tracker.services.session import Session
from tests.fakes.clock import FakeClock
from tests.support.starter import starter

SUB = starter("subscriptions")  # a shipped starter rule, taken from the data
SUB_MERCHANT = f"{SUB.keyword}.COM"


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
def batch_id(db_session: Session) -> int:
    batch = ImportBatch(
        created_at=datetime(2026, 12, 1, tzinfo=UTC),
        file_names=["a.pdf"],
        imported_count=0,
        duplicate_count=0,
    )
    db_session.add(batch)
    db_session.commit()
    return batch.id


def _id(session: Session, name: str) -> int:
    return session.scalars(select(Category.id).where(Category.name == name)).one()


def _names(session: Session) -> list[str]:
    return [row.name for row in categories.list_categories(session)]


def _add_tx(
    session: Session,
    batch: int,
    description: str,
    *,
    category: str = "Other",
    kind: str = "purchase",
    by: str = "none",
) -> Transaction:
    transaction = Transaction(
        original_date=date(2026, 11, 3),
        original_amount_minor=1000,
        original_description=description,
        original_type=kind,
        date=date(2026, 11, 3),
        amount_minor=1000,
        type=kind,
        merchant=description,
        category_id=_id(session, category),
        note=None,
        edited=False,
        categorised_by=by,
        reviewed=False,
        import_batch_id=batch,
    )
    session.add(transaction)
    session.flush()
    return transaction


def _learn(session: Session, clock: FakeClock, merchant: str, category: str) -> None:
    rules.learn_rule(
        session, clock, merchant=merchant, keyword="", category_id=_id(session, category)
    )
    session.commit()


def _starter_category(session: Session) -> str:
    return rules.load_categoriser(session).assign(SUB_MERCHANT, SUB_MERCHANT, "purchase").name


@pytest.fixture
def commits(db_session: Session) -> Iterator[list[int]]:
    """One entry per commit the session makes while the test runs."""
    seen: list[int] = []

    def count(_session: Session) -> None:
        seen.append(1)

    event.listen(db_session, "after_commit", count)
    yield seen
    event.remove(db_session, "after_commit", count)


# -- add -----------------------------------------------------------------------------------------


def test_a_new_category_goes_before_other_with_the_pre_chosen_colour(db_session: Session) -> None:
    added = categories.add_category(db_session, "  Pets ", None)
    assert added.name == "Pets"
    assert _names(db_session)[-2:] == ["Pets", "Other"]
    assert 1 <= added.colour_index <= 13


def test_the_second_new_category_keeps_the_order_of_adding(db_session: Session) -> None:
    categories.add_category(db_session, "Pets", None)
    categories.add_category(db_session, "Garden", None)
    assert _names(db_session)[-3:] == ["Pets", "Garden", "Other"]


def test_an_explicit_colour_is_honoured(db_session: Session) -> None:
    assert categories.add_category(db_session, "Pets", 7).colour_index == 7


def test_the_pre_chosen_colour_is_the_least_used_when_all_are_taken(db_session: Session) -> None:
    # The 13 defaults use every colour once: the lowest index wins the tie.
    assert categories.add_category(db_session, "Pets", None).colour_index == 1
    # Now 1 is used twice, so the next lowest least-used colour is 2.
    assert categories.add_category(db_session, "Garden", None).colour_index == 2


@pytest.mark.parametrize("colour", [0, 14, -1, 99])
def test_an_invalid_colour_is_refused_and_nothing_is_added(
    db_session: Session, colour: int
) -> None:
    with pytest.raises(InvalidColourError):
        categories.add_category(db_session, "Pets", colour)
    assert "Pets" not in _names(db_session)


def test_a_name_that_clashes_ignoring_case_quotes_the_stored_name(db_session: Session) -> None:
    with pytest.raises(DuplicateCategoryError) as error:
        categories.add_category(db_session, "groceries", None)
    assert error.value.message == 'A category called "Groceries" already exists'
    assert len(_names(db_session)) == 13


@pytest.mark.parametrize("name", ["", "   ", "x" * 41])
def test_a_bad_name_is_refused(db_session: Session, name: str) -> None:
    with pytest.raises(CategoryNameError):
        categories.add_category(db_session, name, None)
    assert len(_names(db_session)) == 13


# -- rename and recolour -------------------------------------------------------------------------


def test_renaming_and_recolouring_changes_the_category(db_session: Session) -> None:
    updated = categories.update_category(db_session, _id(db_session, "Shopping"), "Retail", 3)
    assert (updated.name, updated.colour_index) == ("Retail", 3)
    assert "Shopping" not in _names(db_session)
    assert _names(db_session)[6] == "Retail"  # same place in the order


def test_changing_only_the_case_of_its_own_name_is_allowed(db_session: Session) -> None:
    updated = categories.update_category(db_session, _id(db_session, "Shopping"), "SHOPPING", 7)
    assert updated.name == "SHOPPING"


def test_renaming_to_another_categorys_name_is_refused(db_session: Session) -> None:
    with pytest.raises(DuplicateCategoryError) as error:
        categories.update_category(db_session, _id(db_session, "Shopping"), "groceries", 7)
    assert error.value.message == 'A category called "Groceries" already exists'


def test_other_cannot_be_renamed(db_session: Session) -> None:
    with pytest.raises(OtherProtectedError) as error:
        categories.update_category(db_session, _id(db_session, "Other"), "Misc", 13)
    assert error.value.message == "Other is used for transactions that don't match a rule"
    assert _names(db_session)[-1] == "Other"


def test_an_unknown_category_cannot_be_renamed(db_session: Session) -> None:
    with pytest.raises(CategoryNotFoundError):
        categories.update_category(db_session, 9999, "Anything", 1)


def test_a_starter_rule_follows_a_rename(db_session: Session) -> None:
    categories.update_category(db_session, _id(db_session, "Subscriptions"), "Streaming", 4)
    assert _starter_category(db_session) == "Streaming"


def test_a_new_category_with_the_old_default_name_does_not_capture_starter_rules(
    db_session: Session,
) -> None:
    categories.update_category(db_session, _id(db_session, "Subscriptions"), "Streaming", 4)
    categories.add_category(db_session, "Subscriptions", None)
    assert _starter_category(db_session) == "Streaming"


# -- delete: the prompt --------------------------------------------------------------------------


def test_the_delete_prompt_counts_transactions_and_learned_plus_starter_rules(
    db_session: Session, fake_clock: FakeClock, batch_id: int
) -> None:
    _add_tx(db_session, batch_id, "EXAMPLE GIFT SHOP", category="Gifts & Charity")
    _add_tx(db_session, batch_id, "EXAMPLE GIFT SHOP", category="Gifts & Charity")
    _add_tx(db_session, batch_id, "PAYMENT THANK YOU", category="Gifts & Charity", kind="repayment")
    _learn(db_session, fake_clock, "EXAMPLE GIFT SHOP", "Gifts & Charity")

    prompt = categories.delete_prompt(db_session, _id(db_session, "Gifts & Charity"))

    assert prompt.name == "Gifts & Charity"
    assert prompt.transaction_count == 2  # the repayment is not counted
    starters = rules.starter_rule_count(db_session, prompt.category_id)
    assert starters > 0
    assert prompt.rule_count == 1 + starters
    assert prompt.other_id == _id(db_session, "Other")
    assert prompt.category_id not in [target.id for target in prompt.targets]
    assert len(prompt.targets) == 12


def test_the_delete_prompt_refuses_other_and_an_unknown_category(db_session: Session) -> None:
    with pytest.raises(OtherProtectedError):
        categories.delete_prompt(db_session, _id(db_session, "Other"))
    with pytest.raises(CategoryNotFoundError):
        categories.delete_prompt(db_session, 9999)


# -- delete: the move ----------------------------------------------------------------------------


def test_delete_moves_transactions_rules_and_starter_rules_then_removes_the_category(
    db_session: Session, fake_clock: FakeClock, batch_id: int
) -> None:
    mine = _add_tx(db_session, batch_id, "EXAMPLE GIFT SHOP", category="Gifts & Charity", by="user")
    repayment = _add_tx(
        db_session, batch_id, "PAYMENT THANK YOU", category="Gifts & Charity", kind="repayment"
    )
    _learn(db_session, fake_clock, "EXAMPLE GIFT SHOP", "Gifts & Charity")
    gifts = _id(db_session, "Gifts & Charity")
    shopping = _id(db_session, "Shopping")
    assert rules.starter_rule_count(db_session, gifts) > 0

    categories.delete_category(db_session, gifts, shopping)

    db_session.refresh(mine)
    db_session.refresh(repayment)
    assert (mine.category_id, repayment.category_id) == (shopping, shopping)
    assert mine.categorised_by == "user"  # only where it sits changed
    assert db_session.scalars(select(LearnedRule.category_id)).all() == [shopping]
    assert "Gifts & Charity" not in _names(db_session)
    assert rules.starter_rule_count(db_session, shopping) > 0
    assert db_session.get(Category, gifts) is None


def test_starter_rules_survive_a_later_re_creation_of_the_deleted_name(db_session: Session) -> None:
    categories.delete_category(
        db_session, _id(db_session, "Subscriptions"), _id(db_session, "Shopping")
    )
    assert _starter_category(db_session) == "Shopping"
    categories.add_category(db_session, "Subscriptions", None)
    assert _starter_category(db_session) == "Shopping"


def test_a_turned_off_starter_rule_stays_off_after_the_move(db_session: Session) -> None:
    rules.set_starter_enabled(db_session, SUB.key, False)
    categories.delete_category(
        db_session, _id(db_session, "Subscriptions"), _id(db_session, "Shopping")
    )
    setting = db_session.get(StarterRuleSetting, SUB.key)
    assert setting is not None
    assert (setting.enabled, setting.category_id) == (False, _id(db_session, "Shopping"))


def test_delete_refuses_other_unknown_ids_and_bad_targets_without_changing_anything(
    db_session: Session, batch_id: int
) -> None:
    moved = _add_tx(db_session, batch_id, "EXAMPLE GIFT SHOP", category="Gifts & Charity")
    gifts = _id(db_session, "Gifts & Charity")
    db_session.commit()

    with pytest.raises(OtherProtectedError):
        categories.delete_category(db_session, _id(db_session, "Other"), gifts)
    with pytest.raises(CategoryNotFoundError):
        categories.delete_category(db_session, 9999, gifts)
    with pytest.raises(UnknownCategoryError) as missing:
        categories.delete_category(db_session, gifts, 9999)
    assert missing.value.message == "Choose a category"
    with pytest.raises(UnknownCategoryError):
        categories.delete_category(db_session, gifts, gifts)

    db_session.refresh(moved)
    assert moved.category_id == gifts
    assert len(_names(db_session)) == 13


def test_delete_commits_exactly_once(
    db_session: Session, fake_clock: FakeClock, batch_id: int, commits: list[int]
) -> None:
    _add_tx(db_session, batch_id, "EXAMPLE GIFT SHOP", category="Gifts & Charity")
    _learn(db_session, fake_clock, "EXAMPLE GIFT SHOP", "Gifts & Charity")
    commits.clear()
    categories.delete_category(
        db_session, _id(db_session, "Gifts & Charity"), _id(db_session, "Shopping")
    )
    assert len(commits) == 1


def test_a_failure_part_way_leaves_nothing_moved(
    db_session: Session, fake_clock: FakeClock, batch_id: int
) -> None:
    kept = _add_tx(db_session, batch_id, "EXAMPLE GIFT SHOP", category="Gifts & Charity")
    _learn(db_session, fake_clock, "EXAMPLE GIFT SHOP", "Gifts & Charity")
    gifts = _id(db_session, "Gifts & Charity")
    shopping = _id(db_session, "Shopping")
    db_session.commit()

    def fail(_session: Session) -> None:
        raise SQLAlchemyError("disk full")

    event.listen(db_session, "before_commit", fail)
    try:
        with pytest.raises(SQLAlchemyError):
            categories.delete_category(db_session, gifts, shopping)
    finally:
        event.remove(db_session, "before_commit", fail)

    db_session.refresh(kept)
    assert kept.category_id == gifts
    assert db_session.scalars(select(LearnedRule.category_id)).all() == [gifts]
    assert db_session.get(Category, gifts) is not None
    assert db_session.get(StarterRuleSetting, SUB.key) is None
    assert rules.starter_rule_count(db_session, gifts) > 0


def test_deleting_a_category_deletes_its_budget_and_keeps_the_others(
    db_session: Session, batch_id: int
) -> None:
    moved = _add_tx(db_session, batch_id, "EXAMPLE GIFT SHOP", category="Gifts & Charity")
    gifts, shopping = _id(db_session, "Gifts & Charity"), _id(db_session, "Shopping")
    budget_store.upsert(db_session, gifts, 5_000)
    budget_store.upsert(db_session, shopping, 9_000)
    db_session.commit()

    categories.delete_category(db_session, gifts, shopping)

    db_session.refresh(moved)
    assert moved.category_id == shopping  # its transactions still move
    remaining = {
        category_id: amount
        for category_id, amount in db_session.execute(
            select(Budget.category_id, Budget.amount_minor)
        )
    }
    assert remaining == {shopping: 9_000}  # the target keeps its own budget, untouched


def test_the_budget_goes_in_the_same_commit_as_the_category(
    db_session: Session, commits: list[int]
) -> None:
    gifts = _id(db_session, "Gifts & Charity")
    budget_store.upsert(db_session, gifts, 5_000)
    db_session.commit()
    commits.clear()
    categories.delete_category(db_session, gifts, _id(db_session, "Shopping"))
    assert len(commits) == 1
    assert db_session.scalars(select(Budget)).all() == []


def test_a_failure_part_way_keeps_the_budget(db_session: Session) -> None:
    gifts = _id(db_session, "Gifts & Charity")
    budget_store.upsert(db_session, gifts, 5_000)
    db_session.commit()

    def fail(_session: Session) -> None:
        raise SQLAlchemyError("disk full")

    event.listen(db_session, "before_commit", fail)
    try:
        with pytest.raises(SQLAlchemyError):
            categories.delete_category(db_session, gifts, _id(db_session, "Shopping"))
    finally:
        event.remove(db_session, "before_commit", fail)
    assert db_session.scalars(select(Budget.amount_minor)).all() == [5_000]


def test_renaming_a_category_keeps_its_budget(db_session: Session) -> None:
    gifts = _id(db_session, "Gifts & Charity")
    budget_store.upsert(db_session, gifts, 5_000)
    db_session.commit()
    categories.update_category(db_session, gifts, "Presents", 4)
    rows = {row.name: row.budget_minor for row in categories.list_categories(db_session)}
    assert rows["Presents"] == 5_000


def test_nothing_breaks_when_fees_and_interest_is_deleted(db_session: Session) -> None:
    categories.delete_category(
        db_session, _id(db_session, "Fees & Interest"), _id(db_session, "Other")
    )
    assert "Fees & Interest" not in _names(db_session)
    assignment = rules.load_categoriser(db_session).assign(SUB_MERCHANT, SUB_MERCHANT, "purchase")
    assert assignment.categorised_by == CategorisedBy.STARTER
    assert rules.list_rules(db_session, search="", source="all", page=1).rows


# -- order ---------------------------------------------------------------------------------------


def test_reorder_persists_and_keeps_other_last(db_session: Session) -> None:
    ids = [row.id for row in categories.list_categories(db_session)]
    wanted = [ids[2], ids[0], ids[1]]
    categories.reorder_categories(db_session, wanted)
    names = _names(db_session)
    assert names[:3] == ["Bills & Utilities", "Groceries", "Eating Out & Takeaway"]
    assert names[3] == "Subscriptions"  # the rest keep their old order after the named ones
    assert names[-1] == "Other"


def test_reorder_ignores_unknown_ids_repeats_and_an_attempt_to_move_other(
    db_session: Session,
) -> None:
    rows = categories.list_categories(db_session)
    other = rows[-1].id
    categories.reorder_categories(db_session, [other, 9999, rows[1].id, rows[1].id, rows[0].id])
    names = _names(db_session)
    assert names[:2] == ["Eating Out & Takeaway", "Groceries"]
    assert names[-1] == "Other"
    assert len(names) == 13


def test_reorder_appends_missing_ids_in_their_old_order(db_session: Session) -> None:
    rows = categories.list_categories(db_session)
    categories.reorder_categories(db_session, [rows[5].id])
    names = _names(db_session)
    assert names[0] == rows[5].name
    assert names[1:6] == [row.name for row in rows[:5]]


def test_move_up_and_down_swap_with_the_neighbour(db_session: Session) -> None:
    shopping = _id(db_session, "Shopping")
    categories.move_category(db_session, shopping, categories.UP)
    assert _names(db_session)[5:7] == ["Shopping", "Home & Maintenance"]
    categories.move_category(db_session, shopping, categories.DOWN)
    categories.move_category(db_session, shopping, categories.DOWN)
    assert _names(db_session)[6:8] == ["Fun & Entertainment", "Shopping"]


def test_moving_at_either_end_changes_nothing(db_session: Session) -> None:
    before = _names(db_session)
    categories.move_category(db_session, _id(db_session, "Groceries"), categories.UP)
    categories.move_category(db_session, _id(db_session, "Fees & Interest"), categories.DOWN)
    categories.move_category(db_session, _id(db_session, "Groceries"), "sideways")
    assert _names(db_session) == before


def test_other_cannot_be_moved_and_an_unknown_id_is_not_found(db_session: Session) -> None:
    with pytest.raises(OtherProtectedError):
        categories.move_category(db_session, _id(db_session, "Other"), categories.UP)
    with pytest.raises(CategoryNotFoundError):
        categories.move_category(db_session, 9999, categories.UP)
