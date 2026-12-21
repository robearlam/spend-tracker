"""PRD F6: with about 20,000 transactions over ten years the dashboard answers in under a second."""

import time
from datetime import date, timedelta

from tests.support.builders import Builders
from tests.support.html import elements_with_testid
from tests.support.rows import RowSpec, insert_rows
from tests.support.site import Site

ROW_COUNT = 20_000
BUDGET_SECONDS = 1.0
CATEGORIES = ["Groceries", "Eating Out & Takeaway", "Bills & Utilities", "Shopping", "Other"]
KINDS = ["purchase", "purchase", "purchase", "purchase", "refund", "repayment"]
FIRST_DAY = date(2016, 12, 1)
LAST_DAY = date(2026, 11, 30)


def _rows() -> list[RowSpec]:
    span = (LAST_DAY - FIRST_DAY).days
    return [
        (
            FIRST_DAY + timedelta(days=number * span // ROW_COUNT),
            f"EXAMPLE MERCHANT {number % 150:03d}",
            500 + number % 9_000,
            KINDS[number % len(KINDS)],
            CATEGORIES[number % len(CATEGORIES)],
        )
        for number in range(ROW_COUNT)
    ]


def test_a_warm_dashboard_with_twenty_thousand_transactions_answers_in_under_a_second(
    site: Site, builders: Builders
) -> None:
    site.start()
    # A recurring payment that rose in price, so the recommendations card does real work too.
    recurring = [(f"2026-{month:02d}-05", "EXAMPLE STREAM", "16.99") for month in range(5, 11)]
    raised = ("2026-11-05", "EXAMPLE STREAM", "18.99")
    builders.import_rows([("2026-11-03", "EXAMPLE SHOP NORTHTOWN", "10.00"), *recurring, raised])
    insert_rows(site, _rows())
    site.client.get("/dashboard")  # warm-up: connections, template compilation

    started = time.perf_counter()
    response = site.client.get("/dashboard?month=2026-11")
    elapsed = time.perf_counter() - started

    assert response.status_code == 200
    assert "Total spend" in response.text
    assert elements_with_testid(response.text, "dashboard-recommendation")
    assert elapsed < BUDGET_SECONDS
