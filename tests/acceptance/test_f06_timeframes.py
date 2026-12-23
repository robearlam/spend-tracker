"""PRD 005: the Transactions page shows a week, month, year, all time or a custom range
(ADR-013)."""

from pathlib import Path

import pytest

from tests.support import statements
from tests.support.html import elements_with_testid, form_value, link_href, money_text
from tests.support.site import ListView, Site

PENDING = "pending: F6 timeframes on the Transactions page"

NOVEMBER = "6 transactions · spend $93.35"
YEAR = "7 transactions · spend $177.60"
END_BEFORE_START = "The end date must be on or after the start date"


def _open(site: Site, directory: Path) -> ListView:
    """The Layout A statement in an empty database, then Transactions from the menu."""
    site.start()
    site.confirm(site.upload(statements.layout_a(directory, "november.pdf")))
    return site.list_view()


def _step(site: Site, view: ListView, direction: str) -> ListView:
    href = site.timeframe_arrow(view, direction)
    assert href is not None, f"The {direction} arrow is disabled at {view.label}"
    return site.list_view(href)


@pytest.mark.skip(reason=PENDING)
def test_f06_the_latest_month_opens_and_the_whole_year_can_be_chosen(
    site: Site, tmp_path: Path
) -> None:
    """PRD 005: with data up to November 2026 the page shows `November 2026`; switching to `2026`
    shows the whole year, 7 transactions and spend $177.60. The month address is unchanged."""
    november = _open(site, tmp_path)
    assert november.label == "November 2026"
    assert november.summary == NOVEMBER

    year = site.choose_timeframe(november, "Year")

    assert year.label == "2026"
    assert year.summary == YEAR
    assert len(year.rows) == 7
    assert site.timeframe_arrow(year, "prev") is None
    assert site.timeframe_arrow(year, "next") is None
    assert site.list_view("/transactions?month=2026-11").summary == NOVEMBER


@pytest.mark.skip(reason=PENDING)
def test_f06_weeks_run_monday_to_sunday_and_the_arrows_stop_at_the_data(
    site: Site, tmp_path: Path
) -> None:
    """PRD 005: the week 26/10/2026 - 01/11/2026 has 5 transactions, spend $192.60; the next week
    has the $15.00 refund, spend -$15.00."""
    week = site.choose_timeframe(_open(site, tmp_path), "Week")
    # The week holding the nearest transaction on or before 30/11 (the repayment on 10/11).
    assert week.label == "09/11/2026 \u2013 15/11/2026"
    assert site.timeframe_arrow(week, "next") is None

    first = _step(site, _step(site, week, "prev"), "prev")

    assert first.label == "26/10/2026 \u2013 01/11/2026"
    assert first.summary == "5 transactions · spend $192.60"
    assert site.timeframe_arrow(first, "prev") is None

    following = _step(site, first, "next")

    assert following.summary == f"1 transaction · spend {money_text('-$15.00')}"
    assert [row.amount for row in following.rows] == [money_text("-$15.00")]


@pytest.mark.skip(reason=PENDING)
def test_f06_all_time_lists_everything_with_no_arrows(site: Site, tmp_path: Path) -> None:
    """PRD 005: All time -> 7 transactions, no arrows; `/transactions?month=all` shows what it
    did."""
    all_time = site.choose_timeframe(_open(site, tmp_path), "All time")

    assert all_time.label == "All time"
    assert all_time.summary == YEAR
    assert len(all_time.rows) == 7
    assert elements_with_testid(all_time.html, "month-prev") == []
    assert elements_with_testid(all_time.html, "month-next") == []
    old_address = site.list_view("/transactions?month=all")
    assert [row.id for row in old_address.rows] == [row.id for row in all_time.rows]


@pytest.mark.skip(reason=PENDING)
def test_f06_a_custom_range_includes_both_days(site: Site, tmp_path: Path) -> None:
    """PRD 005: From and To start as the days of the timeframe shown; 31/10/2026 to 04/11/2026 ->
    6 transactions, everything but the repayment, spend $177.60. There are no arrows."""
    custom = site.choose_timeframe(_open(site, tmp_path), "Custom range")
    assert form_value(custom.html, "from") == "2026-11-01"
    assert form_value(custom.html, "to") == "2026-11-30"

    ranged = site.custom_range(custom, "2026-10-31", "2026-11-04")

    assert ranged.summary == "6 transactions · spend $177.60"
    assert "Repayment" not in [row.kind for row in ranged.rows]
    assert elements_with_testid(ranged.html, "month-prev") == []
    assert elements_with_testid(ranged.html, "month-next") == []


@pytest.mark.skip(reason=PENDING)
def test_f06_a_backwards_range_is_refused_and_an_empty_one_says_so(
    site: Site, tmp_path: Path
) -> None:
    """PRD 005: 04/11/2026 to 31/10/2026 -> `The end date must be on or after the start date` and
    the list does not change. A range with no transactions says so."""
    custom = site.choose_timeframe(_open(site, tmp_path), "Custom range")
    listed = site.custom_range(custom, "2026-10-31", "2026-11-04")

    refused = site.custom_range(listed, "2026-11-04", "2026-10-31")

    assert END_BEFORE_START in refused.text
    assert [row.id for row in refused.rows] == [row.id for row in listed.rows]
    assert refused.summary == listed.summary

    empty = site.custom_range(listed, "2026-01-01", "2026-01-31")

    assert "No transactions in this timeframe" in empty.text
    assert empty.rows == []


@pytest.mark.skip(reason=PENDING)
def test_f06_filters_stay_on_when_the_timeframe_changes(site: Site, tmp_path: Path) -> None:
    """PRD 005: year 2026 with the search `PROVIDORE` -> 2 transactions, spend $51.00; switch to
    Month and the search is still applied. The menu opens the Month view again."""
    _open(site, tmp_path)
    searched = site.list_view("/transactions?month=2026-11&q=PROVIDORE")

    year = site.choose_timeframe(searched, "Year")

    assert year.label == "2026"
    assert year.summary == "2 transactions · spend $51.00"

    month = site.choose_timeframe(year, "Month")

    assert month.label == "November 2026"
    assert month.summary == "2 transactions · spend $51.00"
    assert all("PROVIDORE" in row.description for row in month.rows)
    assert link_href(year.html, "Transactions") == "/transactions"
