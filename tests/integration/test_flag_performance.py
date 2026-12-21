"""PRD F5/F6: flagging about 2,000 rows over a year stays inside the one-second budget."""

import time
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import select

from spend_tracker.db.models import ImportBatch
from spend_tracker.services import review
from tests.fakes.clock import FakeClock
from tests.support.rows import RowSpec, insert_rows
from tests.support.site import Site

ROW_COUNT = 2_000
BUDGET_SECONDS = 1.0
CATEGORIES = ["Groceries", "Eating Out & Takeaway", "Bills & Utilities", "Shopping", "Other"]
FIRST_DAY = date(2026, 1, 1)
SPAN_DAYS = 330


def _rows() -> list[RowSpec]:
    return [
        (
            FIRST_DAY + timedelta(days=number * SPAN_DAYS // ROW_COUNT),
            f"EXAMPLE MERCHANT {number % 150:03d}",
            1_000 + number % 400 * 25 + (50_000 if number % 97 == 0 else 0),
            "purchase",
            CATEGORIES[number % len(CATEGORIES)],
        )
        for number in range(ROW_COUNT)
    ]


def test_flagging_two_thousand_rows_takes_under_a_second(site: Site) -> None:
    site.start()
    insert_rows(site, _rows())
    factory = site.client.app.state.session_factory  # type: ignore[attr-defined]  # Starlette state

    with factory() as session:
        batch_id = session.scalars(select(ImportBatch.id)).one()
        clock = FakeClock(now=datetime(2026, 12, 1, 9, 0, tzinfo=UTC))
        started = time.perf_counter()
        flagged = review.flag_batch(session, clock, batch_id)
        elapsed = time.perf_counter() - started

    assert flagged > 0
    assert elapsed < BUDGET_SECONDS
