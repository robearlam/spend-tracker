"""The Categories & Rules page through the real app: categories, rules, filters and paging."""

from datetime import timedelta

import pytest

from spend_tracker.domain.categories import DEFAULT_CATEGORIES as DEFAULTS
from spend_tracker.domain.thresholds import RULES_PAGE_SIZE
from tests.support.builders import Builders
from tests.support.html import elements_with_testid, form_value, rel_href, visible_text
from tests.support.site import Site
from tests.support.starter import first_by_keyword, starter

GROCER = f"{starter('groceries').keyword} 1234 SYDNEY"  # shipped starter rules' merchants
SUB = starter("subscriptions")
FIRST = first_by_keyword()

DEFAULT_CATEGORIES = [category.name for category in DEFAULTS]


def _page(site: Site, query: str = "") -> str:
    response = site.client.get(f"/categories{query}", follow_redirects=False)
    assert response.status_code == 200
    html: str = response.text
    return html


def _keywords(html: str) -> list[str]:
    return [
        element.child_text("rule-keyword") for element in elements_with_testid(html, "rule-row")
    ]


@pytest.fixture
def started(site: Site) -> Site:
    site.start()
    return site


def test_a_logged_out_visitor_is_sent_to_login(site: Site) -> None:
    site.create_account()
    response = site.get("/categories")
    assert (response.status_code, response.headers["location"]) == (303, "/login")


def test_the_thirteen_categories_are_listed_in_order_with_their_colour_and_count(
    started: Site, builders: Builders
) -> None:
    builders.import_rows(
        [
            ("2026-11-03", GROCER, "54.20"),
            ("2026-11-04", GROCER, "20.00"),
            ("2026-11-05", "EXAMPLE CAFE", "5.00"),
            ("2026-11-10", "PAYMENT - THANK YOU", "-500.00"),
        ]
    )
    html = _page(started)
    rows = elements_with_testid(html, "category-row")

    assert [row.child_text("category-name") for row in rows] == DEFAULT_CATEGORIES
    assert [row.attrs["data-colour"] for row in rows] == [f"cat-{n}" for n in range(1, 14)]
    counts = {row.child_text("category-name"): row.child_text("category-count") for row in rows}
    assert counts["Groceries"] == "2"
    assert counts["Other"] == "1"  # the repayment is not categorised, so it is not counted
    assert counts["Subscriptions"] == "0"


def test_the_page_header_and_the_unbuilt_controls(started: Site) -> None:
    text = visible_text(_page(started))
    assert "Categories & Rules" in text
    assert (
        "Categories group your spending. Rules decide which category a new transaction goes into."
        in text
    )
    assert "Add rule" not in text
    assert "Monthly budget is optional" in text  # T023: budgets are delivered
    # Other cannot be changed, and the page says why (T011) instead of the mockup's "can't delete".
    assert "Other is used for transactions that don't match a rule" in text
    assert "can't delete" not in text


def test_starter_rules_are_listed_alphabetically_with_their_category(started: Site) -> None:
    rules = started.rules()
    starters = [rule for rule in rules if rule.source == "Starter"]
    assert [rule.keyword for rule in starters] == sorted(rule.keyword for rule in starters)
    sample = next(rule for rule in starters if rule.keyword == SUB.keyword)
    assert (sample.category, sample.matches) == ("Subscriptions", 0)
    assert not [rule for rule in rules if rule.source == "Yours"]


def test_learned_rules_come_first_newest_first_with_the_newest_highlighted(
    started: Site, builders: Builders
) -> None:
    builders.import_rows(
        [("2026-11-03", "EXAMPLE OLD SHOP", "5.00"), ("2026-11-04", "EXAMPLE NEW SHOP", "5.00")],
        teach={"OLD SHOP": "Shopping"},
    )
    started.clock.advance(timedelta(days=1))
    started.edit_transaction(
        next(r for r in started.transactions() if "NEW SHOP" in r.description),
        category="Gifts & Charity",
    )
    html = _page(started)
    rows = elements_with_testid(html, "rule-row")

    assert _keywords(html)[:2] == ["EXAMPLE NEW SHOP", "EXAMPLE OLD SHOP"]
    assert "bg-ui-accent-soft" in rows[0].attrs["class"]
    assert "bg-ui-accent-soft" not in rows[1].attrs["class"]
    assert [rows[0].child_text("rule-source"), rows[1].child_text("rule-source")] == [
        "Yours",
        "Yours",
    ]
    assert rows[0].times[0] == ("2026-12-02", "02/12/2026")
    assert rows[0].child_text("rule-matches") == "1"
    assert "merchant" in rows[0].text


def test_search_narrows_the_rules_ignoring_case(started: Site) -> None:
    keywords = _keywords(_page(started, f"?q={SUB.keyword.lower()}"))
    assert keywords == [SUB.keyword]
    assert "No rules match" in visible_text(_page(started, "?q=zzzzzz"))


def test_the_source_filter_keeps_only_that_source(started: Site, builders: Builders) -> None:
    builders.import_rows(
        [("2026-11-03", "EXAMPLE SHOP", "5.00")], teach={"EXAMPLE SHOP": "Shopping"}
    )
    assert _keywords(_page(started, "?source=yours")) == ["EXAMPLE SHOP"]
    starter_only = _keywords(_page(started, "?source=starter"))
    assert "EXAMPLE SHOP" not in starter_only
    assert starter_only[0] == FIRST.keyword
    assert _keywords(_page(started, "?source=nonsense"))[0] == "EXAMPLE SHOP"


def test_rules_are_paged_by_ten_with_a_footer_and_clamped_pages(started: Site) -> None:
    first = _page(started)
    assert len(_keywords(first)) == RULES_PAGE_SIZE
    text = elements_with_testid(first, "range")[0].text
    assert text.startswith("Showing 1\u201310 of ")
    assert "your rules are checked before starter rules" in text
    assert rel_href(first, "next") == "/categories?page=2"

    last = _page(started, "?page=999")
    assert 'aria-current="page"' in last
    assert rel_href(last, "next") is None
    assert rel_href(last, "prev") is not None
    assert _page(started, "?page=banana") == first


def test_paging_keeps_the_search_and_the_source(started: Site) -> None:
    html = _page(started, "?q=e&source=starter")
    assert rel_href(html, "next") == "/categories?q=e&source=starter&page=2"


def test_a_form_with_the_search_box_and_a_source_select_is_offered(started: Site) -> None:
    html = _page(started)
    assert 'role="search"' in html
    assert 'name="q"' in html
    assert 'name="source"' in html
    assert "data-autosubmit" in html
    assert form_value(html, "csrf_token")
