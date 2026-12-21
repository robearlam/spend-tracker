"""The dashboard's Recommendations card, and its shares, 0.0% chip and phone lists."""

import re

from spend_tracker.domain.thresholds import DASHBOARD_RECOMMENDATIONS_SHOWN, PHONE_LIST_SHOWN
from tests.support.builders import Builders, Row
from tests.support.html import elements_with_testid, forms_by_action, visible_text
from tests.support.site import Site
from tests.support.starter import starter

SUB_MERCHANT = f"{starter('subscriptions').keyword}.COM"  # a shipped starter rule's merchant

STREAMS = {"EXAMPLE STREAM ONE": "Subscriptions", "EXAMPLE STREAM TWO": "Subscriptions"}


def _busy_rows() -> list[Row]:
    """At least four recommendations in November 2026: small purchases ($660/year), two streams
    in one category (a call-out), fees and a price rise."""
    rows: list[Row] = [
        (f"{month}-03", "EXAMPLE BOOKSHOP", "30.00") for month in ("2026-08", "2026-09", "2026-10")
    ]
    rows += [(f"2026-11-{day:02d}", "EXAMPLE CAFE", "5.50") for day in range(1, 21)]
    rows += [("2026-11-15", "INTEREST CHARGED", "42.18")]
    rows += [(f"2026-{m:02d}-05", SUB_MERCHANT, "16.99") for m in range(5, 11)]
    rows += [("2026-11-05", SUB_MERCHANT, "18.99")]
    for month in ("2026-08", "2026-09", "2026-10", "2026-11"):
        rows += [(f"{month}-08", "EXAMPLE STREAM ONE", "13.99")]
        rows += [(f"{month}-11", "EXAMPLE STREAM TWO", "12.00")]
    return rows


def _dashboard(site: Site, query: str = "?month=2026-11") -> str:
    response = site.client.get(f"/dashboard{query}", follow_redirects=False)
    assert response.status_code == 200
    html: str = response.text
    return html


def _insights(site: Site) -> str:
    response = site.client.get("/insights?month=2026-11", follow_redirects=False)
    assert response.status_code == 200
    html: str = response.text
    return html


def _dollars(text: str) -> int:
    match = re.search(r"\$([\d,]+)", text)
    assert match, text
    return int(match.group(1).replace(",", ""))


def test_the_card_lists_the_top_three_in_saving_order_with_a_link_to_insights(
    site: Site, builders: Builders
) -> None:
    site.start()
    builders.import_rows(_busy_rows(), teach=STREAMS)
    html = _dashboard(site)
    entries = elements_with_testid(html, "dashboard-recommendation")
    assert len(entries) == DASHBOARD_RECOMMENDATIONS_SHOWN
    savings = [_dollars(entry.child_text("dashboard-recommendation-saving")) for entry in entries]
    assert savings == sorted(savings, reverse=True)
    assert all(
        entry.child_text("dashboard-recommendation-saving").endswith("/year") for entry in entries
    )
    on_insights = [
        a.child_text("recommendation-title")
        for a in elements_with_testid(_insights(site), "recommendation")
        if a.child_text("recommendation-saving")
    ]
    assert [e.text.split(" $")[0] for e in entries] == [t.split(" $")[0] for t in on_insights[:3]]
    link = re.search(r'href="(/insights[^"]*)"[^>]*>\s*See all recommendations', html)
    assert link is not None
    assert link.group(1) == "/insights?month=2026-11"


def test_the_card_is_in_the_page_after_the_transactions_card(
    site: Site, builders: Builders
) -> None:
    site.start()
    builders.import_rows(_busy_rows(), teach=STREAMS)
    html = _dashboard(site)
    assert html.index("transactions-heading") < html.index("dashboard-recommendations-heading")


def test_with_every_recommendation_dismissed_the_card_shows_the_empty_line_and_no_link(
    site: Site, builders: Builders
) -> None:
    site.start()
    builders.import_rows(_busy_rows(), teach=STREAMS)
    for _ in range(4):
        page = site.client.get("/insights?month=2026-11")
        forms = forms_by_action(page.text, "/insights/dismiss")
        if not forms:
            break
        for form in forms:
            site.client.post("/insights/dismiss", data=form, follow_redirects=False)
    html = _dashboard(site)
    assert not elements_with_testid(html, "dashboard-recommendation")
    assert elements_with_testid(html, "dashboard-recommendations-empty")[0].text == (
        "No recommendations for this month."
    )
    assert "See all recommendations" not in visible_text(html)


def test_a_month_with_nothing_to_recommend_shows_the_empty_line(
    site: Site, builders: Builders
) -> None:
    site.start()
    builders.import_rows([("2026-11-03", "EXAMPLE FRESHWAY 3021", "10.00")])
    html = _dashboard(site)
    assert elements_with_testid(html, "dashboard-recommendations-empty")
    assert "See all recommendations" not in visible_text(html)


def test_with_no_transactions_there_is_no_recommendations_card(site: Site) -> None:
    site.start()
    html = _dashboard(site, "")
    assert not elements_with_testid(html, "dashboard-recommendations-empty")
    assert "dashboard-recommendations-heading" not in html


def test_a_category_share_is_of_the_positive_spend(site: Site, builders: Builders) -> None:
    site.start()
    builders.import_rows(
        [
            ("2026-11-03", "EXAMPLE FRESHWAY 3021", "100.00"),
            ("2026-11-05", "EXAMPLE ONLINE MARKETPLACE", "-20.00"),
        ],
        teach={"EXAMPLE ONLINE": "Shopping"},
    )
    rows = elements_with_testid(_dashboard(site), "category-row")
    shares = {row.child_text("category-name"): row.text for row in rows}
    assert "Shopping" in shares
    positive = [text for name, text in shares.items() if name != "Shopping"]
    assert len(positive) == 1
    assert "100.0%" in positive[0]
    assert "%" not in shares["Shopping"]


def test_a_change_that_rounds_to_zero_percent_shows_its_amount_and_no_chip(
    site: Site, builders: Builders
) -> None:
    site.start()
    builders.import_rows(
        [
            ("2026-10-03", "EXAMPLE FRESHWAY 3021", "1000.00"),
            ("2026-11-03", "EXAMPLE FRESHWAY 3021", "1000.01"),
        ]
    )
    html = _dashboard(site)
    assert not elements_with_testid(html, "change-chip")
    assert not re.search(r"(?<![\d.])0\.0%", visible_text(html))
    assert "$0.01" in visible_text(html)


def test_the_phone_list_size_comes_from_the_constant(site: Site, builders: Builders) -> None:
    site.start()
    count = PHONE_LIST_SHOWN + 2
    names = ["ALPHA", "BRAVO", "CHARLIE", "DELTA", "ECHO", "FOXTROT", "GOLF", "HOTEL"][:count]
    builders.import_rows([("2026-11-03", f"EXAMPLE {name} STORE", "10.00") for name in names])
    html = _dashboard(site)
    assert f'data-less="Show top {PHONE_LIST_SHOWN}"' in html
    assert f'data-more="Show top {count}"' in html
    hidden = html.count("max-md:hidden max-md:group-data-[expanded]:grid")
    assert hidden == count - PHONE_LIST_SHOWN
