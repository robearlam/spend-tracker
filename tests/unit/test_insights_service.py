"""The Insights service against a real migrated SQLite database."""

from datetime import UTC, date, datetime

import pytest
from sqlalchemy import select

from spend_tracker.db.models import Category, ImportBatch, Transaction
from spend_tracker.services import auth, insights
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
