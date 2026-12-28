"""The Insights service against a real migrated SQLite database."""

from datetime import UTC, date, datetime

import pytest
from sqlalchemy import select

from spend_tracker.db.models import Category, ImportBatch, Transaction
from spend_tracker.db.repositories import budgets as budget_store
from spend_tracker.db.repositories import insights as queries
from spend_tracker.services import auth, insights, reports
from spend_tracker.services.insights import InsightsReport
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
        description: str = "EXAMPLE SHOP",
        *,
        kind: str = "purchase",
        category: str = "Groceries",
    ) -> None:
        when = date.fromisoformat(day)
        category_id = self.session.scalars(
            select(Category.id).where(Category.name == category)
        ).one()
        self.session.add(
            Transaction(
                original_date=when,
                original_amount_minor=amount_minor,
                original_description=description,
                original_type=kind,
                date=when,
                amount_minor=amount_minor,
                type=kind,
                merchant=description,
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


def _report(session: Session, month: str | None = None) -> InsightsReport:
    return insights.insights_for_month(session, month)


def _fees(report: InsightsReport) -> insights.InsightItem:
    assert len(report.items) == 1
    return report.items[0]


def test_an_empty_database_gives_an_empty_report(db_session: Session, batch_id: int) -> None:
    report = _report(db_session)
    assert not report.has_any_transactions
    assert report.picker is None
    assert report.items == []
    assert report.total_saving_minor == 0
    assert not report.has_saving


def test_fees_in_the_month_are_listed_with_their_amounts(seed: Seeder, db_session: Session) -> None:
    seed.add("2026-11-15", 4218, "INTEREST CHARGED", category="Other")
    seed.add("2026-11-20", 1500, "late fee", category="Other")
    seed.add("2026-11-21", 9900, "EXAMPLE SHOP")
    report = _report(db_session)
    item = _fees(report)
    assert [(each.description, each.amount_minor, each.month) for each in item.transactions] == [
        ("INTEREST CHARGED", 4218, "2026-11"),
        ("late fee", 1500, "2026-11"),
    ]
    assert item.recommendation.amounts == (("month_total", 5718), ("saving", 5718))
    assert report.total_saving_minor == 5718
    assert report.has_saving


def test_the_year_window_covers_the_selected_month_and_the_eleven_before(
    seed: Seeder, db_session: Session
) -> None:
    seed.add("2025-11-10", 70000, "INTEREST CHARGED")  # the 13th month: outside
    seed.add("2025-12-10", 1000, "INTEREST CHARGED")  # the 12th: inside
    seed.add("2026-06-10", 2000, "INTEREST CHARGED")
    seed.add("2026-11-10", 4000, "INTEREST CHARGED")
    seed.add("2026-12-10", 90000, "INTEREST CHARGED")  # a later month: outside
    item = _fees(_report(db_session, "2026-11"))
    assert item.recommendation.saving_minor == 7000
    assert [each.amount_minor for each in item.transactions] == [4000]


def test_refunds_reduce_the_year_total_and_repayments_never_count(
    seed: Seeder, db_session: Session
) -> None:
    seed.add("2026-05-10", 3000, "INTEREST CHARGED")
    seed.add("2026-06-10", 1000, "INTEREST REFUND", kind="refund")
    seed.add("2026-11-10", 2000, "INTEREST CHARGED")
    seed.add("2026-11-11", 50000, "INTEREST PAYMENT", kind="repayment")
    item = _fees(_report(db_session))
    assert item.recommendation.saving_minor == 4000
    assert len(item.transactions) == 1


def test_a_month_with_only_a_refund_gives_no_recommendation(
    seed: Seeder, db_session: Session
) -> None:
    seed.add("2026-11-10", 2000, "INTEREST REFUND", kind="refund")
    assert _report(db_session).items == []


def test_a_year_total_that_is_not_positive_gives_no_recommendation(
    seed: Seeder, db_session: Session
) -> None:
    seed.add("2026-10-10", 5000, "INTEREST REFUND", kind="refund")
    seed.add("2026-11-10", 2000, "INTEREST CHARGED")
    assert _report(db_session).items == []


def test_the_fees_category_alone_is_enough(seed: Seeder, db_session: Session) -> None:
    seed.add("2026-11-10", 9500, "EXAMPLE ANNUAL CHARGE", category="Fees & Interest")
    item = _fees(_report(db_session))
    assert item.recommendation.saving_minor == 9500
    assert "on time" in item.recommendation.detail


def test_the_keywords_still_work_when_the_category_is_renamed_or_deleted(
    seed: Seeder, db_session: Session
) -> None:
    seed.add("2026-11-10", 4218, "INTEREST CHARGED", category="Fees & Interest")
    category = db_session.scalars(select(Category).where(Category.name == "Fees & Interest")).one()
    category.name = "Charges"
    category.name_key = "charges"
    db_session.flush()
    assert _fees(_report(db_session)).recommendation.saving_minor == 4218

    other = db_session.scalars(select(Category).where(Category.is_other.is_(True))).one()
    for row in db_session.scalars(select(Transaction)):
        row.category_id = other.id
    db_session.flush()
    db_session.delete(category)
    db_session.flush()
    assert _fees(_report(db_session)).recommendation.saving_minor == 4218


def test_fewer_than_three_calendar_months_still_returns_fees(
    seed: Seeder, db_session: Session
) -> None:
    seed.add("2026-10-10", 1000)
    seed.add("2026-11-10", 4218, "INTEREST CHARGED")
    report = _report(db_session)
    assert report.months_of_data == 2
    assert not report.enough_history
    assert len(report.items) == 1


def test_exactly_three_calendar_months_is_enough(seed: Seeder, db_session: Session) -> None:
    for day in ("2026-09-10", "2026-10-10", "2026-11-10"):
        seed.add(day, 1000)
    report = _report(db_session)
    assert report.months_of_data == 3
    assert report.enough_history


def test_months_with_gaps_count_the_months_with_data_not_the_span(
    seed: Seeder, db_session: Session
) -> None:
    for day in ("2026-01-10", "2026-06-10", "2026-11-10"):
        seed.add(day, 1000)
    assert _report(db_session).months_of_data == 3


def test_later_months_do_not_count_towards_the_selected_month(
    seed: Seeder, db_session: Session
) -> None:
    for day in ("2026-09-10", "2026-10-10", "2026-11-10"):
        seed.add(day, 1000)
    report = _report(db_session, "2026-10")
    assert report.months_of_data == 2
    assert not report.enough_history


@pytest.mark.parametrize("requested", [None, "banana", "2030-01", "2020-01", "all", "2026-13"])
def test_a_missing_malformed_or_out_of_range_month_shows_the_latest(
    seed: Seeder, db_session: Session, requested: str | None
) -> None:
    seed.add("2026-10-10", 1000)
    seed.add("2026-11-10", 1000)
    assert _report(db_session, requested).month == "2026-11"


def test_the_picker_ends_where_the_data_ends(seed: Seeder, db_session: Session) -> None:
    seed.add("2026-10-10", 1000)
    seed.add("2026-11-10", 1000)
    latest = _report(db_session, "2026-11").picker
    assert latest is not None
    assert (latest.previous, latest.next) == ("2026-10", None)
    earliest = _report(db_session, "2026-10").picker
    assert earliest is not None
    assert (earliest.previous, earliest.next) == (None, "2026-11")


SUBSCRIPTION_KINDS = {"subscriptions", "price_rise"}


def _kinds(report: InsightsReport) -> list[str]:
    """The kinds of the history rules' recommendations (the subscription rules are tested apart:
    a merchant billed every month in these data sets is also a recurring payment)."""
    return [
        str(item.recommendation.kind)
        for item in report.items
        if item.recommendation.kind not in SUBSCRIPTION_KINDS
    ]


def _history(report: InsightsReport) -> list[insights.InsightItem]:
    return [item for item in report.items if item.recommendation.kind not in SUBSCRIPTION_KINDS]


def _seed_creep(seed: Seeder) -> None:
    for month in range(1, 11):
        seed.add(f"2026-{month:02d}-10", 20000, "EXAMPLE DINER", category="Eating Out & Takeaway")
    seed.add("2026-11-10", 29000, "EXAMPLE DINER", category="Eating Out & Takeaway")


def test_history_rules_do_not_run_with_two_months(seed: Seeder, db_session: Session) -> None:
    seed.add("2026-10-10", 20000, "EXAMPLE DINER", category="Eating Out & Takeaway")
    for day in range(1, 21):
        seed.add(f"2026-11-{day:02d}", 550, "EXAMPLE CAFE", category="Other")
    seed.add("2026-11-25", 90000, "EXAMPLE DINER", category="Eating Out & Takeaway")
    report = _report(db_session)
    assert report.items == []
    assert report.above_usual == []


def test_creep_is_listed_with_its_transactions_and_saving(
    seed: Seeder, db_session: Session
) -> None:
    _seed_creep(seed)
    report = _report(db_session)
    [item] = _history(report)
    recommendation = item.recommendation
    assert recommendation.kind == "creep"
    assert recommendation.saving_minor == 9000 * 12
    assert [each.month for each in item.transactions] == ["2026-11"]
    assert [each.id for each in item.transactions] == list(recommendation.transaction_ids)
    assert [each.name for each in report.above_usual] == ["Eating Out & Takeaway"]


def _increase(report: InsightsReport) -> insights.CategoryIncrease:
    [found] = [item.increase for item in report.items if item.recommendation.kind == "creep"]
    assert found is not None
    return found


def _months(increase: insights.CategoryIncrease) -> list[tuple[str, int]]:
    return [(each.month, each.spend_minor) for each in increase.months]


def test_a_category_increase_shows_only_three_previous_months(
    seed: Seeder, db_session: Session
) -> None:
    _seed_creep(seed)
    assert _months(_increase(_report(db_session))) == [
        ("2026-08", 20000),
        ("2026-09", 20000),
        ("2026-10", 20000),
        ("2026-11", 29000),
    ]


def test_a_previous_month_without_spend_shows_zero_and_a_refunded_one_its_net(
    seed: Seeder, db_session: Session
) -> None:
    eating = "Eating Out & Takeaway"
    for month in ("2026-05", "2026-06", "2026-07"):
        seed.add(f"{month}-10", 20000, "EXAMPLE DINER", category=eating)
    seed.add("2026-08-10", 100, "EXAMPLE SHOP")  # a month of data with nothing eaten out
    seed.add("2026-09-10", 1000, "EXAMPLE DINER", category=eating)
    seed.add("2026-09-11", 4000, "EXAMPLE DINER", kind="refund", category=eating)
    seed.add("2026-10-10", 20000, "EXAMPLE DINER", category=eating)
    seed.add("2026-11-10", 40000, "EXAMPLE DINER", category=eating)
    assert _months(_increase(_report(db_session))) == [
        ("2026-08", 0),
        ("2026-09", -3000),
        ("2026-10", 20000),
        ("2026-11", 40000),
    ]


def test_a_merchants_spend_in_another_category_does_not_count(
    seed: Seeder, db_session: Session
) -> None:
    _seed_creep(seed)
    for month in range(1, 12):
        seed.add(f"2026-{month:02d}-12", 50000, "EXAMPLE DINER", category="Shopping")
    seed.add("2026-11-13", 3000, "EXAMPLE BISTRO", category="Eating Out & Takeaway")
    increase = _increase(_report(db_session))
    assert [
        (each.merchant, each.month_minor, each.increase_minor, each.is_new)
        for each in increase.merchants
    ] == [
        ("EXAMPLE DINER", 29000, 9000, False),
        ("EXAMPLE BISTRO", 3000, 3000, True),
    ]


def test_only_a_category_increase_carries_the_months_and_merchants(
    seed: Seeder, db_session: Session
) -> None:
    _seed_creep(seed)
    for day in range(1, 21):
        seed.add(f"2026-11-{day:02d}", 550, "EXAMPLE CAFE", category="Other")
    seed.add("2026-11-25", 4218, "INTEREST CHARGED", category="Fees & Interest")
    items = _report(db_session).items
    assert {str(item.recommendation.kind) for item in items} >= {"creep", "small_purchases", "fees"}
    for item in items:
        assert (item.increase is not None) == (item.recommendation.kind == "creep")


def test_the_merchant_of_a_creeping_category_is_not_also_a_riser(
    seed: Seeder, db_session: Session
) -> None:
    _seed_creep(seed)
    assert _kinds(_report(db_session)) == ["creep"]


def test_small_purchases_link_the_small_purchases_and_skip_the_riser(
    seed: Seeder, db_session: Session
) -> None:
    for month in ("2026-08", "2026-09", "2026-10"):
        seed.add(f"{month}-03", 3000, "EXAMPLE BOOKSHOP", category="Shopping")
    for day in range(1, 21):
        seed.add(f"2026-11-{day:02d}", 550, "EXAMPLE CAFE", category="Other")
    report = _report(db_session)
    assert _kinds(report) == ["small_purchases"]
    [item] = report.items
    assert len(item.transactions) == 20
    assert item.recommendation.saving_minor == 66000


def test_a_refund_in_a_riser_is_linked_with_a_negative_amount(
    seed: Seeder, db_session: Session
) -> None:
    for month in ("2026-08", "2026-09", "2026-10"):
        seed.add(f"{month}-03", 10000, "EXAMPLE BOOKSHOP", category="Shopping")
        seed.add(f"{month}-04", 10000, "EXAMPLE STATIONERS", category="Shopping")
    seed.add("2026-11-03", 17000, "EXAMPLE BOOKSHOP", category="Shopping")
    seed.add("2026-11-04", 1000, "EXAMPLE BOOKSHOP", kind="refund", category="Shopping")
    seed.add("2026-11-05", 4000, "EXAMPLE STATIONERS", category="Shopping")
    report = _report(db_session)
    [item] = _history(report)
    assert item.recommendation.kind == "risers"
    assert [each.amount_minor for each in item.transactions] == [17000, -1000]
    assert item.recommendation.saving_minor == 6000 * 12


def test_merchant_totals_net_refunds_and_ignore_repayments_and_other_months(
    seed: Seeder, db_session: Session
) -> None:
    seed.add("2026-09-03", 10000, "EXAMPLE SHOP")
    seed.add("2026-09-04", 2000, "EXAMPLE SHOP", kind="refund")
    seed.add("2026-09-05", 99999, "EXAMPLE SHOP", kind="repayment")
    seed.add("2026-10-03", 5000, "EXAMPLE SHOP")
    totals = queries.merchant_spend_by_month(db_session, date(2026, 9, 1), date(2026, 10, 1))
    assert totals == [("2026-09", "EXAMPLE SHOP", 8000)]


def test_the_other_category_never_creeps(seed: Seeder, db_session: Session) -> None:
    for month in ("2026-08", "2026-09", "2026-10"):
        seed.add(f"{month}-03", 3000, "EXAMPLE SHOP", category="Other")
    seed.add("2026-11-03", 20000, "EXAMPLE SHOP", category="Other")
    report = _report(db_session)
    assert "creep" not in _kinds(report)
    assert report.above_usual == []


def test_the_total_is_the_sum_of_the_ranked_savings(seed: Seeder, db_session: Session) -> None:
    _seed_creep(seed)
    for day in range(1, 21):
        seed.add(f"2026-11-{day:02d}", 550, "EXAMPLE CAFE", category="Other")
    report = _report(db_session)
    savings = [item.recommendation.saving_minor or 0 for item in report.items]
    assert savings == sorted(savings, reverse=True)
    assert report.total_saving_minor == sum(savings)
    assert set(_kinds(report)) == {"creep", "small_purchases"}


MONTHS = ("2026-08", "2026-09", "2026-10", "2026-11")


def _monthly(
    seed: Seeder,
    description: str,
    amount_minor: int,
    months: tuple[str, ...] = MONTHS,
    category: str = "Subscriptions",
) -> None:
    for month in months:
        seed.add(f"{month}-05", amount_minor, description, category=category)


def test_the_report_holds_the_audit_the_lines_and_the_totals(
    seed: Seeder, db_session: Session
) -> None:
    _monthly(seed, "EXAMPLE STREAM", 1699)
    _monthly(seed, "EXAMPLE MUSIC", 1399, category="Fun & Entertainment")
    report = _report(db_session)
    assert [
        (line.merchant, line.monthly_minor, line.annual_minor) for line in report.subscriptions
    ] == [
        ("EXAMPLE STREAM", 1699, 20388),
        ("EXAMPLE MUSIC", 1399, 16788),
    ]
    assert report.subscriptions[0].category_name == "Subscriptions"
    assert report.subscriptions[0].last_date == date(2026, 11, 5)
    assert (report.subscriptions_monthly_minor, report.subscriptions_annual_minor) == (3098, 37176)
    [item] = report.items
    assert item.recommendation.key == "audit"
    assert [each.id for each in item.transactions] == list(item.recommendation.transaction_ids)
    assert report.total_saving_minor == 0
    assert not report.has_saving
    assert report.price_rises == []


def test_a_price_rise_has_a_line_and_marks_the_subscription(
    seed: Seeder, db_session: Session
) -> None:
    _monthly(seed, "EXAMPLE STREAM", 1699, ("2026-05", "2026-06", "2026-07", "2026-08", "2026-09"))
    _monthly(seed, "EXAMPLE STREAM", 1699, ("2026-10",))
    _monthly(seed, "EXAMPLE STREAM", 1899, ("2026-11",))
    report = _report(db_session)
    [line] = report.price_rises
    assert (line.merchant, line.month, line.before_minor, line.now_minor) == (
        "EXAMPLE STREAM",
        "2026-11",
        1699,
        1899,
    )
    assert (line.percent, line.extra_per_year_minor) == (12, 2400)
    assert report.subscriptions[0].rise_percent == 12
    rise = next(item for item in report.items if item.recommendation.kind == "price_rise")
    assert rise.recommendation.saving_minor == 2400
    assert [each.amount_minor for each in rise.transactions] == [1699, 1899]
    assert report.total_saving_minor == 2400


def _rise_in_a_callout(seed: Seeder) -> None:
    long_run = ("2026-05", "2026-06", "2026-07", "2026-08", "2026-09", "2026-10")
    _monthly(seed, "EXAMPLE STREAM", 1699, long_run)
    _monthly(seed, "EXAMPLE STREAM", 1899, ("2026-11",))
    _monthly(seed, "EXAMPLE MUSIC", 1399, ("2026-05", *MONTHS))


def test_a_price_rise_inside_a_callout_is_not_counted_twice(
    seed: Seeder, db_session: Session
) -> None:
    _rise_in_a_callout(seed)
    report = _report(db_session)
    category_id = db_session.scalars(
        select(Category.id).where(Category.name == "Subscriptions")
    ).one()
    assert sorted(item.recommendation.key for item in report.items) == sorted(
        ["audit", f"category:{category_id}"]
    )
    assert report.total_saving_minor == (1899 + 1399) * 12
    assert report.total_saving_minor == sum(
        item.recommendation.saving_minor or 0 for item in report.items
    )
    [line] = report.price_rises
    assert line.merchant == "EXAMPLE STREAM"
    assert (
        next(s for s in report.subscriptions if s.merchant == "EXAMPLE STREAM").rise_percent == 12
    )


def test_a_rise_hidden_by_a_callout_comes_back_once_its_subscription_is_dismissed(
    seed: Seeder, db_session: Session
) -> None:
    _rise_in_a_callout(seed)
    insights.dismiss(db_session, "subscriptions", "EXAMPLE STREAM", "2026-11")
    report = _report(db_session)
    rise = next(item for item in report.items if item.recommendation.kind == "price_rise")
    assert rise.recommendation.saving_minor == 2400
    assert report.total_saving_minor == sum(
        item.recommendation.saving_minor or 0 for item in report.items
    )
    insights.dismiss(db_session, "price_rise", "EXAMPLE STREAM", "2026-11")
    assert all(item.recommendation.kind != "price_rise" for item in _report(db_session).items)


def test_the_fees_entry_has_a_stable_key_and_can_be_dismissed_and_restored(
    seed: Seeder, db_session: Session
) -> None:
    for month in ("2026-09", "2026-10", "2026-11"):
        seed.add(f"{month}-03", 5000, "EXAMPLE FRESHWAY 3021")
    seed.add("2026-11-15", 4218, "INTEREST CHARGED", category="Fees & Interest")
    [item] = [i for i in _report(db_session).items if i.recommendation.kind == "fees"]
    assert item.recommendation.key == "fees"

    insights.dismiss(db_session, "fees", "fees", "2026-11")
    assert not [i for i in _report(db_session).items if i.recommendation.kind == "fees"]

    insights.undismiss(db_session, "fees", "fees")
    assert [
        i.recommendation.key for i in _report(db_session).items if i.recommendation.key == "fees"
    ]


def test_the_history_note_is_on_the_report(seed: Seeder, db_session: Session) -> None:
    seed.add("2026-11-05", 1699, "EXAMPLE STREAM", category="Subscriptions")
    assert _report(db_session).history_note == (
        "Import at least 3 months of statements for recommendations"
    )


def test_one_month_of_data_shows_the_note_and_no_audit(seed: Seeder, db_session: Session) -> None:
    seed.add("2026-11-05", 1699, "EXAMPLE STREAM", category="Subscriptions")
    report = _report(db_session)
    assert not report.enough_history
    assert report.items == []
    assert report.subscriptions == []


def test_the_subscription_rules_run_without_enough_history_when_three_charges_exist(
    seed: Seeder, db_session: Session
) -> None:
    _monthly(seed, "EXAMPLE STREAM", 1699, ("2026-09", "2026-10", "2026-11"))
    seed.add("2026-11-09", 100, "EXAMPLE SHOP")
    report = _report(db_session)
    assert report.enough_history
    assert [line.merchant for line in report.subscriptions] == ["EXAMPLE STREAM"]


def test_a_stopped_subscription_is_not_listed_in_the_later_month(
    seed: Seeder, db_session: Session
) -> None:
    _monthly(seed, "EXAMPLE STREAM", 1699, ("2026-08", "2026-09", "2026-10"))
    seed.add("2026-11-09", 100, "EXAMPLE SHOP")
    assert _report(db_session).subscriptions == []
    assert [line.merchant for line in _report(db_session, "2026-10").subscriptions] == [
        "EXAMPLE STREAM"
    ]


def test_a_new_subscription_in_a_callout_category_has_no_separate_entry(
    seed: Seeder, db_session: Session
) -> None:
    months = ("2026-09", "2026-10", "2026-11")
    _monthly(seed, "EXAMPLE STREAM", 1699, months)
    _monthly(seed, "EXAMPLE MUSIC", 1399, months)
    report = _report(db_session)
    category_id = db_session.scalars(
        select(Category.id).where(Category.name == "Subscriptions")
    ).one()
    keys = sorted(item.recommendation.key for item in report.items)
    assert keys == sorted(["audit", f"category:{category_id}"])
    assert all(line.is_new for line in report.subscriptions)


def test_a_new_subscription_in_a_category_of_its_own_gets_an_entry(
    seed: Seeder, db_session: Session
) -> None:
    _monthly(seed, "EXAMPLE STREAM", 1699, ("2026-09", "2026-10", "2026-11"))
    seed.add("2026-08-02", 100, "EXAMPLE SHOP")
    report = _report(db_session)
    keys = sorted(item.recommendation.key for item in report.items)
    assert keys == ["audit", "new:EXAMPLE STREAM"]
    assert report.total_saving_minor == 20388


def test_candidate_charges_cover_only_merchants_billed_in_the_month(
    seed: Seeder, db_session: Session
) -> None:
    seed.add("2026-10-05", 1000, "EXAMPLE STREAM")
    seed.add("2026-11-05", 1000, "EXAMPLE STREAM")
    seed.add("2026-10-06", 2000, "EXAMPLE GONE")
    seed.add("2026-11-07", 500, "EXAMPLE REFUNDED", kind="refund")
    rows = queries.recurring_candidate_charges(
        db_session, date(2026, 10, 1), date(2026, 12, 1), date(2026, 11, 1)
    )
    assert [(row.merchant, row.date.day) for row in rows] == [
        ("EXAMPLE STREAM", 5),
        ("EXAMPLE STREAM", 5),
    ]


def test_first_purchase_dates_look_at_all_history(seed: Seeder, db_session: Session) -> None:
    seed.add("2024-03-09", 1000, "EXAMPLE STREAM")
    seed.add("2026-11-05", 1000, "EXAMPLE STREAM")
    seed.add("2026-10-05", 1000, "EXAMPLE GONE")
    dates = queries.first_purchase_dates(db_session, date(2026, 11, 1), date(2026, 12, 1))
    assert dates == {"EXAMPLE STREAM": date(2024, 3, 9)}


# -- budgets (T023) ------------------------------------------------------------------------------


def _budget(session: Session, category: str, amount_minor: int) -> None:
    category_id = session.scalars(select(Category.id).where(Category.name == category)).one()
    budget_store.upsert(session, category_id, amount_minor)
    session.commit()


def test_the_report_carries_the_budgets_without_enough_history(
    seed: Seeder, db_session: Session
) -> None:
    seed.add("2026-11-03", 68_000)
    _budget(db_session, "Groceries", 60_000)
    report = _report(db_session)
    assert not report.enough_history
    [line] = report.budgets
    assert (line.name, line.spend_minor, line.over_minor, line.is_over) == (
        "Groceries",
        68_000,
        8_000,
        True,
    )


def test_the_budgets_use_the_selected_months_spend(seed: Seeder, db_session: Session) -> None:
    seed.add("2026-10-03", 10_000)
    seed.add("2026-11-03", 68_000)
    _budget(db_session, "Groceries", 60_000)
    [october] = _report(db_session, "2026-10").budgets
    [november] = _report(db_session, "2026-11").budgets
    assert (october.is_over, october.spend_minor) == (False, 10_000)
    assert (november.is_over, november.spend_minor) == (True, 68_000)


def test_the_budgets_match_the_dashboards_over_budget_set(
    seed: Seeder, db_session: Session
) -> None:
    seed.add("2026-11-03", 68_000)
    seed.add("2026-11-04", 5_000, category="Shopping")
    seed.add("2026-11-05", 3_000, category="Fun & Entertainment", kind="refund")
    _budget(db_session, "Groceries", 60_000)
    _budget(db_session, "Shopping", 5_000)  # exactly the budget
    _budget(db_session, "Fun & Entertainment", 100)  # refunds beat purchases
    from_insights = [line for line in _report(db_session).budgets if line.is_over]
    dashboard = reports.monthly_dashboard(db_session, month=None, search="", category_id=None)
    assert from_insights == dashboard.over_budget
    assert [line.name for line in from_insights] == ["Groceries"]


def test_suggestions_are_only_built_when_asked(seed: Seeder, db_session: Session) -> None:
    seed.add("2026-11-03", 90_000)
    assert _report(db_session).suggestions is None
    asked = insights.insights_for_month(db_session, None, suggest=True)
    assert asked.suggestions is not None
    assert [(s.name, s.suggested_minor) for s in asked.suggestions] == [("Groceries", 27_000)]


def test_an_empty_database_has_no_budgets_or_suggestions(
    db_session: Session, batch_id: int
) -> None:
    report = insights.insights_for_month(db_session, None, suggest=True)
    assert (report.budgets, report.suggestions) == ([], None)
