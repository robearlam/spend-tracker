"""The JSON the dashboard's charts are drawn from."""

from spend_tracker.services.reports import (
    CategorySpend,
    DashboardTransactions,
    MonthlyDashboard,
    SpendOverTime,
    SpendSeries,
)
from spend_tracker.web.charts import bars_data, doughnut_data


def _report() -> MonthlyDashboard:
    months = ["2026-10", "2026-11"]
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
        over_time=SpendOverTime(
            months=months,
            selected_index=1,
            series=[
                SpendSeries("Groceries", 1, [1000, 5420]),
                SpendSeries("All other categories", 13, [0, 1580]),
            ],
        ),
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


def test_the_bars_name_the_months_the_selected_one_and_format_each_value() -> None:
    data = bars_data(_report(), "AUD")
    assert data["kind"] == "bar"
    assert data["months"] == ["Oct", "Nov"]
    assert data["selected"] == 1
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
