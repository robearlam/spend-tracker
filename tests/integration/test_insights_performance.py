"""PRD F7: with 5,000 transactions the Insights page, subscriptions rules included, answers in
under a second."""

import time
from datetime import date

from tests.support.builders import Builders
from tests.support.rows import RowSpec, insert_rows
from tests.support.site import Site

ROW_COUNT = 5_000
BUDGET_SECONDS = 1.0
MONTHS = [(2025 + (index + 11) // 12, (index + 11) % 12 + 1) for index in range(12)]  # Dec to Nov
KINDS = ["purchase", "purchase", "purchase", "purchase", "refund", "repayment"]
CATEGORIES = ["Groceries", "Eating Out & Takeaway", "Shopping", "Other"]


def _rows() -> list[RowSpec]:
    """A year of everyday purchases at 120 merchants, plus six merchants billed every month."""
    monthly = [
        (
            date(year, month, 5),
            f"EXAMPLE STREAM {number}",
            1000 + number * 100,
            "purchase",
            "Subscriptions",
        )
        for year, month in MONTHS
        for number in range(6)
    ]
    everyday = [
        (
            date(*MONTHS[number % 12], 1 + number % 27),
            f"EXAMPLE MERCHANT {number % 120:03d}",
            500 + number % 9_000,
            KINDS[number % len(KINDS)],
            CATEGORIES[number % len(CATEGORIES)],
        )
        for number in range(ROW_COUNT - len(monthly))
    ]
    return monthly + everyday


def test_a_warm_insights_page_with_five_thousand_transactions_answers_in_under_a_second(
    site: Site, builders: Builders
) -> None:
    site.start()
    builders.import_rows([("2026-11-03", "EXAMPLE SHOP NORTHTOWN", "10.00")])
    insert_rows(site, _rows())
    site.client.get("/insights?month=2026-11")  # warm-up: connections, template compilation

    started = time.perf_counter()
    response = site.client.get("/insights?month=2026-11")
    elapsed = time.perf_counter() - started

    assert response.status_code == 200
    assert "Recurring payments" in response.text
    assert "EXAMPLE STREAM 0" in response.text
    assert elapsed < BUDGET_SECONDS
