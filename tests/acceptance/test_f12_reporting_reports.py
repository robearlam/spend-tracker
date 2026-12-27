"""PRD 006: the reports under the chart: where the money went (ADR-014)."""

from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

from tests.support.browser import log_in_existing
from tests.support.builders import (
    BISTRO,
    CAFE,
    DINER,
    EATING_OUT,
    REPORTING_ROWS,
    REPORTING_TAUGHT,
    Builders,
)
from tests.support.site import ReportLine, Site

NOVEMBER = "/reporting?month=2026-11"


def _seed(site: Site, builders: Builders) -> None:
    site.start()
    builders.import_rows(REPORTING_ROWS, teach=REPORTING_TAUGHT)


@pytest.mark.skip(reason="pending: F12 breakdown (T052)")
def test_f12_the_breakdown_lists_categories_with_share_and_change(
    site: Site, builders: Builders
) -> None:
    """PRD 006: November 2026 -> Eating Out & Takeaway $360.00 (64.3%, up $210.00), then
    Groceries $200.00 (35.7%, no change)."""
    _seed(site, builders)

    breakdown = site.report(NOVEMBER).breakdown

    assert breakdown == [
        ReportLine(EATING_OUT, "$360.00", "64.3%", "up $210.00"),
        ReportLine("Groceries", "$200.00", "35.7%", "no change"),
    ]


@pytest.mark.skip(reason="pending: F12 breakdown (T052)")
def test_f12_with_a_category_the_breakdown_lists_its_merchants(
    site: Site, builders: Builders
) -> None:
    """PRD 006: November 2026, Eating Out -> EXAMPLE DINER $220.00 (61.1%), EXAMPLE BISTRO $80.00
    (22.2%), EXAMPLE CAFE $60.00 (16.7%)."""
    _seed(site, builders)

    report = site.report_category(site.report(NOVEMBER), EATING_OUT)

    assert [(line.name, line.spend, line.share) for line in report.breakdown] == [
        (DINER, "$220.00", "61.1%"),
        (BISTRO, "$80.00", "22.2%"),
        (CAFE, "$60.00", "16.7%"),
    ]


@pytest.mark.skip(reason="pending: F12 breakdown (T052)")
def test_f12_pressing_a_category_in_the_breakdown_chooses_it(
    site: Site, builders: Builders
) -> None:
    """PRD 006: pressing a category in the breakdown chooses it, the same as the picker."""
    _seed(site, builders)

    chosen = site.report_choose_from_breakdown(site.report(NOVEMBER), EATING_OUT)

    assert chosen.label == "November 2026"
    assert chosen.total == "$360.00"


@pytest.mark.skip(reason="pending: F12 what changed (T053)")
def test_f12_what_changed_lists_the_merchants_that_rose(site: Site, builders: Builders) -> None:
    """PRD 006: EXAMPLE DINER up $120.00 ($100.00 to $220.00), EXAMPLE BISTRO up $80.00, `New`,
    EXAMPLE CAFE up $10.00. Nothing fell."""
    _seed(site, builders)

    report = site.report(NOVEMBER)

    assert [mover.name for mover in report.risen] == [DINER, BISTRO, CAFE]
    diner, bistro, cafe = report.risen
    assert (diner.before, diner.now, diner.new) == ("$100.00", "$220.00", "")
    assert "$120.00" in diner.change
    assert "$80.00" in bistro.change
    assert bistro.new == "New"
    assert "$10.00" in cafe.change
    assert report.fallen == []


@pytest.mark.skip(reason="pending: F12 what changed (T053)")
def test_f12_what_changed_is_hidden_with_nothing_to_compare(site: Site, builders: Builders) -> None:
    """PRD 006: What changed isn't shown when there is nothing to compare; a later month shows
    what fell."""
    _seed(site, builders)

    year = site.report("/reporting?year=2026")

    assert "What changed" not in year.text
    assert "What changed" in site.report(NOVEMBER).text

    builders.import_rows([("2026-12-05", DINER, "30.00")])
    fallen = site.report("/reporting?month=2026-12").fallen
    assert fallen[0].name.upper().startswith("WOOLWORTHS")
    assert fallen[1].name == DINER


@pytest.mark.skip(reason="pending: F12 biggest purchases (T053)")
def test_f12_biggest_purchases_start_with_the_largest(site: Site, builders: Builders) -> None:
    """PRD 006: November 2026 -> EXAMPLE DINER $220.00, then WOOLWORTHS $200.00."""
    _seed(site, builders)

    first, second = site.report(NOVEMBER).biggest[:2]

    assert (first.description, first.amount) == (DINER, "$220.00")
    assert (first.category, first.iso_date) == (EATING_OUT, "2026-11-10")
    assert second.description.startswith("WOOLWORTHS")
    assert second.amount == "$200.00"


@pytest.mark.skip(reason="pending: F12 top merchants (T053)")
def test_f12_a_top_merchant_opens_to_its_transactions(site: Site, builders: Builders) -> None:
    """PRD 006: Year 2026, Eating Out -> EXAMPLE DINER first, $520.00 from 4 transactions;
    opening it lists those 4."""
    _seed(site, builders)
    year = site.report_category(site.report("/reporting?year=2026"), EATING_OUT)

    top = year.merchants[0]

    assert (top.name, top.spend, top.count) == (DINER, "$520.00", "4 transactions")
    opened = site.report_open_merchant(year, DINER)
    assert sorted(row.iso_date for row in opened) == [
        "2026-08-10",
        "2026-09-10",
        "2026-10-10",
        "2026-11-10",
    ]


@pytest.mark.browser
@pytest.mark.skip(reason="pending: F12 top merchants (T053)")
def test_f12_pressing_a_top_merchant_lists_its_transactions(
    page: Page, live_site: Site, tmp_path: Path
) -> None:
    """PRD 006: in the browser, choose Eating Out & Takeaway and open EXAMPLE DINER -> its 4
    transactions are listed."""
    _seed(live_site, Builders(live_site, tmp_path))
    log_in_existing(page)
    page.goto("/reporting?year=2026")
    page.get_by_test_id("category-filter").select_option(label=EATING_OUT)
    expect(page.get_by_test_id("report-total")).to_have_text("$810.00")
    row = page.get_by_test_id("report-merchant-row").first
    expect(row).to_contain_text(DINER)

    row.get_by_test_id("report-merchant-name").click()

    expect(row.get_by_test_id("report-transaction-row")).to_have_count(4)


@pytest.mark.skip(reason="pending: F12 see all transactions (T053)")
def test_f12_see_all_transactions_keeps_the_timeframe_and_category(
    site: Site, builders: Builders
) -> None:
    """PRD 006: `See all transactions` opens Transactions with the same timeframe and category."""
    _seed(site, builders)
    report = site.report_category(site.report(NOVEMBER), EATING_OUT)

    assert report.see_all_url is not None
    listed = site.list_view(report.see_all_url)

    assert listed.label == "November 2026"
    assert listed.summary == "3 transactions · spend $360.00"
