"""PRD 006: "Spend over time" follows the Reporting page's timeframe (ADR-014)."""

import re
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

from tests.support.browser import log_in_existing
from tests.support.builders import EATING_OUT, REPORTING_ROWS, REPORTING_TAUGHT, Builders
from tests.support.site import ReportBar, Site

GROCERIES = "Groceries"
USUAL = {GROCERIES: "$200.00", EATING_OUT: "$150.00"}


def _seed(site: Site, builders: Builders) -> None:
    site.start()
    builders.import_rows(REPORTING_ROWS, teach=REPORTING_TAUGHT)


def _spent(bar: ReportBar) -> list[str]:
    return [value for value in bar.values.values() if value != "$0.00"]


@pytest.mark.skip(reason="pending: F12 spend over time (T051)")
def test_f12_a_year_has_a_bar_per_month(site: Site, builders: Builders) -> None:
    """PRD 006: Year 2026 -> 12 bars; August to October show Groceries $200.00 and Eating Out
    $150.00, November $200.00 and $360.00, the other months are empty."""
    _seed(site, builders)

    bars = site.report("/reporting?year=2026").bars

    assert len(bars) == 12
    assert [bar.values for bar in bars[7:10]] == [USUAL, USUAL, USUAL]
    assert bars[10].values == {GROCERIES: "$200.00", EATING_OUT: "$360.00"}
    assert [_spent(bar) for bar in bars[:7] + bars[11:]] == [[]] * 8


@pytest.mark.skip(reason="pending: F12 spend over time (T051)")
def test_f12_a_month_has_a_bar_per_day(site: Site, builders: Builders) -> None:
    """PRD 006: November 2026 -> 30 bars, with spend on the 5th ($200.00), 10th ($220.00), 12th
    ($60.00) and 20th ($80.00). A day's bar leads nowhere."""
    _seed(site, builders)

    bars = site.report("/reporting?month=2026-11").bars

    assert len(bars) == 30
    spent = {day: _spent(bar) for day, bar in enumerate(bars, start=1) if _spent(bar)}
    assert spent == {5: ["$200.00"], 10: ["$220.00"], 12: ["$60.00"], 20: ["$80.00"]}
    assert [bar.url for bar in bars] == [None] * 30


@pytest.mark.skip(reason="pending: F12 spend over time (T051)")
def test_f12_a_months_bar_opens_that_month_and_keeps_the_category(
    site: Site, builders: Builders
) -> None:
    """PRD 006: the November bar opens Month, November 2026, keeping the chosen category; the
    screen reader table holds the same links as the bars."""
    _seed(site, builders)
    year = site.report("/reporting?year=2026")

    november = year.bars[10].url
    assert november is not None
    month = site.report(november)
    assert month.label == "November 2026"
    assert month.total == "$560.00"

    narrowed = site.report_category(year, EATING_OUT).bars[10].url
    assert narrowed is not None
    assert site.report(narrowed).total == "$360.00"


@pytest.mark.browser
@pytest.mark.skip(reason="pending: F12 spend over time (T051)")
def test_f12_pressing_the_november_bar_shows_november(
    page: Page, live_site: Site, tmp_path: Path
) -> None:
    """PRD 006: press the November bar -> Reporting shows Month, November 2026."""
    _seed(live_site, Builders(live_site, tmp_path))
    log_in_existing(page)
    page.goto("/reporting?year=2026")
    panel = page.get_by_role("region", name="Spend over time")
    canvas = panel.locator("[data-chart-ready] canvas")
    expect(canvas).to_be_visible()
    box = canvas.bounding_box()
    assert box is not None

    # The eleventh of twelve columns; anywhere in the column's height presses it.
    canvas.click(position={"x": box["width"] * 10.5 / 12, "y": box["height"] / 2})

    expect(page).to_have_url(re.compile(r"month=2026-11"))
    expect(page.get_by_test_id("month-label")).to_have_text("November 2026")


@pytest.mark.skip(reason="pending: F12 spend over time (T051)")
def test_f12_with_a_category_the_bars_show_its_merchants(site: Site, builders: Builders) -> None:
    """PRD 006: with a category chosen the chart shows merchants, the five biggest named and the
    rest `All other merchants`."""
    site.start()
    names = ["ALPHA", "BRAVO", "CHARLIE", "DELTA", "ECHO", "KILO", "LIMA"]
    builders.import_rows(
        [
            ("2026-11-10", f"{name} WIDGETS", f"{70 - 10 * index}.00")
            for index, name in enumerate(names)
        ]
    )

    report = site.report_category(site.report(), "Other")

    named = [f"{name} WIDGETS" for name in names[:5]]
    assert report.series == [*named, "All other merchants"]
    assert report.bars[9].values["ALPHA WIDGETS"] == "$70.00"
    assert report.bars[9].values["All other merchants"] == "$30.00"


@pytest.mark.skip(reason="pending: F12 spend over time (T051)")
def test_f12_long_timeframes_have_monthly_or_yearly_bars(site: Site, builders: Builders) -> None:
    """PRD 006: all time over more than 24 months has a bar per year, and a year's bar opens that
    year; a custom range longer than 31 days has a bar per month."""
    site.start()
    builders.import_rows(
        [("2024-01-15", "ALPHA WIDGETS", "10.00"), ("2026-11-15", "ALPHA WIDGETS", "20.00")]
    )

    all_time = site.report("/reporting?month=all")

    assert [bar.label for bar in all_time.bars] == ["2024", "2025", "2026"]
    first = all_time.bars[0].url
    assert first is not None
    assert site.report(first).label == "2024"

    custom = site.report_timeframe(site.report(), "Custom range")
    assert len(site.report_range(custom, "2026-09-01", "2026-11-30").bars) == 3
    assert len(site.report_range(custom, "2026-11-01", "2026-11-10").bars) == 10
