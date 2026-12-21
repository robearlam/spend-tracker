"""Dismissing recommendations and subscriptions, and the dashboard's top three."""

from datetime import UTC, date, datetime

import pytest
from sqlalchemy import select

from spend_tracker.db.models import Category, ImportBatch, Transaction
from spend_tracker.domain.errors import RecommendationNotFoundError
from spend_tracker.services import auth, insights
from spend_tracker.services.insights import InsightsReport
from spend_tracker.services.session import Session

DINING = "Eating Out & Takeaway"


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
                original_type="purchase",
                date=when,
                amount_minor=amount_minor,
                type="purchase",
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

    def monthly(self, months: list[str], day: int, description: str, amount_minor: int) -> None:
        for month in months:
            self.add(f"{month}-{day:02d}", amount_minor, description, category="Subscriptions")


@pytest.fixture
def seed(db_session: Session, batch_id: int) -> Seeder:
    return Seeder(db_session, batch_id)


AUG_TO_NOV = ["2026-08", "2026-09", "2026-10", "2026-11"]


def _report(session: Session, month: str | None = "2026-11") -> InsightsReport:
    return insights.insights_for_month(session, month)


def _merchants(report: InsightsReport) -> list[str]:
    return [line.merchant for line in report.subscriptions]


def _two_subscriptions(seed: Seeder) -> None:
    seed.monthly(AUG_TO_NOV, 5, "EXAMPLE STREAM ONE", 1699)
    seed.monthly(AUG_TO_NOV, 8, "EXAMPLE STREAM TWO", 1399)


def _busy_month(seed: Seeder) -> None:
    """Four recommendations in November 2026, biggest saving first: a creeping category
    ($1,080), frequent small purchases ($660), fees ($42.18) and a price rise ($24)."""
    year_before = [f"2025-{m:02d}" for m in (11, 12)] + [f"2026-{m:02d}" for m in range(1, 11)]
    for index, month in enumerate(year_before):  # $150 and $250 months, averaging $200
        seed.add(
            f"{month}-10", 15000 if index % 2 == 0 else 25000, "EXAMPLE DINER", category=DINING
        )
    seed.add("2026-11-10", 29000, "EXAMPLE DINER", category=DINING)
    for day in range(1, 21):
        seed.add(f"2026-11-{day:02d}", 550, "EXAMPLE CAFE")
    seed.add("2026-11-15", 4218, "INTEREST CHARGED", category="Other")
    seed.monthly(
        ["2026-05", "2026-06", "2026-07", "2026-08", "2026-09", "2026-10"],
        5,
        "EXAMPLE STREAM",
        1699,
    )
    seed.add("2026-11-05", 1899, "EXAMPLE STREAM", category="Subscriptions")


def _kinds(report: InsightsReport) -> list[str]:
    return [str(item.recommendation.kind) for item in report.items]


def test_a_dismissed_subscription_leaves_the_rows_the_audit_and_the_totals(
    db_session: Session, seed: Seeder
) -> None:
    _two_subscriptions(seed)
    before = _report(db_session)
    assert _merchants(before) == ["EXAMPLE STREAM ONE", "EXAMPLE STREAM TWO"]
    entry = insights.dismiss(db_session, "subscriptions", "EXAMPLE STREAM TWO", "2026-11")
    assert (entry.name, entry.amount_minor) == ("EXAMPLE STREAM TWO", 1399)

    after = _report(db_session)
    assert _merchants(after) == ["EXAMPLE STREAM ONE"]
    assert after.subscriptions_monthly_minor == 1699
    assert after.subscriptions_annual_minor == 1699 * 12
    audit = next(item for item in after.items if item.recommendation.key == "audit")
    assert audit.recommendation.amounts == (("monthly", 1699), ("annual", 1699 * 12))
    assert "EXAMPLE STREAM TWO" not in audit.recommendation.detail
    assert "EXAMPLE STREAM TWO" not in " ".join(item.recommendation.detail for item in after.items)
    assert after.total_saving_minor == sum(
        item.recommendation.saving_minor or 0 for item in after.items
    )


def test_dismissing_one_of_two_in_a_category_removes_the_call_out_and_its_saving(
    db_session: Session, seed: Seeder
) -> None:
    _two_subscriptions(seed)
    before = _report(db_session)
    call_out = next(i for i in before.items if i.recommendation.key.startswith("category:"))
    assert call_out.recommendation.saving_minor == (1699 + 1399) * 12
    insights.dismiss(db_session, "subscriptions", "EXAMPLE STREAM TWO", "2026-11")
    after = _report(db_session)
    assert not any(item.recommendation.key.startswith("category:") for item in after.items)
    assert after.total_saving_minor < before.total_saving_minor


def test_a_dismissal_holds_in_a_later_month_while_the_cost_is_unchanged(
    db_session: Session, seed: Seeder
) -> None:
    _two_subscriptions(seed)
    insights.dismiss(db_session, "subscriptions", "EXAMPLE STREAM TWO", "2026-11")
    seed.add("2026-12-05", 1699, "EXAMPLE STREAM ONE", category="Subscriptions")
    seed.add("2026-12-08", 1399, "EXAMPLE STREAM TWO", category="Subscriptions")
    assert _merchants(_report(db_session, "2026-12")) == ["EXAMPLE STREAM ONE"]


@pytest.mark.parametrize("new_price", [1400, 1398])
def test_a_one_unit_change_in_the_monthly_cost_brings_the_subscription_back(
    db_session: Session, seed: Seeder, new_price: int
) -> None:
    _two_subscriptions(seed)
    insights.dismiss(db_session, "subscriptions", "EXAMPLE STREAM TWO", "2026-11")
    seed.add("2026-12-05", 1699, "EXAMPLE STREAM ONE", category="Subscriptions")
    seed.add("2026-12-08", new_price, "EXAMPLE STREAM TWO", category="Subscriptions")
    assert "EXAMPLE STREAM TWO" in _merchants(_report(db_session, "2026-12"))


def test_undo_restores_the_subscription_and_the_totals(db_session: Session, seed: Seeder) -> None:
    _two_subscriptions(seed)
    before = _report(db_session)
    insights.dismiss(db_session, "subscriptions", "EXAMPLE STREAM TWO", "2026-11")
    insights.undismiss(db_session, "subscriptions", "EXAMPLE STREAM TWO")
    after = _report(db_session)
    assert _merchants(after) == _merchants(before)
    assert after.subscriptions_monthly_minor == before.subscriptions_monthly_minor
    assert after.total_saving_minor == before.total_saving_minor


def test_undo_of_something_not_dismissed_is_not_an_error(db_session: Session, seed: Seeder) -> None:
    _two_subscriptions(seed)
    insights.undismiss(db_session, "subscriptions", "EXAMPLE STREAM TWO")
    assert _merchants(_report(db_session)) == ["EXAMPLE STREAM ONE", "EXAMPLE STREAM TWO"]


def test_the_same_merchant_under_two_kinds_is_dismissed_independently(
    db_session: Session, seed: Seeder
) -> None:
    _busy_month(seed)
    before = _report(db_session)
    assert "price_rise" in _kinds(before)
    insights.dismiss(db_session, "price_rise", "EXAMPLE STREAM", "2026-11")
    after = _report(db_session)
    assert "price_rise" not in _kinds(after)
    assert "EXAMPLE STREAM" in _merchants(after)  # the subscription row is untouched
    assert after.price_rises == []

    insights.undismiss(db_session, "price_rise", "EXAMPLE STREAM")
    insights.dismiss(db_session, "subscriptions", "EXAMPLE STREAM", "2026-11")
    only_subscription = _report(db_session)
    assert "EXAMPLE STREAM" not in _merchants(only_subscription)
    assert "price_rise" in _kinds(only_subscription)  # the price rise is untouched


def test_a_dismissed_creep_category_leaves_the_list_and_the_above_usual_card(
    db_session: Session, seed: Seeder
) -> None:
    _busy_month(seed)
    before = _report(db_session)
    creep = next(i for i in before.items if i.recommendation.kind == "creep")
    assert [each.name for each in before.above_usual] == [DINING]
    insights.dismiss(db_session, "creep", creep.recommendation.key, "2026-11")
    after = _report(db_session)
    assert "creep" not in _kinds(after)
    assert after.above_usual == []
    assert after.total_saving_minor == before.total_saving_minor - (
        creep.recommendation.saving_minor or 0
    )


def test_a_one_unit_change_in_a_saving_brings_a_recommendation_back(
    db_session: Session, seed: Seeder
) -> None:
    _busy_month(seed)
    creep = next(i for i in _report(db_session).items if i.recommendation.kind == "creep")
    insights.dismiss(db_session, "creep", creep.recommendation.key, "2026-11")
    assert "creep" not in _kinds(_report(db_session))
    seed.add("2026-11-11", 1, "EXAMPLE DINER", category=DINING)
    returned = _report(db_session)
    assert "creep" in _kinds(returned)
    assert [each.name for each in returned.above_usual] == [DINING]


def test_fees_are_dismissed_under_the_fees_key(db_session: Session, seed: Seeder) -> None:
    seed.add("2026-11-15", 4218, "INTEREST CHARGED", category="Other")
    entry = insights.dismiss(db_session, "fees", "fees", None)
    assert (entry.kind, entry.key, entry.amount_minor) == ("fees", "fees", 4218)
    assert _report(db_session).items == []


def test_dismissing_again_is_idempotent_and_updates_the_amount(
    db_session: Session, seed: Seeder
) -> None:
    seed.add("2026-11-15", 4218, "INTEREST CHARGED", category="Other")
    insights.dismiss(db_session, "fees", "fees", None)
    seed.add("2026-11-16", 100, "INTEREST CHARGED", category="Other")
    assert len(_report(db_session).items) == 1  # the saving changed, so it is back
    entry = insights.dismiss(db_session, "fees", "fees", None)
    assert entry.amount_minor == 4318
    assert _report(db_session).items == []


@pytest.mark.parametrize(
    ("kind", "key"),
    [
        ("subscriptions", "NO SUCH MERCHANT"),
        ("creep", "999999"),
        ("fees", "other"),
        ("budgets", "1"),
        ("nonsense", "fees"),
        ("subscriptions", "audit"),
    ],
)
def test_an_unknown_kind_or_key_cannot_be_dismissed(
    db_session: Session, seed: Seeder, kind: str, key: str
) -> None:
    _two_subscriptions(seed)
    seed.add("2026-11-15", 4218, "INTEREST CHARGED", category="Other")
    with pytest.raises(RecommendationNotFoundError):
        insights.dismiss(db_session, kind, key, "2026-11")


def test_an_unknown_kind_cannot_be_restored(db_session: Session, seed: Seeder) -> None:
    seed.add("2026-11-15", 4218, "INTEREST CHARGED", category="Other")
    with pytest.raises(RecommendationNotFoundError):
        insights.undismiss(db_session, "nonsense", "fees")


def test_with_no_transactions_nothing_can_be_dismissed(db_session: Session, batch_id: int) -> None:
    with pytest.raises(RecommendationNotFoundError):
        insights.dismiss(db_session, "fees", "fees", None)


def test_top_recommendations_is_empty_for_an_empty_account(
    db_session: Session, batch_id: int
) -> None:
    assert insights.top_recommendations(db_session, None) == []


def test_top_recommendations_are_the_first_three_savings_of_the_page(
    db_session: Session, seed: Seeder
) -> None:
    _busy_month(seed)
    full = _report(db_session)
    savings = [item.recommendation.saving_minor for item in full.items]
    assert len(savings) >= 4
    top = insights.top_recommendations(db_session, "2026-11")
    assert len(top) == 3
    assert [item.recommendation.saving_minor for item in top] == savings[:3]
    assert [s or 0 for s in savings[:3]] == sorted((s or 0 for s in savings[:3]), reverse=True)


def test_a_dismissed_recommendation_is_skipped_and_the_fourth_takes_its_place(
    db_session: Session, seed: Seeder
) -> None:
    _busy_month(seed)
    top = insights.top_recommendations(db_session, "2026-11")
    fourth = [i for i in _report(db_session).items if i.recommendation.saving_minor][3]
    first = top[0].recommendation
    insights.dismiss(db_session, str(first.kind), first.key, "2026-11")
    again = insights.top_recommendations(db_session, "2026-11")
    assert [i.recommendation.key for i in again] == [
        top[1].recommendation.key,
        top[2].recommendation.key,
        fourth.recommendation.key,
    ]


def test_top_recommendations_never_include_an_entry_without_a_saving(
    db_session: Session, seed: Seeder
) -> None:
    seed.monthly(AUG_TO_NOV, 5, "EXAMPLE STREAM ONE", 1699)  # only the audit (no saving)
    assert any(item.recommendation.key == "audit" for item in _report(db_session).items)
    assert all(
        item.recommendation.saving_minor is not None
        for item in insights.top_recommendations(db_session, "2026-11")
    )
