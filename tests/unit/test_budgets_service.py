"""Budgets against a real migrated SQLite database: setting, how a month stands, suggestions."""

from collections.abc import Iterator
from datetime import UTC, date, datetime

import pytest
from sqlalchemy import event, select

from spend_tracker.db.models import Budget, Category, ImportBatch, Transaction
from spend_tracker.domain.budgets import amount_text
from spend_tracker.domain.errors import (
    BudgetAmountError,
    CategoryNotFoundError,
    InvalidBudgetsError,
)
from spend_tracker.domain.thresholds import MAX_AMOUNT_MINOR
from spend_tracker.services import auth, budgets, categories
from spend_tracker.services.session import Session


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


def _id(session: Session, name: str) -> int:
    return session.scalars(select(Category.id).where(Category.name == name)).one()


def _amounts(session: Session) -> dict[str, int]:
    """Budgets as ``{category name: amount_minor}``."""
    return {
        name: amount
        for name, amount in session.execute(
            select(Category.name, Budget.amount_minor).join(
                Budget, Budget.category_id == Category.id
            )
        )
    }


class Seeder:
    def __init__(self, session: Session) -> None:
        batch = ImportBatch(
            created_at=datetime(2026, 12, 1, tzinfo=UTC),
            file_names=["a.pdf"],
            imported_count=0,
            duplicate_count=0,
        )
        session.add(batch)
        session.commit()
        self.session = session
        self.batch = batch.id

    def add(self, day: str, amount_minor: int, *, category: str, kind: str = "purchase") -> None:
        when = date.fromisoformat(day)
        self.session.add(
            Transaction(
                original_date=when,
                original_amount_minor=amount_minor,
                original_description="EXAMPLE SHOP",
                original_type=kind,
                date=when,
                amount_minor=amount_minor,
                type=kind,
                merchant="EXAMPLE SHOP",
                category_id=_id(self.session, category),
                note=None,
                edited=False,
                categorised_by="none",
                reviewed=False,
                import_batch_id=self.batch,
            )
        )
        self.session.flush()


@pytest.fixture
def seed(db_session: Session) -> Seeder:
    return Seeder(db_session)


@pytest.fixture
def commits(db_session: Session) -> Iterator[list[int]]:
    seen: list[int] = []

    def count(_session: Session) -> None:
        seen.append(1)

    event.listen(db_session, "after_commit", count)
    yield seen
    event.remove(db_session, "after_commit", count)


# -- set, change, clear -------------------------------------------------------------------------


def test_a_budget_is_set_changed_and_cleared(db_session: Session) -> None:
    groceries = _id(db_session, "Groceries")
    assert budgets.set_budget(db_session, groceries, "600") == 60_000
    assert _amounts(db_session) == {"Groceries": 60_000}
    assert budgets.set_budget(db_session, groceries, "1,234.50") == 123_450
    assert _amounts(db_session) == {"Groceries": 123_450}
    assert budgets.set_budget(db_session, groceries, "  ") is None
    assert _amounts(db_session) == {}


def test_clearing_a_budget_that_does_not_exist_is_not_an_error(db_session: Session) -> None:
    assert budgets.set_budget(db_session, _id(db_session, "Groceries"), "") is None
    assert _amounts(db_session) == {}


def test_other_can_have_a_budget(db_session: Session) -> None:
    assert budgets.set_budget(db_session, _id(db_session, "Other"), "50") == 5_000


@pytest.mark.parametrize(
    ("typed", "message"),
    [
        ("0", "Enter an amount greater than zero"),
        ("abc", "Enter an amount greater than zero"),
        ("-5", "Enter an amount greater than zero"),
        ("$5", "Enter an amount greater than zero"),
        ("5.123", "Enter an amount greater than zero"),
        ("10000000", "Amount is too large"),
    ],
)
def test_a_bad_amount_changes_nothing(db_session: Session, typed: str, message: str) -> None:
    groceries = _id(db_session, "Groceries")
    budgets.set_budget(db_session, groceries, "600")
    with pytest.raises(BudgetAmountError) as caught:
        budgets.set_budget(db_session, groceries, typed)
    assert caught.value.message == message
    assert _amounts(db_session) == {"Groceries": 60_000}


def test_an_unknown_category_is_refused_before_anything_is_written(
    db_session: Session, commits: list[int]
) -> None:
    with pytest.raises(CategoryNotFoundError):
        budgets.set_budget(db_session, 9_999, "600")
    assert _amounts(db_session) == {}
    assert commits == []


def test_setting_a_budget_is_one_commit(db_session: Session, commits: list[int]) -> None:
    budgets.set_budget(db_session, _id(db_session, "Groceries"), "600")
    assert len(commits) == 1


# -- saving several ------------------------------------------------------------------------------


def test_saving_several_skips_blank_rows_and_never_clears(db_session: Session) -> None:
    groceries, shopping, fun = (
        _id(db_session, name) for name in ("Groceries", "Shopping", "Fun & Entertainment")
    )
    budgets.set_budget(db_session, fun, "75")
    saved = budgets.save_budgets(db_session, [(groceries, "630"), (shopping, "  "), (fun, "")])
    assert saved == 1
    assert _amounts(db_session) == {"Groceries": 63_000, "Fun & Entertainment": 7_500}


def test_one_bad_row_refuses_the_whole_save_and_names_each_bad_row(
    db_session: Session, commits: list[int]
) -> None:
    groceries, shopping, fun = (
        _id(db_session, name) for name in ("Groceries", "Shopping", "Fun & Entertainment")
    )
    with pytest.raises(InvalidBudgetsError) as caught:
        budgets.save_budgets(
            db_session, [(groceries, "630"), (shopping, "abc"), (fun, "99999999"), (9_999, "5")]
        )
    assert caught.value.errors == {
        shopping: "Enter an amount greater than zero",
        fun: "Amount is too large",
        9_999: "That category doesn't exist",
    }
    assert _amounts(db_session) == {}
    assert commits == []


def test_saving_several_is_one_commit(db_session: Session, commits: list[int]) -> None:
    budgets.save_budgets(
        db_session, [(_id(db_session, "Groceries"), "630"), (_id(db_session, "Shopping"), "40")]
    )
    assert len(commits) == 1


# -- how a month stands --------------------------------------------------------------------------


def test_budget_lines_come_in_category_order_with_over_left_and_percent(
    db_session: Session,
) -> None:
    groceries, eating, shopping = (
        _id(db_session, name) for name in ("Groceries", "Eating Out & Takeaway", "Shopping")
    )
    for category_id, amount in ((shopping, "450"), (groceries, "900"), (eating, "400")):
        budgets.set_budget(db_session, category_id, amount)
    lines = budgets.budget_lines(
        db_session, {groceries: 84_230, eating: 48_675, shopping: 40_115, 9_999: 1}
    )
    assert [line.name for line in lines] == ["Groceries", "Eating Out & Takeaway", "Shopping"]
    first, second, third = lines
    assert (first.left_minor, first.over_minor, first.percent, first.is_over) == (
        5_770,
        0,
        94,
        False,
    )
    assert (second.left_minor, second.over_minor, second.percent, second.is_over) == (
        0,
        8_675,
        100,
        True,
    )
    assert (third.left_minor, third.percent, third.is_over) == (4_885, 89, False)


def test_a_budgeted_category_without_spend_is_on_track_with_an_empty_bar(
    db_session: Session,
) -> None:
    budgets.set_budget(db_session, _id(db_session, "Shopping"), "50")
    [line] = budgets.budget_lines(db_session, {})
    assert (line.spend_minor, line.left_minor, line.percent, line.is_over) == (0, 5_000, 0, False)


def test_budget_lines_are_one_query_however_many_budgets_there_are(db_session: Session) -> None:
    for name in ("Groceries", "Shopping", "Fun & Entertainment", "Other"):
        budgets.set_budget(db_session, _id(db_session, name), "10")
    statements: list[str] = []

    def record(_conn: object, _cursor: object, statement: str, *_rest: object) -> None:
        statements.append(statement)

    engine = db_session.get_bind()
    event.listen(engine, "before_cursor_execute", record)
    try:
        assert len(budgets.budget_lines(db_session, {})) == 4
    finally:
        event.remove(engine, "before_cursor_execute", record)
    assert len(statements) == 1


def test_budget_amounts_map_category_ids(db_session: Session) -> None:
    groceries = _id(db_session, "Groceries")
    budgets.set_budget(db_session, groceries, "600")
    assert budgets.budget_amounts(db_session) == {groceries: 60_000}


# -- suggestions ---------------------------------------------------------------------------------


def test_the_suggestion_is_ten_percent_below_the_three_month_average_to_ten_dollars(
    db_session: Session, seed: Seeder
) -> None:
    for month in ("2026-07", "2026-08", "2026-09", "2026-10"):
        seed.add(f"{month}-10", 70_000, category="Groceries")
    [suggestion] = budgets.suggest_budgets(db_session, "2026-10")
    assert (suggestion.name, suggestion.suggested_minor, suggestion.current_minor) == (
        "Groceries",
        63_000,
        None,
    )


def test_a_very_large_spend_is_suggested_as_the_largest_amount_that_can_be_saved(
    db_session: Session, seed: Seeder
) -> None:
    seed.add("2026-10-10", MAX_AMOUNT_MINOR * 4, category="Groceries")
    [suggestion] = budgets.suggest_budgets(db_session, "2026-10")
    assert suggestion.suggested_minor == MAX_AMOUNT_MINOR
    groceries = _id(db_session, "Groceries")
    budgets.save_budgets(db_session, [(groceries, amount_text(suggestion.suggested_minor))])
    assert _amounts(db_session) == {"Groceries": MAX_AMOUNT_MINOR}


def test_an_unknown_category_in_a_bulk_save_refuses_it_all_and_saves_nothing(
    db_session: Session,
) -> None:
    groceries = _id(db_session, "Groceries")
    with pytest.raises(InvalidBudgetsError) as caught:
        budgets.save_budgets(db_session, [(groceries, "50"), (987_654, "20")])
    assert caught.value.errors == {987_654: CategoryNotFoundError().message}
    assert _amounts(db_session) == {}


def test_the_window_is_the_three_calendar_months_ending_with_the_selected_month(
    db_session: Session, seed: Seeder
) -> None:
    seed.add("2026-07-31", 900_000, category="Groceries")  # the month before the window
    seed.add("2026-08-01", 30_000, category="Groceries")
    seed.add("2026-09-30", 30_000, category="Groceries")
    seed.add("2026-10-31", 30_000, category="Groceries")
    seed.add("2026-11-01", 900_000, category="Groceries")  # the month after
    [suggestion] = budgets.suggest_budgets(db_session, "2026-10")
    assert suggestion.suggested_minor == 27_000  # 900.00 / 3 = 300, minus 10%


def test_the_average_divides_by_three_even_with_one_month_of_data(
    db_session: Session, seed: Seeder
) -> None:
    seed.add("2026-10-10", 90_000, category="Groceries")
    [suggestion] = budgets.suggest_budgets(db_session, "2026-10")
    assert suggestion.suggested_minor == 27_000


def test_refunds_net_off_and_repayments_are_ignored(db_session: Session, seed: Seeder) -> None:
    seed.add("2026-10-10", 90_000, category="Groceries")
    seed.add("2026-10-11", 30_000, category="Groceries", kind="refund")
    seed.add("2026-10-12", 500_000, category="Other", kind="repayment")
    [suggestion] = budgets.suggest_budgets(db_session, "2026-10")
    assert (suggestion.name, suggestion.suggested_minor) == ("Groceries", 18_000)


def test_a_category_that_nets_to_zero_or_less_or_rounds_to_nothing_gets_no_row(
    db_session: Session, seed: Seeder
) -> None:
    seed.add("2026-10-10", 10_000, category="Shopping")
    seed.add("2026-10-11", 15_000, category="Shopping", kind="refund")  # negative total
    seed.add("2026-10-12", 1_000, category="Gifts & Charity")
    seed.add("2026-10-13", 1_000, category="Gifts & Charity", kind="refund")  # zero total
    seed.add("2026-10-14", 1_000, category="Fees & Interest")  # $10 over 3 months: rounds to $0
    seed.add("2026-10-15", 70_000, category="Groceries")
    assert [s.name for s in budgets.suggest_budgets(db_session, "2026-10")] == ["Groceries"]


def test_rows_come_in_category_order_and_show_the_current_budget(
    db_session: Session, seed: Seeder
) -> None:
    seed.add("2026-10-10", 60_000, category="Shopping")
    seed.add("2026-10-11", 90_000, category="Groceries")
    budgets.set_budget(db_session, _id(db_session, "Shopping"), "123")
    found = budgets.suggest_budgets(db_session, "2026-10")
    assert [(s.name, s.suggested_minor, s.current_minor) for s in found] == [
        ("Groceries", 27_000, None),
        ("Shopping", 18_000, 12_300),
    ]


def test_suggesting_saves_nothing(db_session: Session, seed: Seeder, commits: list[int]) -> None:
    seed.add("2026-10-10", 90_000, category="Groceries")
    budgets.suggest_budgets(db_session, "2026-10")
    assert _amounts(db_session) == {}
    assert commits == []


# -- categories ----------------------------------------------------------------------------------


def test_the_category_list_carries_each_budget(db_session: Session) -> None:
    budgets.set_budget(db_session, _id(db_session, "Groceries"), "600")
    rows = {row.name: row.budget_minor for row in categories.list_categories(db_session)}
    assert rows["Groceries"] == 60_000
    assert rows["Shopping"] is None
