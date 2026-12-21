"""The dashboard service against a real migrated SQLite database."""

from datetime import UTC, date, datetime

import pytest
from sqlalchemy import select

from spend_tracker.db.models import Category, ImportBatch, Transaction
from spend_tracker.db.repositories import budgets as budget_store
from spend_tracker.services import auth, reports
from spend_tracker.services.reports import MonthlyDashboard
from spend_tracker.services.session import Session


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


class Seeder:
    def __init__(self, session: Session, batch: int) -> None:
        self.session = session
        self.batch = batch

    def add(
        self,
        day: str,
        amount_minor: int,
        *,
        kind: str = "purchase",
        merchant: str = "EXAMPLE SHOP",
        category: str = "Groceries",
        description: str | None = None,
    ) -> None:
        when = date.fromisoformat(day)
        category_id = self.session.scalars(
            select(Category.id).where(Category.name == category)
        ).one()
        text = description or merchant
        self.session.add(
            Transaction(
                original_date=when,
                original_amount_minor=amount_minor,
                original_description=text,
                original_type=kind,
                date=when,
                amount_minor=amount_minor,
                type=kind,
                merchant=merchant,
                category_id=category_id,
                note=None,
                edited=False,
                categorised_by="none",
                reviewed=False,
                import_batch_id=self.batch,
            )
        )
        self.session.flush()


@pytest.fixture
def seed(db_session: Session, batch_id: int) -> Seeder:
    return Seeder(db_session, batch_id)


def _dashboard(
    session: Session,
    month: str | None = None,
    *,
    search: str = "",
    category_id: int | None = None,
) -> MonthlyDashboard:
    return reports.monthly_dashboard(session, month=month, search=search, category_id=category_id)


def test_with_no_transactions_there_is_nothing_to_show(db_session: Session, batch_id: int) -> None:
    result = _dashboard(db_session)
    assert not result.has_any_transactions
    assert result.picker is None
    assert result.month is None


def test_month_ends_split_between_their_own_months(db_session: Session, seed: Seeder) -> None:
    seed.add("2026-01-31", 1000)
    seed.add("2026-02-01", 250)
    assert _dashboard(db_session, "2026-01").total_minor == 1000
    assert _dashboard(db_session, "2026-02").total_minor == 250


def test_a_leap_day_counts_in_february_and_the_first_of_march_starts_march(
    db_session: Session, seed: Seeder
) -> None:
    seed.add("2024-02-29", 700)
    seed.add("2024-03-01", 90)
    assert _dashboard(db_session, "2024-02").total_minor == 700
    assert _dashboard(db_session, "2024-03").total_minor == 90


def test_a_statement_spanning_two_months_is_split_between_them(
    db_session: Session, seed: Seeder
) -> None:
    for day, amount in [("2026-12-16", 100), ("2026-12-31", 200), ("2027-01-01", 400)]:
        seed.add(day, amount)
    assert _dashboard(db_session, "2026-12").total_minor == 300
    assert _dashboard(db_session, "2027-01").total_minor == 400


def test_refunds_net_against_purchases_and_repayments_never_count(
    db_session: Session, seed: Seeder
) -> None:
    seed.add("2026-11-03", 5420, category="Groceries", merchant="FRESH")
    seed.add("2026-11-05", 1500, kind="refund", category="Groceries", merchant="FRESH")
    seed.add("2026-11-10", 50000, kind="repayment", category="Other", merchant="PAYMENT")
    result = _dashboard(db_session)
    assert result.total_minor == 3920
    assert result.purchase_refund_count == 2
    assert (result.transaction_count, result.repayment_count) == (3, 1)
    assert [(c.name, c.spend_minor) for c in result.categories] == [("Groceries", 3920)]
    assert [m.name for m in result.top_merchants] == ["FRESH"]


def test_a_category_whose_refunds_exceed_its_purchases_totals_negative(
    db_session: Session, seed: Seeder
) -> None:
    seed.add("2026-11-03", 5420, category="Groceries")
    seed.add("2026-11-05", 1500, kind="refund", category="Shopping", merchant="ONLINE")
    result = _dashboard(db_session)
    assert result.total_minor == 3920
    assert [(c.name, c.spend_minor, c.share_tenths) for c in result.categories] == [
        ("Groceries", 5420, 1000),  # a share is of the positive spends, as the doughnut draws it
        ("Shopping", -1500, None),
    ]
    assert [c.name for c in result.chart_categories] == ["Groceries"]


def test_shares_sum_to_a_hundred_percent_over_the_positive_rows(
    db_session: Session, seed: Seeder
) -> None:
    seed.add("2026-11-03", 30_000, category="Groceries")
    seed.add("2026-11-03", 20_000, category="Transport & Fuel")
    seed.add("2026-11-04", 7_000, category="Shopping")
    seed.add("2026-11-05", 5_000, kind="refund", category="Health & Personal Care", merchant="X")
    result = _dashboard(db_session)
    shares = {c.name: c.share_tenths for c in result.categories}
    assert shares["Health & Personal Care"] is None
    positive = [value for value in shares.values() if value is not None]
    assert abs(sum(positive) - 1000) <= len(positive)  # within rounding
    assert shares["Groceries"] == 526  # 30,000 of the 57,000 positive spend, not of the 52,000 net
    chart_total = sum(c.spend_minor for c in result.chart_categories)
    assert chart_total == 57_000


def test_a_change_that_rounds_to_zero_percent_has_no_percentage_but_keeps_its_amount(
    db_session: Session, seed: Seeder
) -> None:
    seed.add("2026-10-03", 100_000)
    seed.add("2026-11-03", 100_001)
    change = _dashboard(db_session, "2026-11").versus_previous
    assert change is not None
    assert change.amount_minor == 1
    assert change.percent_tenths is None


def test_categories_are_ordered_by_spend_then_sort_order(db_session: Session, seed: Seeder) -> None:
    seed.add("2026-11-03", 500, category="Shopping")
    seed.add("2026-11-03", 500, category="Groceries")
    seed.add("2026-11-03", 900, category="Transport & Fuel")
    names = [c.name for c in _dashboard(db_session).categories]
    assert names[0] == "Transport & Fuel"
    assert names[1:] == sorted(names[1:], key=["Groceries", "Shopping"].index)


def test_shares_are_tenths_of_the_total(db_session: Session, seed: Seeder) -> None:
    seed.add("2026-11-03", 842_30, category="Groceries")
    seed.add("2026-11-03", 2_570_30, category="Shopping")
    result = _dashboard(db_session)
    assert {c.name: c.share_tenths for c in result.categories} == {
        "Groceries": 247,
        "Shopping": 753,
    }


def test_edited_effective_values_are_used_not_the_originals(
    db_session: Session, seed: Seeder
) -> None:
    seed.add("2026-11-03", 1000)
    found = db_session.scalars(select(Transaction)).one()
    found.date = date(2026, 12, 2)
    found.amount_minor = 4000
    db_session.flush()
    seed.add("2026-11-20", 1)
    assert _dashboard(db_session, "2026-11").total_minor == 1
    assert _dashboard(db_session, "2026-12").total_minor == 4000


def test_the_latest_month_is_the_default_and_bad_months_fall_back(
    db_session: Session, seed: Seeder
) -> None:
    seed.add("2026-09-03", 100)
    seed.add("2026-11-03", 300)
    assert _dashboard(db_session).month == "2026-11"
    for bad in ("2030-01", "2026-08", "nonsense", "all", ""):
        assert _dashboard(db_session, bad).month == "2026-11"
    picked = _dashboard(db_session, "2026-10")  # in range, with no rows of its own
    assert picked.month == "2026-10"
    assert (picked.picker.previous, picked.picker.next) == ("2026-09", "2026-11")  # type: ignore[union-attr]


def test_the_picker_is_disabled_at_both_ends(db_session: Session, seed: Seeder) -> None:
    seed.add("2026-09-03", 100)
    seed.add("2026-11-03", 300)
    first = _dashboard(db_session, "2026-09").picker
    last = _dashboard(db_session, "2026-11").picker
    assert first is not None
    assert last is not None
    assert (first.previous, first.next) == (None, "2026-10")
    assert (last.previous, last.next) == ("2026-10", None)


def test_the_change_against_the_previous_month(db_session: Session, seed: Seeder) -> None:
    seed.add("2026-10-03", 318_015)
    seed.add("2026-11-03", 341_260)
    change = _dashboard(db_session).versus_previous
    assert change is not None
    assert (change.amount_minor, change.baseline_minor, change.percent_tenths) == (
        23_245,
        318_015,
        73,
    )


def test_a_decrease_is_negative(db_session: Session, seed: Seeder) -> None:
    seed.add("2026-10-03", 10_000)
    seed.add("2026-11-03", 6_000)
    change = _dashboard(db_session).versus_previous
    assert change is not None
    assert (change.amount_minor, change.percent_tenths) == (-4_000, -400)


def test_a_previous_month_before_the_data_start_means_no_earlier_months(
    db_session: Session, seed: Seeder
) -> None:
    seed.add("2026-10-03", 100)
    seed.add("2026-11-03", 200)
    first = _dashboard(db_session, "2026-10")
    assert first.versus_previous is None
    assert first.versus_average is None


def test_a_gap_month_before_is_a_zero_baseline_without_a_percent(
    db_session: Session, seed: Seeder
) -> None:
    seed.add("2026-09-03", 100)
    seed.add("2026-11-03", 200)
    change = _dashboard(db_session).versus_previous
    assert change is not None
    assert (change.amount_minor, change.baseline_minor, change.percent_tenths) == (200, 0, None)


def test_no_change_has_no_percent(db_session: Session, seed: Seeder) -> None:
    seed.add("2026-10-03", 100)
    seed.add("2026-11-03", 100)
    change = _dashboard(db_session).versus_previous
    assert change is not None
    assert (change.amount_minor, change.percent_tenths) == (0, None)


def test_the_average_counts_gap_months_and_rounds_half_away_from_zero(
    db_session: Session, seed: Seeder
) -> None:
    seed.add("2026-08-03", 100)  # data starts in August; September has no rows
    seed.add("2026-10-03", 101)
    seed.add("2026-11-03", 500)
    result = _dashboard(db_session)
    # August, September, October: (100 + 0 + 101) / 3 = 67
    assert result.average_minor == 67
    assert result.versus_average is not None
    assert result.versus_average.amount_minor == 500 - 67


def test_the_average_of_three_months_of_data_uses_only_those_months(
    db_session: Session, seed: Seeder
) -> None:
    for month, amount in [("2026-09", 300), ("2026-10", 600), ("2026-11", 900)]:
        seed.add(f"{month}-03", amount)
    result = _dashboard(db_session)
    assert result.average_minor == 450


def test_the_average_looks_back_twelve_months_only(db_session: Session, seed: Seeder) -> None:
    seed.add("2024-01-03", 1_000_000)  # long before the window
    for month in range(1, 12):
        seed.add(f"2026-{month:02d}-03", 100)
    seed.add("2025-12-03", 100)
    seed.add("2026-12-03", 100)
    result = _dashboard(db_session)
    assert result.month == "2026-12"
    assert result.average_minor == 100  # 2025-12 to 2026-11, twelve months of 100


def test_a_negative_average_baseline_has_no_percent(db_session: Session, seed: Seeder) -> None:
    seed.add("2026-10-03", 500, kind="refund", category="Shopping", merchant="ONLINE")
    seed.add("2026-11-03", 100)
    result = _dashboard(db_session)
    assert result.versus_average is not None
    assert result.versus_average.baseline_minor == -500
    assert result.versus_average.percent_tenths is None


def test_top_merchants_use_the_merchant_name_net_of_refunds_and_skip_non_positive(
    db_session: Session, seed: Seeder
) -> None:
    seed.add("2026-11-03", 5000, merchant="FRESH")
    seed.add("2026-11-04", 1000, merchant="FRESH")
    seed.add("2026-11-05", 2500, merchant="BETA")
    seed.add("2026-11-06", 2500, merchant="ALPHA")
    seed.add("2026-11-07", 900, merchant="GONE")
    seed.add("2026-11-08", 900, kind="refund", merchant="GONE")
    seed.add("2026-11-09", 100, kind="refund", merchant="NEGATIVE")
    merchants = _dashboard(db_session).top_merchants
    assert [(m.name, m.spend_minor, m.count) for m in merchants] == [
        ("FRESH", 6000, 2),
        ("ALPHA", 2500, 1),  # a tie goes to the name that sorts first
        ("BETA", 2500, 1),
    ]
    assert [m.bar_percent for m in merchants] == [100, 42, 42]


def test_at_most_ten_merchants_are_listed(db_session: Session, seed: Seeder) -> None:
    for number in range(12):
        seed.add("2026-11-03", 1000 + number, merchant=f"SHOP {number:02d}")
    merchants = _dashboard(db_session).top_merchants
    assert len(merchants) == 10
    assert merchants[0].name == "SHOP 11"


def test_spend_over_time_covers_twelve_months_ending_at_the_selected_one(
    db_session: Session, seed: Seeder
) -> None:
    seed.add("2026-11-03", 100)
    seed.add("2026-10-03", 100)
    series = _dashboard(db_session).over_time
    assert series.months[0] == "2025-12"
    assert series.months[-1] == "2026-11"
    assert len(series.months) == 12
    assert series.selected_index == 11
    assert all(len(s.values_minor) == 12 for s in series.series)


def test_spend_over_time_names_the_top_five_and_sums_the_rest(
    db_session: Session, seed: Seeder
) -> None:
    amounts = {
        "Groceries": 700,
        "Shopping": 600,
        "Transport & Fuel": 500,
        "Subscriptions": 400,
        "Home & Maintenance": 300,
        "Other": 200,
        "Bills & Utilities": 100,
    }
    for name, amount in amounts.items():
        seed.add("2026-11-03", amount, category=name)
    series = _dashboard(db_session).over_time.series
    assert [s.label for s in series] == [
        "Groceries",
        "Shopping",
        "Transport & Fuel",
        "Subscriptions",
        "Home & Maintenance",
        "All other categories",
    ]
    assert series[-1].colour_index == 13
    assert series[-1].values_minor[-1] == 300  # Other and Bills & Utilities


def test_spend_over_time_clamps_a_negative_category_month_to_zero(
    db_session: Session, seed: Seeder
) -> None:
    seed.add("2026-10-03", 800, category="Shopping")
    seed.add("2026-11-03", 300, kind="refund", category="Shopping", merchant="ONLINE")
    seed.add("2026-11-03", 100, category="Groceries")
    series = {s.label: s.values_minor for s in _dashboard(db_session).over_time.series}
    assert series["Shopping"][-2:] == [800, 0]


def test_a_month_in_range_with_only_repayments_has_no_spending(
    db_session: Session, seed: Seeder
) -> None:
    seed.add("2026-10-03", 1000, kind="repayment", category="Other", merchant="PAYMENT")
    seed.add("2026-11-03", 1000, kind="repayment", category="Other", merchant="PAYMENT")
    result = _dashboard(db_session)
    assert not result.has_spending
    assert result.total_minor == 0
    assert not result.over_time.has_spending
    assert result.transaction_count == 1


def test_the_transactions_card_shows_the_first_eight_newest_first(
    db_session: Session, seed: Seeder
) -> None:
    for day in range(1, 11):
        seed.add(f"2026-11-{day:02d}", 100 * day, merchant=f"SHOP {day:02d}")
    card = _dashboard(db_session).transactions
    assert card.shown == 8
    assert card.total_count == 10
    assert card.rows[0].merchant == "SHOP 10"


def test_search_and_category_narrow_only_the_transactions_card(
    db_session: Session, seed: Seeder
) -> None:
    seed.add("2026-11-03", 100, merchant="BAKERY", category="Groceries")
    seed.add("2026-11-04", 200, merchant="CINEMA", category="Subscriptions")
    plain = _dashboard(db_session)
    searched = _dashboard(db_session, search="bak")
    assert [row.merchant for row in searched.transactions.rows] == ["BAKERY"]
    assert searched.transactions.total_count == 1
    assert searched.categories == plain.categories
    assert searched.total_minor == plain.total_minor
    category_id = next(o.id for o in plain.transactions.categories if o.name == "Subscriptions")
    by_category = _dashboard(db_session, category_id=category_id)
    assert [row.merchant for row in by_category.transactions.rows] == ["CINEMA"]
    assert _dashboard(db_session, category_id=99_999).transactions.category_id is None


def test_the_transactions_card_counts_repayments(db_session: Session, seed: Seeder) -> None:
    seed.add("2026-11-03", 100)
    seed.add("2026-11-04", 5000, kind="repayment", category="Other", merchant="PAYMENT")
    card = _dashboard(db_session).transactions
    assert card.total_count == 2
    assert [row.type for row in card.rows] == ["repayment", "purchase"]


# -- budgets (T023) ------------------------------------------------------------------------------


def _budget(session: Session, category: str, amount_minor: int) -> None:
    category_id = session.scalars(select(Category.id).where(Category.name == category)).one()
    budget_store.upsert(session, category_id, amount_minor)
    session.commit()


def test_budgets_are_listed_in_category_order_and_attached_to_their_rows(
    db_session: Session, seed: Seeder
) -> None:
    seed.add("2026-11-03", 68_000)
    seed.add("2026-11-04", 4_000, category="Shopping")
    _budget(db_session, "Shopping", 45_000)
    _budget(db_session, "Groceries", 60_000)
    result = _dashboard(db_session)
    assert [line.name for line in result.budgets] == ["Groceries", "Shopping"]
    by_name = {row.name: row.budget for row in result.categories}
    assert by_name["Groceries"] is not None
    assert by_name["Groceries"].is_over
    assert by_name["Shopping"] is not None
    assert not by_name["Shopping"].is_over
    assert [line.name for line in result.over_budget] == ["Groceries"]
    assert result.on_track_count == 1


def test_spend_equal_to_the_budget_is_on_track_and_one_cent_more_is_over(
    db_session: Session, seed: Seeder
) -> None:
    seed.add("2026-11-03", 60_000)
    _budget(db_session, "Groceries", 60_000)
    assert _dashboard(db_session).over_budget == []
    seed.add("2026-11-04", 1)
    [line] = _dashboard(db_session).over_budget
    assert line.over_minor == 1


def test_a_budgeted_category_with_no_spend_this_month_is_on_track(
    db_session: Session, seed: Seeder
) -> None:
    seed.add("2026-10-03", 99_000)
    seed.add("2026-11-03", 100, category="Shopping")
    _budget(db_session, "Groceries", 60_000)
    result = _dashboard(db_session)
    assert [(line.name, line.spend_minor) for line in result.budgets] == [("Groceries", 0)]
    assert result.over_budget == []
    assert result.on_track_count == 1
    assert [row.budget for row in result.categories] == [None]


def test_a_negative_month_total_with_a_budget_is_on_track_with_an_empty_bar(
    db_session: Session, seed: Seeder
) -> None:
    seed.add("2026-11-03", 1_000)
    seed.add("2026-11-04", 3_000, kind="refund")
    _budget(db_session, "Groceries", 500)
    [line] = _dashboard(db_session).budgets
    assert (line.spend_minor, line.is_over, line.percent) == (-2_000, False, 0)


def test_no_budgets_means_no_lines(db_session: Session, seed: Seeder) -> None:
    seed.add("2026-11-03", 1_000)
    result = _dashboard(db_session)
    assert (result.budgets, result.over_budget, result.on_track_count) == ([], [], 0)
    assert [row.budget for row in result.categories] == [None]
