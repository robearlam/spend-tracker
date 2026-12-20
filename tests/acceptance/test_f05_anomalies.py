"""PRD Feature 5: anomalous payment review.

Reason wording is matched loosely (lower case, the distinctive part) because the PRD and the
design mockups word a few chips slightly differently.
"""

from pathlib import Path

import pytest

from tests.support import statements
from tests.support.builders import Builders, Row
from tests.support.site import Site, TxRow

PENDING_REVIEW = "pending: F5 review page and flags"
PENDING_CHECKS = "pending: F5 anomaly checks"
PENDING_TEACHING = "pending: F5 flags cleared by teaching a merchant"


def _reasons(item: TxRow) -> str:
    return " | ".join(item.reasons).lower()


def _months(year: int, months: range, day: int, description: str, amount: str) -> list[Row]:
    return [(f"{year}-{month:02d}-{day:02d}", description, amount) for month in months]


@pytest.mark.skip(reason=PENDING_CHECKS)
def test_f05_amount_over_three_times_the_category_median_is_flagged(
    site: Site, builders: Builders
) -> None:
    """PRD F5: Groceries median $50 -> `WOOLWORTHS, 210.00` flagged `3x your usual ... spend`."""
    site.start()
    builders.import_rows(_months(2026, range(1, 6), 10, "WOOLWORTHS 1234 SYDNEY", "50.00"))
    builders.import_rows([("2026-06-10", "WOOLWORTHS 1234 SYDNEY", "210.00")])
    [item] = [i for i in site.review_items() if i.amount == "$210.00"]
    assert "3× your usual groceries spend" in _reasons(item)  # noqa: RUF001


@pytest.mark.skip(reason=PENDING_CHECKS)
def test_f05_recurring_payment_price_change_is_flagged(site: Site, builders: Builders) -> None:
    """PRD F5: Netflix $16.99 for 6 months, then $18.99 -> `recurring payment increased 12%`."""
    site.start()
    builders.import_rows(_months(2026, range(1, 7), 5, "NETFLIX.COM", "16.99"))
    builders.import_rows([("2026-07-05", "NETFLIX.COM", "18.99")])
    [item] = site.review_items()
    assert "recurring payment increased 12%" in _reasons(item)


@pytest.mark.skip(reason=PENDING_REVIEW)
def test_f05_uncategorised_transaction_is_flagged(site: Site, builders: Builders) -> None:
    """PRD F5: `ACME WIDGETS PTY, 45.00` with no matching rule -> `couldn't categorise`."""
    site.start()
    builders.import_rows([("2026-11-03", "ACME WIDGETS PTY", "45.00")])
    [item] = site.review_items()
    assert "couldn't categorise" in _reasons(item)
    assert site.review_count() == 1


@pytest.mark.skip(reason=PENDING_REVIEW)
def test_f05_note_and_reviewed_removes_it_from_the_list(site: Site, builders: Builders) -> None:
    """PRD F5: add note `big family shop`, mark reviewed -> leaves the list; note shows."""
    site.start()
    builders.import_rows([("2026-11-03", "ACME WIDGETS PTY", "45.00")])
    [item] = site.review_items()
    site.review_update(item, note="big family shop", reviewed=True)
    assert site.review_items() == []
    assert site.review_count() == 0
    [row] = site.transactions("2026-11")
    assert row.note == "big family shop"


@pytest.mark.skip(reason=PENDING_CHECKS)
def test_f05_bulk_import_of_past_year_only_flags_uncategorised(site: Site, tmp_path: Path) -> None:
    """PRD F5: 12 statements for 2025 in one go incl. a $400 new-merchant purchase in February
    -> not flagged `new merchant`; only uncategorised transactions are flagged."""
    site.start()
    site.confirm(site.upload(*_statements_for_2025(tmp_path)))
    items = site.review_items()
    assert [i.description for i in items] == ["EXAMPLE FURNITURE OUTLET"]
    assert all("couldn't categorise" in _reasons(i) for i in items)
    assert not any("over $150" in _reasons(i) for i in items)


@pytest.mark.skip(reason=PENDING_CHECKS)
def test_f05_new_merchant_over_150_is_flagged_once_history_exists(
    site: Site, tmp_path: Path
) -> None:
    """PRD F5: same database, January 2026 statement with a $400 new merchant -> flagged."""
    site.start()
    site.confirm(site.upload(*_statements_for_2025(tmp_path)))
    january = statements.layout_c(
        tmp_path,
        "2026-01.pdf",
        [
            "2026-01-12  EXAMPLE APPLIANCE CENTRE  400.00",
            "2026-01-10  WOOLWORTHS 1234 SYDNEY  50.00",
        ],
    )
    site.confirm(site.upload(january))
    [item] = [i for i in site.review_items() if i.description == "EXAMPLE APPLIANCE CENTRE"]
    assert "over $150" in _reasons(item)


@pytest.mark.skip(reason=PENDING_TEACHING)
def test_f05_teaching_a_merchant_clears_its_flags(site: Site, builders: Builders) -> None:
    """PRD F4/F5: categorise one of three `EXAMPLE BAKERY` rows -> the others leave the review
    list; a later `SQ *JOES BARBERS` statement is not flagged once its rule exists."""
    site.start()
    builders.import_rows(
        [
            ("2026-11-02", "EXAMPLE BAKERY HILLTON", "4.50"),
            ("2026-11-09", "EXAMPLE BAKERY HILLTON", "6.20"),
            ("2026-11-16", "EXAMPLE BAKERY HILLTON", "3.80"),
            ("2026-11-17", "SQ *JOES BARBERS HILLTON", "18.00"),
        ]
    )
    assert site.review_count() == 4
    bakery = next(i for i in site.review_items() if "BAKERY" in i.description)
    site.review_update(bakery, category="Eating Out & Takeaway")
    assert [i.description for i in site.review_items()] == ["SQ *JOES BARBERS HILLTON"]
    barber = site.review_items()[0]
    site.review_update(barber, category="Health & Personal Care")
    builders.import_rows([("2026-12-09", "SQ *JOES BARBERS NORTHTOWN", "18.00")])
    assert site.review_items() == []


def _statements_for_2025(directory: Path) -> list[Path]:
    paths: list[Path] = []
    for month in range(1, 13):
        lines = [f"2025-{month:02d}-10  WOOLWORTHS 1234 SYDNEY  50.00"]
        if month == 2:
            lines.append("2025-02-14  EXAMPLE FURNITURE OUTLET  400.00")
        paths.append(statements.layout_c(directory, f"2025-{month:02d}.pdf", lines))
    return paths
