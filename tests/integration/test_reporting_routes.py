"""The Reporting route: what its links and forms carry, its wording and its empty states."""

import re
from datetime import date
from urllib.parse import parse_qs, urlsplit

import pytest

from tests.support.html import (
    current_links,
    elements_with_testid,
    forms_by_action,
    hidden_fields,
    link_href,
    select_options,
    table_rows,
)
from tests.support.rows import RowSpec, insert_rows
from tests.support.site import Site

ROWS: list[RowSpec] = [
    (date(2026, 9, 5), "EXAMPLE GROCER", 30000, "purchase", "Groceries"),
    (date(2026, 10, 5), "EXAMPLE GROCER", 20000, "purchase", "Groceries"),
    (date(2026, 11, 5), "EXAMPLE GROCER", 20000, "purchase", "Groceries"),
    (date(2026, 11, 6), "EXAMPLE TAILOR", 5000, "refund", "Shopping"),
    (date(2026, 12, 7), "EXAMPLE TAILOR", 1000, "purchase", "Shopping"),
]


def _seeded(site: Site) -> dict[str, str]:
    """The rows above; returns each category option's value by its name."""
    site.start()
    insert_rows(site, ROWS)
    page = site.client.get("/reporting").text
    return {label: value for value, label, _ in select_options(page, "category")}


def _text(html: str, testid: str) -> str:
    found = elements_with_testid(html, testid)
    return found[0].text if found else ""


def test_the_category_is_carried_by_every_link_and_form(site: Site) -> None:
    groceries = _seeded(site)["Groceries"]
    page = site.client.get(f"/reporting?from=2026-10-01&to=2026-10-31&category={groceries}").text

    for name in ("Week", "Month", "Year", "All time", "Custom range"):
        href = link_href(page, name)
        assert href is not None
        assert parse_qs(urlsplit(href).query)["category"] == [groceries], name
    [ranged] = [f for f in forms_by_action(page, "/reporting") if "shown_from" in f]
    assert ranged["category"] == groceries
    assert hidden_fields(page, form_id="category-form") == {
        "from": ["2026-10-01"],
        "to": ["2026-10-31"],
    }

    month = site.client.get(f"/reporting?month=2026-11&category={groceries}").text
    for arrow in ("month-prev", "month-next"):
        [element] = elements_with_testid(month, arrow)
        assert f"category={groceries}" in element.attrs["href"]


@pytest.mark.parametrize("category", ["abc", "999", "", "9" * 40])
def test_an_unusable_category_means_all_categories(site: Site, category: str) -> None:
    _seeded(site)

    page = site.client.get(f"/reporting?month=2026-11&category={category}").text

    assert _text(page, "report-total") == "$150.00"
    assert "category=" not in (link_href(page, "Year") or "")


@pytest.mark.parametrize(
    ("month", "expected"),
    [
        ("2026-10", "down $100.00 (33%) from September 2026 ($300.00)"),
        ("2026-11", "down $50.00 (25%) from October 2026 ($200.00)"),
    ],
)
def test_a_fall_is_worded_down(site: Site, month: str, expected: str) -> None:
    _seeded(site)

    page = site.client.get(f"/reporting?month={month}").text

    assert _text(page, "report-change") == expected


def test_an_unchanged_spend_is_worded_no_change(site: Site) -> None:
    groceries = _seeded(site)["Groceries"]

    page = site.client.get(f"/reporting?month=2026-11&category={groceries}").text

    assert _text(page, "report-change") == "no change from October 2026 ($200.00)"


def test_a_negative_previous_amount_has_no_percentage(site: Site) -> None:
    shopping = _seeded(site)["Shopping"]

    page = site.client.get(f"/reporting?month=2026-12&category={shopping}").text

    assert _text(page, "report-change") == "up $60.00 from November 2026 (\u2212$50.00)"


def test_all_time_has_no_comparison_elements(site: Site) -> None:
    _seeded(site)

    page = site.client.get("/reporting?month=all").text

    assert not elements_with_testid(page, "report-change")
    assert not elements_with_testid(page, "report-no-comparison")


def test_a_timeframe_without_spending_keeps_the_total_card(site: Site) -> None:
    groceries = _seeded(site)["Groceries"]

    page = site.client.get(f"/reporting?month=2026-12&category={groceries}").text

    assert _text(page, "report-empty") == "No spending in this timeframe"
    assert _text(page, "report-total") == "$0.00"
    assert _text(page, "report-change").startswith("down $200.00 (100%)")


def test_the_table_is_headed_by_the_legend_and_links_keep_the_category(site: Site) -> None:
    groceries = _seeded(site)["Groceries"]

    view = site.report("/reporting?year=2026")
    narrowed = site.report(f"/reporting?year=2026&category={groceries}")

    legend = view.html.split('aria-label="Legend"', 1)[1].split("</ul>", 1)[0]
    # Shopping's refund beats its purchase, so it is not named; its December still counts.
    assert view.series == ["Groceries", "All other categories"]
    assert legend.index("Groceries") < legend.index("All other categories")
    assert table_rows(view.html, "over-time-table")[0][0].text == "Month"
    assert view.bars[9].url == "/reporting?month=2026-10"
    assert narrowed.bars[9].url == f"/reporting?month=2026-10&category={groceries}"


def test_an_empty_timeframe_still_has_the_chart_with_no_legend(site: Site) -> None:
    groceries = _seeded(site)["Groceries"]

    view = site.report(f"/reporting?month=2026-12&category={groceries}")

    assert view.empty == "No spending in this timeframe"
    assert len(view.bars) == 31
    assert view.series == []
    assert 'aria-label="Legend"' not in view.html
    assert view.html.index("report-empty") < view.html.index('id="over-time-heading"')


@pytest.mark.parametrize("month", ["all", "2026-09"])
def test_without_a_comparison_the_breakdown_has_no_change(site: Site, month: str) -> None:
    _seeded(site)

    page = site.client.get(f"/reporting?month={month}").text

    assert elements_with_testid(page, "breakdown-row")
    assert not elements_with_testid(page, "breakdown-change")
    assert ">Change</th>" not in page


def test_a_refunded_category_is_listed_with_no_share_and_a_fall(site: Site) -> None:
    _seeded(site)

    view = site.report("/reporting?month=2026-11")

    assert [(r.name, r.spend, r.share, r.change) for r in view.breakdown] == [
        ("Groceries", "$200.00", "100.0%", "no change"),
        ("Shopping", "\u2212$50.00", "\u2014", "down $50.00"),
    ]
    assert ">Change</th>" in view.html
    assert "1 category</span>" in view.html


def test_a_timeframe_without_spending_has_no_breakdown(site: Site) -> None:
    groceries = _seeded(site)["Groceries"]

    page = site.client.get(f"/reporting?month=2026-12&category={groceries}").text

    assert not elements_with_testid(page, "breakdown-row")
    assert "Breakdown" not in page


def test_a_breakdown_link_keeps_a_custom_range(site: Site) -> None:
    groceries = _seeded(site)["Groceries"]

    page = site.client.get("/reporting?from=2026-10-01&to=2026-11-30").text

    href = link_href(page, "Groceries")
    assert href is not None
    assert parse_qs(urlsplit(href).query) == {
        "from": ["2026-10-01"],
        "to": ["2026-11-30"],
        "category": [groceries],
    }


def test_with_a_category_the_breakdown_names_are_not_links(site: Site) -> None:
    groceries = _seeded(site)["Groceries"]

    view = site.report(f"/reporting?month=2026-11&category={groceries}")

    assert [r.name for r in view.breakdown] == ["EXAMPLE GROCER"]
    assert link_href(view.html, "EXAMPLE GROCER") is None
    assert "1 merchant</span>" in view.html


def test_a_breakdown_of_only_refunds_has_a_table_and_no_doughnut(site: Site) -> None:
    shopping = _seeded(site)["Shopping"]

    view = site.report(f"/reporting?month=2026-11&category={shopping}")

    assert [(r.name, r.share) for r in view.breakdown] == [("All other merchants", "\u2014")]
    assert "doughnut" not in view.html


def test_the_chart_needs_no_inline_style_or_script(site: Site) -> None:
    _seeded(site)

    html = site.client.get("/reporting?month=2026-11").text

    assert "style=" not in html
    assert re.findall(r"<script(?![^>]*\ssrc=)", html) == []


def test_a_fresh_account_has_no_chart(site: Site) -> None:
    site.start()

    html = site.client.get("/reporting").text

    assert "over-time-heading" not in html
    assert "data-chart" not in html


@pytest.mark.parametrize(
    "query", ["month=all", "week=2026-11-05", "from=2026-11-01&to=2026-11-30", "year=2026"]
)
def test_only_a_month_is_carried_to_the_other_pages(site: Site, query: str) -> None:
    _seeded(site)

    page = site.client.get(f"/reporting?{query}&category=1").text

    assert link_href(page, "Dashboard") == "/dashboard"
    assert link_href(page, "Transactions") == "/transactions"
    assert link_href(page, "Insights") == "/insights"


def test_a_month_is_carried_to_the_other_month_pages(site: Site) -> None:
    _seeded(site)

    page = site.client.get("/reporting?month=2026-10&category=1").text

    assert link_href(page, "Dashboard") == "/dashboard?month=2026-10"
    assert link_href(page, "Transactions") == "/transactions?month=2026-10"
    assert link_href(page, "Insights") == "/insights?month=2026-10"
    assert "/reporting?month=2026-10" in current_links(page)
