"""PRD 006: the Reporting page, its timeframe, comparison and category (ADR-014)."""

import pytest

from tests.support.builders import (
    BISTRO,
    CAFE,
    EATING_OUT,
    REPORTING_ROWS,
    REPORTING_TAUGHT,
    Builders,
)
from tests.support.html import link_href, links
from tests.support.site import ReportView, Site

END_BEFORE_START = "The end date must be on or after the start date"


def _seeded(site: Site, builders: Builders) -> ReportView:
    """PRD 006's example data, then Reporting from the menu."""
    site.start()
    builders.import_rows(REPORTING_ROWS, teach=REPORTING_TAUGHT)
    return site.report()


@pytest.mark.skip(reason="pending: F12 reporting page (T050)")
def test_f12_a_month_is_compared_with_the_month_before(site: Site, builders: Builders) -> None:
    """PRD 006: Month, November 2026 -> total `$560.00`, up `$210.00` (60%) from October 2026.
    The page opens on the latest month with data."""
    report = _seeded(site, builders)

    assert report.label == "November 2026"
    assert report.total == "$560.00"
    assert "up $210.00 (60%)" in report.change
    assert "October 2026" in report.change
    assert report.no_comparison == ""


@pytest.mark.skip(reason="pending: F12 reporting page (T050)")
def test_f12_a_year_with_no_earlier_data_says_so(site: Site, builders: Builders) -> None:
    """PRD 006: Year, 2026 -> total `$1,610.00`, `No earlier data to compare`."""
    year = site.report_timeframe(_seeded(site, builders), "Year")

    assert year.label == "2026"
    assert year.total == "$1,610.00"
    assert year.no_comparison == "No earlier data to compare"
    assert year.change == ""


@pytest.mark.skip(reason="pending: F12 reporting page (T050)")
def test_f12_a_week_and_a_custom_range_are_compared_with_the_days_before(
    site: Site, builders: Builders
) -> None:
    """PRD 006: week 09/11/2026 - 15/11/2026 -> `$280.00`, up `$80.00` (40%); 01/11/2026 to
    10/11/2026 -> `$420.00`, compared with 22/10/2026 to 31/10/2026 (`$0.00`), no percentage."""
    week = site.report_timeframe(_seeded(site, builders), "Week")
    week = site.report_step(week, "prev")

    assert week.label == "09/11/2026 \u2013 15/11/2026"
    assert week.total == "$280.00"
    assert "up $80.00 (40%)" in week.change

    custom = site.report_timeframe(week, "Custom range")
    ranged = site.report_range(custom, "2026-11-01", "2026-11-10")

    assert ranged.total == "$420.00"
    assert "up $420.00" in ranged.change
    assert "22/10/2026" in ranged.change
    assert "31/10/2026" in ranged.change
    assert "$0.00" in ranged.change
    assert "%" not in ranged.change


@pytest.mark.skip(reason="pending: F12 reporting page (T050)")
def test_f12_a_backwards_range_is_refused(site: Site, builders: Builders) -> None:
    """PRD 006: 10/11/2026 to 01/11/2026 -> `The end date must be on or after the start date`;
    the report doesn't change."""
    custom = site.report_timeframe(_seeded(site, builders), "Custom range")
    shown = site.report_range(custom, "2026-11-01", "2026-11-10")

    refused = site.report_range(shown, "2026-11-10", "2026-11-01")

    assert END_BEFORE_START in refused.text
    assert refused.total == shown.total == "$420.00"


@pytest.mark.skip(reason="pending: F12 reporting page (T050)")
def test_f12_reporting_is_in_the_menu_and_opens_on_the_chosen_month(
    site: Site, builders: Builders
) -> None:
    """PRD 006: Reporting sits between Review and Insights; on the Dashboard for October 2026,
    press Reporting -> Reporting opens on October 2026. It needs a login."""
    _seeded(site, builders)
    dashboard = site.get("/dashboard?month=2026-10").text
    names = [text for text, _ in links(dashboard)]
    place = names.index("Reporting")
    assert names[place - 1].startswith("Review")
    assert names[place + 1] == "Insights"

    href = link_href(dashboard, "Reporting")
    assert href == "/reporting?month=2026-10"
    october = site.report(href)

    assert october.label == "October 2026"
    assert october.total == "$350.00"
    assert link_href(october.html, "Insights") == "/insights?month=2026-10"

    site.logout()
    away = site.get("/reporting")
    assert away.status_code == 303
    assert away.headers["location"].startswith("/login")


@pytest.mark.skip(reason="pending: F12 category filter (T050)")
def test_f12_a_category_narrows_the_total_and_stays_when_the_timeframe_changes(
    site: Site, builders: Builders
) -> None:
    """PRD 006: November 2026, Eating Out & Takeaway -> `$360.00`, up `$210.00` (140%); switch
    to Year -> 2026, still Eating Out & Takeaway, `$810.00`. The address keeps both."""
    month = site.report_category(_seeded(site, builders), EATING_OUT)

    assert month.total == "$360.00"
    assert "up $210.00 (140%)" in month.change

    year = site.report_timeframe(month, "Year")

    assert year.total == "$810.00"
    assert "category=" in year.path
    reloaded = site.report(year.path)
    assert reloaded.label == "2026"
    assert reloaded.total == "$810.00"


@pytest.mark.skip(reason="pending: F12 reporting page (T050)")
def test_f12_spend_leaves_out_repayments_and_hidden_rows_and_subtracts_refunds(
    site: Site, builders: Builders
) -> None:
    """PRD 006: spend is purchases minus refunds, without repayments or hidden transactions:
    $560.00 less a $10.00 refund and a hidden $80.00 purchase -> `$470.00`."""
    _seeded(site, builders)
    builders.import_rows(
        [("2026-11-21", CAFE, "-10.00"), ("2026-11-22", "PAYMENT - THANK YOU", "-500.00")]
    )
    [bistro] = site.transactions("2026-11", search=BISTRO)
    site.hide_from_drawer(bistro)

    assert site.report("/reporting?month=2026-11").total == "$470.00"


@pytest.mark.skip(reason="pending: F12 reporting page (T050)")
def test_f12_empty_states(site: Site, builders: Builders) -> None:
    """PRD 006: with no transactions, an empty state links to Import; a timeframe with no
    spending shows `No spending in this timeframe`."""
    site.start()
    nothing = site.report()
    assert link_href(nothing.html, "Import statements") == "/import"
    assert nothing.total == ""

    builders.import_rows(REPORTING_ROWS)
    custom = site.report_timeframe(site.report(), "Custom range")
    quiet = site.report_range(custom, "2026-11-25", "2026-11-28")

    assert quiet.empty == "No spending in this timeframe"
