"""The Insights page through the real app: months, states, the fees card and its linked rows."""

from datetime import date
from urllib.parse import parse_qs, urlsplit

import pytest

from tests.support.builders import Builders, Row
from tests.support.html import (
    PageElement,
    elements_with_testid,
    forms_by_action,
    link_href,
    visible_text,
)
from tests.support.rows import RowSpec, insert_rows
from tests.support.site import Site

HISTORY: list[Row] = [
    ("2026-09-03", "EXAMPLE FRESHWAY 3021", "50.00"),
    ("2026-10-03", "EXAMPLE FRESHWAY 3021", "60.00"),
    ("2026-11-03", "EXAMPLE FRESHWAY 3021", "70.00"),
    ("2026-11-15", "INTEREST CHARGED", "42.18"),
]
NOTE = "Import at least 3 months of statements for recommendations"


SUBSCRIPTION_KINDS = {"subscriptions", "price_rise"}


def _dollars(text: str) -> int:
    """``$1,080/year`` as 1080; an entry without a saving counts as 0."""
    return int(text.removeprefix("$").removesuffix("/year").replace(",", "")) if text else 0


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


def test_the_savings_say_which_twelve_months_they_cover(with_fees: Site) -> None:
    html = _page(with_fees)
    [card] = elements_with_testid(html, "recommendation")
    assert card.child_text("recommendation-saving") == "$42.18/year"
    assert "estimated saving, 12 months to November 2026" in card.text
    assert elements_with_testid(html, "insights-total")[0].text == "$42.18/year"
    assert "12 months to November 2026" in visible_text(html).split("Potential saving", 1)[1]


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


HISTORY_MONTHS = [f"2025-{month}" for month in (11, 12)] + [f"2026-{m:02d}" for m in range(1, 11)]


@pytest.fixture
def with_history_rules(site: Site, builders: Builders) -> Site:
    site.start()
    rows: list[Row] = []
    for month in HISTORY_MONTHS:
        rows.append((f"{month}-10", "EXAMPLE DINER", "200.00"))
        rows.append((f"{month}-12", "EXAMPLE BOOKSHOP", "100.00"))
        rows.append((f"{month}-14", "EXAMPLE STATIONERS", "100.00"))
    rows += [
        ("2026-11-10", "EXAMPLE DINER", "290.00"),
        ("2026-11-12", "EXAMPLE BOOKSHOP", "160.00"),
        ("2026-11-14", "EXAMPLE STATIONERS", "40.00"),
    ]
    rows += [(f"2026-11-{day:02d}", "EXAMPLE CAFE", "5.50") for day in range(1, 21)]
    builders.import_rows(
        rows,
        teach={
            "EXAMPLE DINER": "Eating Out & Takeaway",
            "EXAMPLE BOOKSHOP": "Shopping",
            "EXAMPLE STATIONERS": "Shopping",
        },
    )
    return site


def test_the_history_rules_show_with_the_prd_figures(with_history_rules: Site) -> None:
    html = _page(with_history_rules, "?month=2026-11")
    cards = [
        card
        for card in elements_with_testid(html, "recommendation")
        if card.attrs["data-kind"] not in SUBSCRIPTION_KINDS
    ]
    titles = [card.child_text("recommendation-title") for card in cards]
    assert "Eating Out & Takeaway is $90 (45%) above your 12-month average" in titles
    assert "20 purchases at EXAMPLE CAFE this month ($110)" in titles
    assert "You spent $60 more at EXAMPLE BOOKSHOP than your 12-month average" in titles
    assert not [title for title in titles if "EXAMPLE STATIONERS" in title]
    assert not [title for title in titles if "EXAMPLE DINER" in title]
    savings = {
        card.child_text("recommendation-title"): card.child_text("recommendation-saving")
        for card in cards
    }
    assert savings["Eating Out & Takeaway is $90 (45%) above your 12-month average"] == (
        "$1,080/year"
    )
    assert savings["You spent $60 more at EXAMPLE BOOKSHOP than your 12-month average"] == (
        "$720/year"
    )
    every = elements_with_testid(html, "recommendation")
    listed = [_dollars(card.child_text("recommendation-saving")) for card in every]
    assert 1080 in listed
    assert 720 in listed
    assert elements_with_testid(html, "insights-total")[0].text == f"${sum(listed):,}/year"


INCREASE_TESTIDS = (
    "insight-month",
    "insight-merchant-row",
    "insight-merchant-new",
    "see-in-reporting",
)


def _cards(html: str, kind: str) -> list[PageElement]:
    return [
        card
        for card in elements_with_testid(html, "recommendation")
        if card.attrs["data-kind"] == kind
    ]


def _nested(card: PageElement, testid: str) -> list[PageElement]:
    return [child for child in card.nested if child.testid == testid]


def test_a_category_increase_shows_its_months_and_merchants_after_the_detail(
    with_history_rules: Site,
) -> None:
    html = _page(with_history_rules, "?month=2026-11")
    [card] = _cards(html, "creep")
    assert len(_nested(card, "insight-month")) == 4
    [row] = _nested(card, "insight-merchant-row")
    assert row.child_text("insight-merchant-name") == "EXAMPLE DINER"
    assert row.child_text("insight-merchant-spend") == "$290.00"
    assert row.child_text("insight-merchant-increase") == "up $90.00"
    assert not _nested(card, "insight-merchant-new")
    assert card.text.index("average $200.00") < card.text.index("Month by month")


def test_see_in_reporting_links_the_month_and_the_category(with_history_rules: Site) -> None:
    html = _page(with_history_rules, "?month=2026-11")
    [card] = _cards(html, "creep")
    [link] = _nested(card, "see-in-reporting")
    parts = urlsplit(link.attrs["href"] or "")
    assert parts.path == "/reporting"
    query = parse_qs(parts.query)
    assert query["month"] == ["2026-11"]
    assert query["category"][0].isdigit()
    # The category id is right when the report's total is that category's spend alone.
    assert with_history_rules.report(link.attrs["href"] or "").total == "$290.00"


def test_no_other_recommendation_has_the_increase_elements(with_history_rules: Site) -> None:
    html = _page(with_history_rules, "?month=2026-11")
    others = [
        card
        for card in elements_with_testid(html, "recommendation")
        if card.attrs["data-kind"] != "creep"
    ]
    assert others
    for card in others:
        for testid in INCREASE_TESTIDS:
            assert not _nested(card, testid)


def test_the_increase_wording_is_not_another_rules(with_history_rules: Site) -> None:
    html = _page(with_history_rules, "?month=2026-11")
    [card] = _cards(html, "creep")
    start = card.text.index("Month by month")
    end = card.text.index("See in Reporting") + len("See in Reporting")
    added = card.text[start:end].replace("EXAMPLE DINER", "").lower()
    for phrase in (
        "recurring",
        "went up",
        "new this quarter",
        "in fees and interest",
        "purchases at",
        "more at",
    ):
        assert phrase not in added


def test_dismissing_another_entry_keeps_the_increase_in_the_fragment(
    with_history_rules: Site,
) -> None:
    html = _page(with_history_rules, "?month=2026-11")
    fields = next(
        form
        for form in forms_by_action(html, "/insights/dismiss")
        if form["kind"] == "small_purchases"
    )
    response = with_history_rules.client.post(
        "/insights/dismiss", data=fields, headers={"HX-Request": "true"}
    )
    assert response.status_code == 200
    [card] = _cards(response.text, "creep")
    assert _nested(card, "insight-month")
    assert _nested(card, "see-in-reporting")


def test_the_above_your_usual_card_lists_the_creeping_category(with_history_rules: Site) -> None:
    html = _page(with_history_rules, "?month=2026-11")
    text = visible_text(html)
    assert "Above your usual" in text
    assert "vs 12-month average" in text
    [row] = elements_with_testid(html, "above-usual")
    assert "Eating Out & Takeaway is $90 (45%) above your 12-month average" in row.text
    assert "$290.00 this month \u00b7 average $200.00" in row.text
    assert "No categories are above their usual this month." not in text


def test_the_history_rules_link_the_transactions_of_the_month(with_history_rules: Site) -> None:
    html = _page(with_history_rules, "?month=2026-11")
    href = link_href(html, "EXAMPLE CAFE")
    assert href is not None
    assert parse_qs(urlsplit(href).query) == {"month": ["2026-11"], "q": ["EXAMPLE CAFE"]}


def test_a_month_with_nothing_above_usual_shows_the_muted_line(with_history_rules: Site) -> None:
    html = _page(with_history_rules, "?month=2026-10")
    assert "No categories are above their usual this month." in visible_text(html)
    assert not elements_with_testid(html, "above-usual")


def test_under_three_months_there_is_no_above_your_usual_card(
    site: Site, builders: Builders
) -> None:
    site.start()
    builders.import_rows([("2026-10-03", "EXAMPLE FRESHWAY 3021", "50.00")])
    builders.import_rows([("2026-11-03", "EXAMPLE FRESHWAY 3021", "900.00")])
    text = visible_text(_page(site))
    assert "Above your usual" not in text
    assert not elements_with_testid(_page(site), "above-usual")


RECURRING_MONTHS = ["2026-05", "2026-06", "2026-07", "2026-08", "2026-09", "2026-10"]


@pytest.fixture
def with_subscriptions(site: Site, builders: Builders) -> Site:
    site.start()
    rows: list[Row] = [(f"{month}-05", "EXAMPLE STREAM", "16.99") for month in RECURRING_MONTHS]
    rows += [(f"{month}-08", "EXAMPLE MUSIC", "13.99") for month in RECURRING_MONTHS]
    rows += [("2026-11-05", "EXAMPLE STREAM", "18.99"), ("2026-11-08", "EXAMPLE MUSIC", "13.99")]
    builders.import_rows(rows)
    return site


def test_the_recurring_card_lists_each_payment_with_its_monthly_and_yearly_cost(
    with_subscriptions: Site,
) -> None:
    html = _page(with_subscriptions, "?month=2026-11")
    rows = elements_with_testid(html, "subscription-row")
    assert [row.child_text("subscription-merchant") for row in rows] == [
        "EXAMPLE STREAM",
        "EXAMPLE MUSIC",
    ]
    assert rows[0].child_text("subscription-monthly") == "$18.99"
    assert rows[0].child_text("subscription-annual").startswith("$227.88")
    assert rows[1].child_text("subscription-monthly") == "$13.99"
    assert rows[1].child_text("subscription-annual").startswith("$167.88")
    assert "05/11/2026" in rows[0].text
    assert "12%" in rows[0].child_text("subscription-rise")
    assert not rows[1].child_text("subscription-rise")
    assert not rows[0].child_text("subscription-new")
    [total] = elements_with_testid(html, "subscriptions-total")
    assert "2 recurring payments" in total.text
    assert "$32.98/month" in total.text
    assert "$395.76/year" in total.text


def test_the_price_rises_card_shows_the_before_now_change_and_extra(
    with_subscriptions: Site,
) -> None:
    html = _page(with_subscriptions, "?month=2026-11")
    [row] = elements_with_testid(html, "price-rise-row")
    for text in ("EXAMPLE STREAM", "November 2026", "$16.99", "$18.99", "12%", "+$24.00"):
        assert text in row.text
    assert "Price rises in the last 12 months" in visible_text(html)


def test_empty_recurring_and_price_rise_cards_say_so_in_one_line(
    site: Site, builders: Builders
) -> None:
    site.start()
    builders.import_rows([("2026-11-05", "EXAMPLE SHOP", "20.00")])
    html = _page(site)
    assert elements_with_testid(html, "recurring-empty")[0].text == "No recurring payments found."
    assert elements_with_testid(html, "price-rises-empty")[0].text == (
        "No price rises in the last 12 months."
    )
    assert not elements_with_testid(html, "subscription-row")


def test_a_new_subscription_is_tagged_in_the_card(site: Site, builders: Builders) -> None:
    site.start()
    builders.import_rows(
        [("2026-08-02", "EXAMPLE SHOP", "5.00")]
        + [(f"{month}-05", "EXAMPLE STREAM", "9.99") for month in ("2026-09", "2026-10", "2026-11")]
    )
    html = _page(site)
    [row] = elements_with_testid(html, "subscription-row")
    assert row.child_text("subscription-new") == "New this quarter"
    titles = [
        card.child_text("recommendation-title")
        for card in elements_with_testid(html, "recommendation")
    ]
    assert "EXAMPLE STREAM is new this quarter: $9.99/month" in titles


@pytest.mark.parametrize("query", ["", "?month=2026-11"])
def test_the_subscription_cards_add_no_inline_styles_or_scripts(
    with_subscriptions: Site, query: str
) -> None:
    html = _page(with_subscriptions, query)
    assert "style=" not in html
    assert html.count("<script") == html.count("<script src=")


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
