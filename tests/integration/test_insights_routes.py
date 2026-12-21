"""The Insights page through the real app: months, states, the fees card and its linked rows."""

from datetime import date
from urllib.parse import parse_qs, urlsplit

import pytest

from tests.support.builders import Builders, Row
from tests.support.html import elements_with_testid, link_href, visible_text
from tests.support.rows import RowSpec, insert_rows
from tests.support.site import Site

HISTORY: list[Row] = [
    ("2026-09-03", "EXAMPLE FRESHWAY 3021", "50.00"),
    ("2026-10-03", "EXAMPLE FRESHWAY 3021", "60.00"),
    ("2026-11-03", "EXAMPLE FRESHWAY 3021", "70.00"),
    ("2026-11-15", "INTEREST CHARGED", "42.18"),
]
NOTE = "Import at least 3 months of statements for recommendations"


def _page(site: Site, query: str = "") -> str:
    response = site.client.get(f"/insights{query}", follow_redirects=False)
    assert response.status_code == 200
    html: str = response.text
    return html


def _label(html: str) -> str:
    return elements_with_testid(html, "month-label")[0].text


@pytest.fixture
def with_fees(site: Site, builders: Builders) -> Site:
    site.start()
    builders.import_rows(HISTORY)
    return site


def test_a_logged_out_visitor_is_sent_to_login(site: Site) -> None:
    site.create_account()
    response = site.get("/insights")
    assert (response.status_code, response.headers["location"]) == (303, "/login")


def test_the_latest_month_with_data_is_shown_by_default(with_fees: Site) -> None:
    assert _label(_page(with_fees)) == "November 2026"


@pytest.mark.parametrize(
    "query", ["?month=banana", "?month=2030-01", "?month=2026-01", "?month=all"]
)
def test_a_malformed_unknown_or_out_of_range_month_shows_the_latest(
    with_fees: Site, query: str
) -> None:
    assert _label(_page(with_fees, query)) == "November 2026"


def test_a_fresh_account_shows_the_empty_state_without_a_picker(site: Site) -> None:
    site.start()
    html = _page(site)
    text = visible_text(html)
    assert "No insights yet" in text
    assert link_href(html, "Import statements") == "/import"
    assert not elements_with_testid(html, "month-picker")
    assert not elements_with_testid(html, "insights-total")


def test_the_picker_links_to_insights_and_next_is_disabled_on_the_latest_month(
    with_fees: Site,
) -> None:
    latest = _page(with_fees, "?month=2026-11")
    assert elements_with_testid(latest, "month-next")[0].attrs.get("aria-disabled") == "true"
    assert elements_with_testid(latest, "month-prev")[0].attrs["href"] == "/insights?month=2026-10"
    earlier = _page(with_fees, "?month=2026-10")
    assert elements_with_testid(earlier, "month-next")[0].attrs["href"] == "/insights?month=2026-11"


def test_the_navigation_marks_insights_and_carries_the_month(with_fees: Site) -> None:
    html = _page(with_fees, "?month=2026-10")
    assert link_href(html, "Insights") == "/insights?month=2026-10"
    assert link_href(html, "Dashboard") == "/dashboard?month=2026-10"
    assert 'aria-current="page"' in html


def test_the_fees_recommendation_shows_the_total_saving_and_the_tip(with_fees: Site) -> None:
    html = _page(with_fees)
    cards = elements_with_testid(html, "recommendation")
    assert len(cards) == 1
    title = cards[0].child_text("recommendation-title")
    assert title == "You paid $42.18 in fees and interest this month"
    assert cards[0].child_text("recommendation-saving") == "$42.18/year"
    assert "in full" in cards[0].text
    assert elements_with_testid(html, "insights-total")[0].text == "$42.18/year"


def test_a_month_without_fees_shows_one_muted_line_and_no_total(with_fees: Site) -> None:
    html = _page(with_fees, "?month=2026-10")
    assert elements_with_testid(html, "insights-section-empty")[0].text == (
        "No recommendations for this month."
    )
    assert not elements_with_testid(html, "recommendation")
    assert not elements_with_testid(html, "insights-total")


def test_under_three_months_the_message_shows_and_with_three_it_does_not(
    site: Site, builders: Builders
) -> None:
    site.start()
    builders.import_rows([("2026-10-03", "EXAMPLE FRESHWAY 3021", "50.00")])
    builders.import_rows([("2026-11-15", "INTEREST CHARGED", "42.18")])
    assert NOTE in visible_text(_page(site))
    builders.import_rows([("2026-09-03", "EXAMPLE FRESHWAY 3021", "50.00")])
    html = _page(site)
    assert NOTE not in visible_text(html)
    assert elements_with_testid(html, "recommendation")


def test_each_linked_transaction_opens_the_transactions_page_for_its_own_month(
    with_fees: Site,
) -> None:
    html = _page(with_fees)
    href = link_href(html, "INTEREST CHARGED")
    assert href is not None
    parts = urlsplit(href)
    assert parts.path == "/transactions"
    assert parse_qs(parts.query) == {"month": ["2026-11"], "q": ["INTEREST CHARGED"]}
    followed = with_fees.client.get(href, follow_redirects=False)
    assert followed.status_code == 200
    assert "INTEREST CHARGED" in visible_text(followed.text)


def test_linked_transactions_show_the_date_and_the_full_amount(with_fees: Site) -> None:
    html = _page(with_fees)
    text = elements_with_testid(html, "recommendation")[0].text
    assert "15/11/2026" in text
    assert "$42.18" in text


def test_descriptions_are_escaped(site: Site) -> None:
    site.start()
    spec: RowSpec = (
        date(2026, 11, 3),
        "INTEREST <b>BOLD</b> & CO",
        4218,
        "purchase",
        "Fees & Interest",
    )
    insert_rows(site, [spec])
    html = _page(site)
    assert "<b>BOLD</b>" not in html
    assert "INTEREST &lt;b&gt;BOLD&lt;/b&gt; &amp; CO" in html


@pytest.mark.parametrize("query", ["", "?month=2026-11"])
def test_the_page_has_no_inline_styles_or_scripts(with_fees: Site, query: str) -> None:
    html = _page(with_fees, query)
    assert "style=" not in html
    assert html.count("<script") == html.count("<script src=")


def test_the_empty_page_has_no_inline_styles_or_scripts(site: Site) -> None:
    site.start()
    html = _page(site)
    assert "style=" not in html
    assert html.count("<script") == html.count("<script src=")
