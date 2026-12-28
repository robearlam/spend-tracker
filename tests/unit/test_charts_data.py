"""The JSON the Dashboard's and Reporting's charts are drawn from."""

from spend_tracker.domain.report_buckets import BarUnit
from spend_tracker.services.reporting import (
    Breakdown,
    BreakdownRow,
    OverTime,
    ReportBar,
    ReportSeries,
)
from spend_tracker.services.reports import (
    CategorySpend,
    DashboardTransactions,
    MonthlyDashboard,
)
from spend_tracker.web.charts import bars_data, breakdown_data, doughnut_data


def _report() -> MonthlyDashboard:
    return MonthlyDashboard(
        has_any_transactions=True,
        month="2026-11",
        picker=None,
        total_minor=7000,
        purchase_refund_count=3,
        transaction_count=3,
        repayment_count=0,
        previous_month="2026-10",
        versus_previous=None,
        versus_average=None,
        average_minor=0,
        categories=[
            CategorySpend(1, "Groceries", 1, 5420, 774),
            CategorySpend(2, "Subscriptions", 4, 1580, 226),
            CategorySpend(3, "Shopping", 7, -1500, None),
        ],
        top_merchants=[],
        transactions=DashboardTransactions([], 0, "", None, []),
        budgets=[],
    )


def test_the_doughnut_takes_the_positive_categories_in_the_accounts_currency() -> None:
    data = doughnut_data(_report(), "GBP")
    assert data == {
        "kind": "doughnut",
        "values": [5420, 1580],
        "colours": [1, 4],
        "labels": ["Groceries", "Subscriptions"],
        "formatted": ["£54.20", "£15.80"],
    }


def test_the_breakdown_doughnut_draws_only_the_positive_rows() -> None:
    breakdown = Breakdown(
        [
            BreakdownRow("Groceries", 1, 1, 5420, 1000, None),
            BreakdownRow("Shopping", 7, 7, 0, None, None),
            BreakdownRow("All other merchants", 13, None, -1500, None, None),
        ],
        positive_count=1,
    )

    assert breakdown_data(breakdown, "GBP") == {
        "kind": "doughnut",
        "values": [5420],
        "colours": [1],
        "labels": ["Groceries"],
        "formatted": ["£54.20"],
    }


def test_the_breakdown_has_no_doughnut_without_a_positive_row() -> None:
    breakdown = Breakdown([BreakdownRow("Shopping", 7, 7, -100, None, None)], positive_count=0)

    assert breakdown_data(breakdown, "AUD") is None
    assert breakdown_data(Breakdown([], 0), "AUD") is None


def test_the_bars_carry_their_labels_and_links_and_format_each_value() -> None:
    over_time = OverTime(
        unit=BarUnit.MONTH,
        bars=[
            ReportBar("Oct", "O", None),
            ReportBar("Nov", "N", (("month", "2026-11"),)),
        ],
        series=[
            ReportSeries("Groceries", 1, [1000, 5420]),
            ReportSeries("All other categories", 13, [0, 1580]),
        ],
    )
    data = bars_data(over_time, "AUD", [None, "/reporting?month=2026-11"])
    assert data["kind"] == "bar"
    assert data["labels"] == ["Oct", "Nov"]
    assert data["short_labels"] == ["O", "N"]
    assert data["links"] == [None, "/reporting?month=2026-11"]
    assert data["selected"] == -1
    assert data["symbol"] == "$"
    assert data["series"] == [
        {
            "label": "Groceries",
            "colour": 1,
            "values": [1000, 5420],
            "formatted": ["$10.00", "$54.20"],
        },
        {
            "label": "All other categories",
            "colour": 13,
            "values": [0, 1580],
            "formatted": ["$0.00", "$15.80"],
        },
    ]
