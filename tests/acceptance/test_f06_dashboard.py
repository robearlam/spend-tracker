"""PRD Feature 6: monthly dashboard and charts."""

import pytest

from tests.support.builders import Builders
from tests.support.html import money_text
from tests.support.site import Site

PENDING = "pending: F6 monthly dashboard"


@pytest.mark.skip(reason=PENDING)
def test_f06_january_2024_totals_by_calendar_month(site: Site, builders: Builders) -> None:
    """PRD F6: the five example transactions -> January 2024 total $56.19, repayment not counted."""
    site.start()
    builders.import_rows(
        [
            ("2024-01-03", "WOOLWORTHS 1234 SYDNEY", "54.20"),
            ("2024-01-05", "NETFLIX.COM", "16.99"),
            ("2024-01-07", "AMAZON AU REFUND", "-15.00"),
            ("2024-01-10", "PAYMENT - THANK YOU", "-500.00"),
            ("2023-12-28", "COLES 0456 SYDNEY", "80.00"),
        ]
    )
    january = site.dashboard("2024-01")
    assert january.total == "$56.19"
    assert january.by_category["Groceries"] == "$54.20"
    assert january.by_category["Subscriptions"] == "$16.99"
    assert january.by_category["Shopping"] == money_text("-$15.00")
    assert january.top_merchants[0] == "WOOLWORTHS"
    assert site.dashboard("2023-12").total == "$80.00"  # the Coles purchase is December's
