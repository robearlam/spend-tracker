"""PRD Feature 7: spending reduction insights and budgets."""

import re

import pytest

from tests.support.builders import Builders, Row
from tests.support.site import Site

PENDING_RULES = "pending: F7 insight rules"
PENDING_RANKING = "pending: F7 ranking and dismissing"
PENDING_BUDGETS = "pending: F7 budgets"

DINING = {"EXAMPLE DINER": "Eating Out & Takeaway"}


def _monthly(months: list[str], day: int, description: str, amount: str) -> list[Row]:
    return [(f"{month}-{day:02d}", description, amount) for month in months]


def _netflix_history() -> list[Row]:
    """Six months at $16.99, May to October 2026."""
    months = ["2026-05", "2026-06", "2026-07", "2026-08", "2026-09", "2026-10"]
    return _monthly(months, 5, "NETFLIX.COM", "16.99")


def _year_to(last: str) -> list[str]:
    """The 12 months ending the month before ``last`` (``YYYY-MM``)."""
    year, month = (int(part) for part in last.split("-"))
    months = []
    for back in range(12, 0, -1):
        index = year * 12 + (month - 1) - back
        months.append(f"{index // 12}-{index % 12 + 1:02d}")
    return months


def _dollars(text: str) -> int:
    match = re.search(r"\$([\d,]+)", text)
    assert match, text
    return int(match.group(1).replace(",", ""))


@pytest.mark.skip(reason=PENDING_RULES)
def test_f07_category_creep(site: Site, builders: Builders) -> None:
    """PRD F7: Eating Out averages $200/month, this month $290 -> $90 (45%) above, $1,080/year."""
    site.start()
    rows: list[Row] = []
    for index, month in enumerate(_year_to("2026-11")):
        rows.append((f"{month}-10", "EXAMPLE DINER", "150.00" if index % 2 == 0 else "250.00"))
    rows.append(("2026-11-10", "EXAMPLE DINER", "290.00"))
    builders.import_rows(rows, teach=DINING)
    recommendation = site.insights("2026-11").find("above your 12-month average")
    assert "Eating Out & Takeaway is $90 (45%) above your 12-month average" in recommendation.title
    assert recommendation.saving == "$1,080/year"


@pytest.mark.skip(reason=PENDING_RULES)
def test_f07_subscriptions_audit_lists_recurring_payments_with_totals(
    site: Site, builders: Builders
) -> None:
    """PRD F7: Netflix $16.99 and Spotify $13.99 for 4 months -> $30.98/month, $371.76/year."""
    site.start()
    months = ["2026-08", "2026-09", "2026-10", "2026-11"]
    builders.import_rows(
        _monthly(months, 5, "NETFLIX.COM", "16.99") + _monthly(months, 8, "SPOTIFY", "13.99")
    )
    audit = site.insights("2026-11").find("recurring")
    assert "NETFLIX" in audit.text.upper()
    assert "SPOTIFY" in audit.text.upper()
    assert "$30.98/month" in audit.text
    assert "$371.76/year" in audit.text


@pytest.mark.skip(reason=PENDING_RULES)
def test_f07_several_recurring_payments_in_one_category_are_called_out(
    site: Site, builders: Builders
) -> None:
    """PRD F7: three recurring Subscriptions -> `You have 3 recurring payments ... $515.76/year`."""
    site.start()
    months = ["2026-08", "2026-09", "2026-10", "2026-11"]
    builders.import_rows(
        _monthly(months, 5, "NETFLIX.COM", "16.99")
        + _monthly(months, 8, "EXAMPLE STREAM ONE", "13.99")
        + _monthly(months, 11, "EXAMPLE STREAM TWO", "12.00"),
        teach={"EXAMPLE STREAM ONE": "Subscriptions", "EXAMPLE STREAM TWO": "Subscriptions"},
    )
    text = site.insights("2026-11").text
    assert "You have 3 recurring payments in Subscriptions costing $515.76/year" in text


@pytest.mark.skip(reason=PENDING_RULES)
def test_f07_price_rise_on_a_recurring_payment(site: Site, builders: Builders) -> None:
    """PRD F7: Netflix $16.99 for 6 months then $18.99 -> went up $2.00/month, $24/year."""
    site.start()
    builders.import_rows([*_netflix_history(), ("2026-11-05", "NETFLIX.COM", "18.99")])
    rise = site.insights("2026-11").find("went up $2.00/month")
    assert rise.saving == "$24/year"


@pytest.mark.skip(reason=PENDING_RULES)
def test_f07_frequent_small_purchases(site: Site, builders: Builders) -> None:
    """PRD F7: 20 purchases at EXAMPLE CAFE, $5.50 each -> halving would save about $660/year."""
    site.start()
    history = _monthly(["2026-08", "2026-09", "2026-10"], 3, "EXAMPLE BOOKSHOP", "30.00")
    cafe = [(f"2026-11-{day:02d}", "EXAMPLE CAFE", "5.50") for day in range(1, 21)]
    builders.import_rows(history + cafe)
    text = site.insights("2026-11").find("EXAMPLE CAFE").text
    assert "20 purchases at EXAMPLE CAFE this month ($110)" in text
    assert "Halving that would save about $660/year" in text


@pytest.mark.skip(reason=PENDING_RULES)
def test_f07_fees_and_interest_with_the_pay_in_full_tip(site: Site, builders: Builders) -> None:
    """PRD F7: `INTEREST CHARGED 42.18` this month -> fees recommendation with the tip."""
    site.start()
    builders.import_rows([("2026-11-15", "INTEREST CHARGED", "42.18")])
    fees = site.insights("2026-11").find("INTEREST CHARGED")
    assert "$42.18" in fees.text
    assert "in full" in fees.text.lower()


@pytest.mark.skip(reason=PENDING_RULES)
def test_f07_less_than_three_months_of_data_limits_the_recommendations(
    site: Site, builders: Builders
) -> None:
    """PRD F7: under 3 months of data -> `Import at least 3 months ...`; fees still shown."""
    site.start()
    builders.import_rows(
        [("2026-11-15", "INTEREST CHARGED", "42.18"), ("2026-11-16", "EXAMPLE DINER", "400.00")]
    )
    insights = site.insights("2026-11")
    assert "Import at least 3 months of statements for recommendations" in insights.text
    assert insights.find("INTEREST CHARGED")
    assert not any("above your 12-month average" in r.title for r in insights.recommendations)


@pytest.mark.skip(reason=PENDING_BUDGETS)
def test_f07_over_budget_category_is_highlighted(site: Site, builders: Builders) -> None:
    """PRD F7: Groceries budget $600, this month $680 -> `$80 over budget`."""
    site.start()
    builders.import_rows([("2026-11-10", "WOOLWORTHS 1234 SYDNEY", "680.00")])
    site.set_budget("Groceries", "600")
    assert "$80 over budget" in site.insights("2026-11").text
    assert "$80 over budget" in site.dashboard("2026-11").text


@pytest.mark.skip(reason=PENDING_BUDGETS)
def test_f07_suggest_budgets_proposes_ten_percent_below_the_three_month_average(
    site: Site, builders: Builders
) -> None:
    """PRD F7: Groceries 3-month average $700 -> "Suggest budgets" proposes $630."""
    site.start()
    months = ["2026-07", "2026-08", "2026-09", "2026-10"]
    builders.import_rows(_monthly(months, 10, "WOOLWORTHS 1234 SYDNEY", "700.00"))
    assert site.suggest_budgets("2026-10")["Groceries"] == "$630"


@pytest.mark.skip(reason=PENDING_RANKING)
def test_f07_recommendations_are_ranked_by_annual_saving_with_a_total(
    site: Site, builders: Builders
) -> None:
    """PRD F7: savings of $1,080, $660 and $24 a year -> listed in that order, total at the top.

    The PRD's total ($1,764/year) assumes no other recommendation exists; the exact arithmetic
    is a unit test of the ranking function. Here the full page must be sorted, largest first,
    and its headline total must equal the sum of what is listed.
    """
    site.start()
    rows: list[Row] = []
    for index, month in enumerate(_year_to("2026-11")):
        rows.append((f"{month}-10", "EXAMPLE DINER", "150.00" if index % 2 == 0 else "250.00"))
    rows.append(("2026-11-10", "EXAMPLE DINER", "290.00"))
    rows += _netflix_history()
    rows.append(("2026-11-05", "NETFLIX.COM", "18.99"))
    rows += [(f"2026-11-{day:02d}", "EXAMPLE CAFE", "5.50") for day in range(1, 21)]
    builders.import_rows(rows, teach=DINING)
    insights = site.insights("2026-11")
    savings = [_dollars(r.saving) for r in insights.recommendations if r.saving]
    assert savings == sorted(savings, reverse=True)
    assert _dollars(insights.total_saving) == sum(savings)
    ordered = [
        insights.recommendations.index(insights.find(snippet))
        for snippet in ("above your 12-month average", "Halving that", "went up $2.00/month")
    ]
    assert ordered == sorted(ordered)


@pytest.mark.skip(reason=PENDING_RANKING)
def test_f07_dismissed_subscription_returns_only_when_its_price_changes(
    site: Site, builders: Builders
) -> None:
    """PRD F7: dismiss the Spotify subscription -> gone next month; back if its price changes."""
    site.start()
    months = ["2026-08", "2026-09", "2026-10", "2026-11"]
    builders.import_rows(
        _monthly(months, 5, "NETFLIX.COM", "16.99") + _monthly(months, 8, "SPOTIFY", "13.99")
    )
    site.dismiss_subscription("SPOTIFY", "2026-11")
    builders.import_rows(
        [("2026-12-05", "NETFLIX.COM", "16.99"), ("2026-12-08", "SPOTIFY", "13.99")]
    )
    december = site.insights("2026-12").text.upper()
    assert "NETFLIX" in december
    assert "SPOTIFY" not in december
    builders.import_rows(
        [("2027-01-05", "NETFLIX.COM", "16.99"), ("2027-01-08", "SPOTIFY", "14.99")]
    )
    assert "SPOTIFY" in site.insights("2027-01").text.upper()


@pytest.mark.skip(reason=PENDING_RULES)
def test_f07_insights_show_amounts_in_the_account_currency(site: Site, builders: Builders) -> None:
    """PRD F1 (insights): currency GBP -> amounts shown with £ on the Insights page too."""
    site.start(currency="GBP")
    builders.import_rows([("2026-11-15", "INTEREST CHARGED", "42.18")])
    assert "£42.18" in site.insights("2026-11").text
