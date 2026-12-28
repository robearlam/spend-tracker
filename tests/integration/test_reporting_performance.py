"""PRD 006: with about 20,000 transactions over ten years, all time on Reporting answers in under
a second."""

import time
from datetime import date, timedelta

from tests.support.html import elements_with_testid, select_options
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


def _timed(site: Site, path: str) -> float:
    started = time.perf_counter()
    response = site.client.get(path)
    elapsed = time.perf_counter() - started

    assert response.status_code == 200
    assert elements_with_testid(response.text, "report-merchant-row")
    assert elements_with_testid(response.text, "biggest-row")
    return elapsed


def test_all_time_with_twenty_thousand_transactions_answers_in_under_a_second(
    site: Site,
) -> None:
    site.start()
    insert_rows(site, _rows())
    page = site.client.get("/reporting?month=all").text  # warm-up: connections, templates
    groceries = {label: value for value, label, _ in select_options(page, "category")}["Groceries"]

    assert _timed(site, "/reporting?month=all") < BUDGET_SECONDS
    assert _timed(site, f"/reporting?month=all&category={groceries}") < BUDGET_SECONDS
