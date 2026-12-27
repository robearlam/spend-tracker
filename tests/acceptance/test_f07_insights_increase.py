"""PRD 006: a category increase on Insights shows the months and merchants behind it."""

import pytest

from tests.support.builders import (
    BISTRO,
    CAFE,
    DINER,
    EATING_OUT,
    REPORTING_ROWS,
    REPORTING_TAUGHT,
    Builders,
)
from tests.support.site import IncreaseMerchant, Recommendation, Site

TITLE = "Eating Out & Takeaway is $210 (140%) above your 12-month average"


def _increase(site: Site, builders: Builders) -> Recommendation:
    site.start()
    builders.import_rows(REPORTING_ROWS, teach=REPORTING_TAUGHT)
    return site.insights("2026-11").find(TITLE)


def _assert_months(months: list[str], expected: list[tuple[str, str]]) -> None:
    assert len(months) == len(expected), months
    for shown, (name, amount) in zip(months, expected, strict=True):
        assert name in shown
        assert amount in shown


@pytest.mark.skip(reason="pending: F7 category increase (T054)")
def test_f07_a_category_increase_shows_the_previous_months(site: Site, builders: Builders) -> None:
    """PRD 006: title and saving `$2,520/year` unchanged; August, September and October at
    $150.00 each beside November at $360.00."""
    increase = _increase(site, builders)

    assert increase.title == TITLE
    assert increase.saving == "$2,520/year"
    _assert_months(
        increase.months,
        [("Aug", "$150.00"), ("Sep", "$150.00"), ("Oct", "$150.00"), ("Nov", "$360.00")],
    )


@pytest.mark.skip(reason="pending: F7 category increase (T054)")
def test_f07_a_category_increase_lists_the_merchants_behind_it(
    site: Site, builders: Builders
) -> None:
    """PRD 006: EXAMPLE DINER $220.00 (up $120.00), EXAMPLE BISTRO $80.00 (up $80.00, `New`) and
    EXAMPLE CAFE $60.00 (up $10.00), in that order. Groceries has no such recommendation."""
    increase = _increase(site, builders)

    assert [(m.name, m.spend, m.new) for m in increase.merchants] == [
        (DINER, "$220.00", ""),
        (BISTRO, "$80.00", "New"),
        (CAFE, "$60.00", ""),
    ]
    for merchant, amount in zip(increase.merchants, ["$120.00", "$80.00", "$10.00"], strict=True):
        assert isinstance(merchant, IncreaseMerchant)
        assert amount in merchant.increase
    titles = [r.title for r in site.insights("2026-11").recommendations]
    assert not [t for t in titles if t.startswith("Groceries is")]


@pytest.mark.skip(reason="pending: F7 category increase (T054)")
def test_f07_see_in_reporting_opens_the_month_and_category(site: Site, builders: Builders) -> None:
    """PRD 006: `See in Reporting` shows Month, November 2026, Eating Out & Takeaway."""
    increase = _increase(site, builders)

    assert increase.reporting_url is not None
    report = site.report(increase.reporting_url)

    assert report.label == "November 2026"
    assert report.total == "$360.00"
    assert "category=" in report.path
    assert EATING_OUT in report.text


@pytest.mark.skip(reason="pending: F7 category increase (T054)")
def test_f07_a_category_increase_shows_fewer_months_with_less_data(
    site: Site, builders: Builders
) -> None:
    """PRD 006: the previous three months, fewer when there is less data: with data from
    September 2026 only September and October are beside November."""
    site.start()
    builders.import_rows(
        [row for row in REPORTING_ROWS if row[0] >= "2026-09"], teach=REPORTING_TAUGHT
    )

    increase = site.insights("2026-11").find(TITLE)

    _assert_months(increase.months, [("Sep", "$150.00"), ("Oct", "$150.00"), ("Nov", "$360.00")])
