"""The shared timeframe resolver (ADR-014), against a real migrated SQLite database."""

from datetime import UTC, date, datetime

from sqlalchemy import select

from spend_tracker.db.models import Category, ImportBatch, Transaction
from spend_tracker.domain.periods import PeriodKind
from spend_tracker.services import auth, timeframes, transactions
from spend_tracker.services.session import Session


def _seed(session: Session, days: list[date]) -> None:
    """An account (which creates the categories) and one purchase on each of ``days``."""
    auth.create_account(
        session,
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
        imported_count=len(days),
        duplicate_count=0,
    )
    session.add(batch)
    session.flush()
    other = session.scalars(select(Category.id).where(Category.is_other)).one()
    for day in days:
        session.add(
            Transaction(
                original_date=day,
                original_amount_minor=100,
                original_description="EXAMPLE SHOP",
                original_type="purchase",
                date=day,
                amount_minor=100,
                type="purchase",
                merchant="Example Shop",
                category_id=other,
                note=None,
                edited=False,
                categorised_by="none",
                reviewed=False,
                import_batch_id=batch.id,
            )
        )
    session.commit()


def test_the_transactions_service_uses_the_shared_view() -> None:
    assert transactions.TimeframeView is timeframes.TimeframeView


def test_a_week_address_is_resolved_with_its_arrows_and_choices(db_session: Session) -> None:
    first, last = date(2026, 10, 5), date(2026, 11, 20)
    _seed(db_session, [first, last])

    view = timeframes.resolve_timeframe(
        db_session,
        first,
        last,
        month=None,
        week="2026-11-11",
        year=None,
        date_from=None,
        date_to=None,
        shown_from=None,
        shown_to=None,
    )

    assert view.kind is PeriodKind.WEEK
    assert view.params == (("week", "2026-11-09"),)
    assert view.previous == (("week", "2026-11-02"),)
    assert view.next == (("week", "2026-11-16"),)
    assert view.choices == (
        (PeriodKind.WEEK, (("week", "2026-10-05"),)),  # nothing this week: the earlier row's
        (PeriodKind.MONTH, (("month", "2026-11"),)),
        (PeriodKind.YEAR, (("year", "2026"),)),
        (PeriodKind.ALL, (("month", "all"),)),
        (PeriodKind.CUSTOM, (("from", "2026-11-09"), ("to", "2026-11-15"))),
    )
    assert (view.from_value, view.to_value, view.range_error) == ("2026-11-09", "2026-11-15", None)
