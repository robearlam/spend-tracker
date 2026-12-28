"""The dashboard page through the real app: months, cards, the transactions card and its states."""

import json
from datetime import date

import pytest

from tests.support.builders import Builders, Row
from tests.support.html import MINUS, elements_with_testid, link_href, visible_text
from tests.support.rows import RowSpec, insert_rows
from tests.support.site import Site
from tests.support.starter import starter

GROCER = f"{starter('groceries').keyword} 1234 SYDNEY"  # a shipped starter rule's merchant

TWO_MONTHS: list[Row] = [
    ("2026-10-20", "EXAMPLE METRO FUEL", "100.00"),
    ("2026-11-03", "EXAMPLE FRESHWAY 3021", "76.40"),
    ("2026-11-03", "EXAMPLE CORNER BAKERY", "30.90"),
    ("2026-11-05", "EXAMPLE ONLINE MARKETPLACE", "-15.00"),
    ("2026-11-10", "PAYMENT - THANK YOU", "-500.00"),
]
HTMX = {"HX-Request": "true", "HX-Target": "dashboard-transactions"}


def _page(site: Site, query: str = "", headers: dict[str, str] | None = None) -> str:
    response = site.client.get(f"/dashboard{query}", headers=headers, follow_redirects=False)
    assert response.status_code == 200
    html: str = response.text
    return html


def _label(html: str) -> str:
    return elements_with_testid(html, "month-label")[0].text


def _spec(day: str, merchant: str, amount: int, category: str, kind: str = "purchase") -> RowSpec:
    return (date.fromisoformat(day), merchant, amount, kind, category)


@pytest.fixture
def two_months(site: Site, builders: Builders) -> Site:
    site.start()
    builders.import_rows(TWO_MONTHS)
    return site


def test_a_logged_out_visitor_is_sent_to_login(site: Site) -> None:
    site.create_account()
    response = site.get("/dashboard")
    assert (response.status_code, response.headers["location"]) == (303, "/login")


def test_the_latest_month_with_data_is_shown_by_default(two_months: Site) -> None:
    html = _page(two_months)
    assert _label(html) == "November 2026"
    assert elements_with_testid(html, "total")[0].text == "$92.30"


@pytest.mark.parametrize(
    "query", ["?month=2030-01", "?month=banana", "?month=2026-09", "?month=all"]
)
def test_an_unknown_out_of_range_or_all_month_shows_the_latest(
    two_months: Site, query: str
) -> None:
    assert _label(_page(two_months, query)) == "November 2026"


def test_the_picker_arrows_are_disabled_at_the_ends_and_link_to_the_dashboard(
    two_months: Site,
) -> None:
    latest = _page(two_months, "?month=2026-11")
    assert elements_with_testid(latest, "month-next")[0].attrs.get("aria-disabled") == "true"
    assert elements_with_testid(latest, "month-prev")[0].attrs["href"] == "/dashboard?month=2026-10"
    earliest = _page(two_months, "?month=2026-10")
    assert elements_with_testid(earliest, "month-prev")[0].attrs.get("aria-disabled") == "true"
    assert (
        elements_with_testid(earliest, "month-next")[0].attrs["href"] == "/dashboard?month=2026-11"
    )


def test_the_navigation_carries_the_month_to_the_other_month_pages(two_months: Site) -> None:
    html = _page(two_months, "?month=2026-10")
    assert link_href(html, "Transactions") == "/transactions?month=2026-10"
    assert link_href(html, "Insights") == "/insights?month=2026-10"


def test_an_increase_shows_an_amber_up_chip_and_the_change_from_last_month(site: Site) -> None:
    site.start()
    insert_rows(
        site,
        [
            _spec("2026-10-03", "FRESH", 100_00, "Groceries"),
            _spec("2026-11-03", "FRESH", 107_30, "Groceries"),
        ],
    )
    html = _page(site)
    text = visible_text(html)
    assert "+$7.30" in text
    assert "from $100.00" in text
    chip = elements_with_testid(html, "change-chip")[0]
    assert chip.text == "▲ 7.3%"
    assert "bg-ui-warning-soft" in chip.attrs["class"]


def test_a_decrease_shows_a_green_down_chip(two_months: Site) -> None:
    html = _page(two_months)
    text = visible_text(html)
    assert f"{MINUS}$7.70" in text
    assert "from $100.00" in text
    chip = elements_with_testid(html, "change-chip")[0]
    assert chip.text == "▼ 7.7%"
    assert "bg-ui-positive-soft" in chip.attrs["class"]


def test_the_first_month_has_no_earlier_months_to_compare_with(two_months: Site) -> None:
    html = _page(two_months, "?month=2026-10")
    assert visible_text(html).count("No earlier months") == 2
    assert elements_with_testid(html, "change-chip") == []


def test_the_average_card_names_what_it_is_measured_from(two_months: Site) -> None:
    text = visible_text(_page(two_months))
    assert "vs 12-month average" in text
    assert "average $100.00" in text


def test_the_total_card_counts_purchases_and_refunds_and_the_transactions_card_counts_everything(
    two_months: Site,
) -> None:
    # T023: the count moved from its own stat card (now Budgets) to the Transactions card's head.
    html = _page(two_months)
    assert "3 purchases and refunds" in visible_text(html)
    count = elements_with_testid(html, "transaction-count")[0]
    assert count.text == "4 transactions · including 1 repayment"


def test_the_category_table_shows_negative_totals_with_a_real_minus(
    site: Site,
) -> None:
    site.start()
    insert_rows(
        site,
        [
            _spec("2026-11-03", "FRESH", 5420, "Groceries"),
            _spec("2026-11-05", "ONLINE", 1500, "Shopping", "refund"),
        ],
    )
    html = _page(site)
    rows = {
        row.child_text("category-name"): row.child_text("category-spend")
        for row in elements_with_testid(html, "category-row")
    }
    assert rows == {"Groceries": "$54.20", "Shopping": f"{MINUS}$15.00"}


def test_a_month_in_range_with_no_rows_shows_zero_and_the_empty_messages(site: Site) -> None:
    site.start()
    insert_rows(
        site,
        [
            _spec("2026-09-03", "FRESH", 5420, "Groceries"),
            _spec("2026-11-03", "FRESH", 100, "Other"),
        ],
    )
    html = _page(site, "?month=2026-10")
    assert elements_with_testid(html, "total")[0].text == "$0.00"
    # The category and merchants cards are empty; the way to Reporting stays.
    assert visible_text(html).count("No spending in this month") == 2
    assert elements_with_testid(html, "category-row") == []
    assert link_href(html, "See more in Reporting") == "/reporting?month=2026-10"


def test_show_all_appears_only_when_there_are_more_than_five_categories(site: Site) -> None:
    site.start()
    names = ["Groceries", "Shopping", "Subscriptions", "Other", "Bills & Utilities"]
    insert_rows(
        site, [_spec("2026-11-03", f"SHOP {n}", 1000 + n, name) for n, name in enumerate(names)]
    )
    assert "Show all" not in visible_text(_page(site))
    insert_rows(site, [_spec("2026-11-04", "SIXTH", 900, "Transport & Fuel")])
    html = _page(site)
    assert "Show all 6 categories" in visible_text(html)


def test_the_show_top_button_has_a_space_before_aria_expanded(site: Site) -> None:
    site.start()
    insert_rows(
        site,
        [_spec("2026-11-03", f"SHOP {n}", 1000 + n, "Groceries") for n in range(8)],
    )
    html = _page(site)
    assert 'data-less="Show top 5" aria-expanded="false"' in html
    assert '"aria-expanded' not in html


def test_merchants_have_bars_and_counts_outside_their_name(site: Site) -> None:
    site.start()
    insert_rows(
        site,
        [
            _spec("2026-11-03", "FRESH", 6000, "Groceries"),
            _spec("2026-11-04", "FRESH", 2000, "Groceries"),
            _spec("2026-11-05", "BAKERY", 4000, "Groceries"),
        ],
    )
    html = _page(site)
    rows = elements_with_testid(html, "merchant-row")
    assert [row.child_text("merchant-name") for row in rows] == ["FRESH", "BAKERY"]
    assert "2\u00d7" in rows[0].text  # the count sits beside the name, outside it
    assert "\u00d7" not in rows[0].child_text("merchant-name")
    assert 'data-percent="100"' in html
    assert 'data-percent="50"' in html


def test_the_transactions_card_shows_eight_rows_and_counts_every_transaction(
    site: Site,
) -> None:
    site.start()
    insert_rows(
        site,
        [_spec(f"2026-11-{day:02d}", f"SHOP {day:02d}", 1000, "Other") for day in range(1, 11)]
        + [_spec("2026-11-12", "PAYMENT", 9000, "Other", "repayment")],
    )
    html = _page(site)
    assert len(elements_with_testid(html, "dashboard-tx-row")) == 8
    assert elements_with_testid(html, "tx-row") == []
    assert "Showing 8 of 11" in visible_text(html)


def test_refund_and_repayment_rows_are_tagged_and_the_refund_is_green(site: Site) -> None:
    site.start()
    insert_rows(
        site,
        [
            _spec("2026-11-03", "ONLINE", 1500, "Shopping", "refund"),
            _spec("2026-11-04", "PAYMENT", 9000, "Other", "repayment"),
        ],
    )
    html = _page(site)
    rows = {row.attrs["data-kind"]: row for row in elements_with_testid(html, "dashboard-tx-row")}
    assert "Repayment · not counted" in rows["repayment"].text
    assert "text-ui-subtle" in rows["repayment"].attrs["class"]
    assert "Refund" in rows["refund"].text
    assert f"{MINUS}$15.00" in rows["refund"].text
    refund_markup = html.split('data-kind="refund"', 1)[1].split("</tr>", 1)[0]
    assert 'max-md:font-semibold text-ui-positive"' in refund_markup  # the amount is green


def test_search_and_category_narrow_only_the_transactions_card(two_months: Site) -> None:
    plain = _page(two_months)
    searched = _page(two_months, "?month=2026-11&q=bakery")
    rows = elements_with_testid(searched, "dashboard-tx-row")
    assert len(rows) == 1
    assert "EXAMPLE CORNER BAKERY" in rows[0].text
    assert (
        elements_with_testid(searched, "total")[0].text
        == elements_with_testid(plain, "total")[0].text
    )
    assert [e.text for e in elements_with_testid(searched, "category-row")] == [
        e.text for e in elements_with_testid(plain, "category-row")
    ]


def test_an_htmx_request_for_the_card_returns_only_the_fragment(two_months: Site) -> None:
    fragment = _page(two_months, "?month=2026-11&q=bakery", HTMX)
    assert "<html" not in fragment
    assert 'id="dashboard-transactions"' in fragment
    assert len(elements_with_testid(fragment, "dashboard-tx-row")) == 1
    other_target = _page(
        two_months, "?month=2026-11", {"HX-Request": "true", "HX-Target": "drawer"}
    )
    assert "<html" in other_target


def test_view_all_keeps_the_month_search_and_category(two_months: Site) -> None:
    html = _page(two_months, "?month=2026-11&q=bakery")
    assert link_href(html, "View all transactions →") == "/transactions?month=2026-11&q=bakery"


def test_no_matching_transactions_says_so(two_months: Site) -> None:
    text = visible_text(_page(two_months, "?month=2026-11&q=zzzz"))
    assert "No transactions match" in text


def test_a_fresh_account_shows_the_empty_state_without_a_picker(site: Site) -> None:
    site.start()
    html = _page(site)
    text = visible_text(html)
    assert "No spending to show yet" in text
    assert elements_with_testid(html, "month-picker") == []
    assert html.count("border-dashed") == 4


def _budget_month(site: Site, builders: Builders, spend: str = "680.00") -> Site:
    """November 2026 with Groceries at ``spend`` and a $20 Eating Out purchase, nothing budgeted."""
    site.start()
    builders.import_rows(
        [
            ("2026-11-10", GROCER, spend),
            ("2026-11-12", "EXAMPLE DINER", "20.00"),
        ],
        teach={"EXAMPLE DINER": "Eating Out & Takeaway"},
    )
    return site


def _summary(html: str) -> str:
    return elements_with_testid(html, "budgets-summary")[0].text


def _budget_cells(html: str) -> dict[str, str]:
    return {
        row.child_text("category-name"): row.child_text("category-budget")
        for row in elements_with_testid(html, "category-row")
    }


def test_with_no_budgets_the_stat_says_so_and_links_to_the_categories_page(
    site: Site, builders: Builders
) -> None:
    html = _page(_budget_month(site, builders))
    assert _summary(html) == "No budgets set"
    assert link_href(html, "Set budgets →") == "/categories"
    assert set(_budget_cells(html).values()) == {"—"}
    assert elements_with_testid(html, "budget-over") == []


def test_with_budgets_all_within_limit_the_stat_says_on_track(
    site: Site, builders: Builders
) -> None:
    started = _budget_month(site, builders)
    started.set_budget("Groceries", "900")
    html = _page(started)
    assert _summary(html) == "On track"
    assert _budget_cells(html) == {"Groceries": "of $900", "Eating Out & Takeaway": "—"}
    assert elements_with_testid(html, "budget-over") == []


def test_an_over_budget_category_shows_how_far_over_and_its_row_is_amber(
    site: Site, builders: Builders
) -> None:
    started = _budget_month(site, builders)
    started.set_budget("Groceries", "600")
    started.set_budget("Eating Out & Takeaway", "100")
    html = _page(started)
    assert _summary(html) == "1 over budget"
    caption = visible_text(html)
    assert "Groceries · 1 on track" in caption
    assert _budget_cells(html)["Groceries"] == "$80 over budget"
    assert elements_with_testid(html, "budget-over")[0].text == "$80 over budget"
    table = elements_with_testid(html, "category-row")
    rows = {row.child_text("category-name"): row for row in table}
    assert "bg-ui-warning-soft" in rows["Groceries"].attrs["class"]
    assert "bg-ui-warning-soft" not in rows["Eating Out & Takeaway"].attrs["class"]


def test_the_stat_names_the_first_over_budget_category_and_how_many_more(
    site: Site, builders: Builders
) -> None:
    started = _budget_month(site, builders)
    started.set_budget("Groceries", "600")
    started.set_budget("Eating Out & Takeaway", "10")
    html = _page(started)
    assert _summary(html) == "2 over budget"
    assert "Groceries +1 more · 0 on track" in visible_text(html)


@pytest.mark.parametrize(
    ("budget", "stat"),
    [("680", "On track"), ("679.99", "1 over budget"), ("680.01", "On track")],
)
def test_spending_exactly_the_budget_is_not_over_and_one_cent_more_is(
    site: Site, builders: Builders, budget: str, stat: str
) -> None:
    started = _budget_month(site, builders)
    started.set_budget("Groceries", budget)
    html = _page(started)
    assert _summary(html) == stat
    if stat != "On track":
        assert _budget_cells(html)["Groceries"] == "$0.01 over budget"


def test_a_budget_with_no_spending_this_month_counts_as_on_track(
    site: Site, builders: Builders
) -> None:
    started = _budget_month(site, builders)
    started.set_budget("Shopping", "50")
    html = _page(started)
    assert _summary(html) == "On track"
    assert "Shopping" not in _budget_cells(html)  # no spending, so no row in the table


def test_a_budgeted_category_with_refunds_beating_purchases_is_on_track(
    site: Site, builders: Builders
) -> None:
    site.start()
    builders.import_rows(
        [("2026-11-03", "EXAMPLE SHOP", "10.00"), ("2026-11-04", "EXAMPLE SHOP", "-30.00")],
        teach={"EXAMPLE SHOP": "Shopping"},
    )
    site.set_budget("Shopping", "5")
    html = _page(site)
    assert _summary(html) == "On track"
    assert _budget_cells(html)["Shopping"] == "of $5"


def test_the_callout_is_hidden_when_nothing_needs_review(site: Site, builders: Builders) -> None:
    site.start()
    builders.import_rows([("2026-11-03", GROCER, "15.10")])

    html = _page(site)

    assert elements_with_testid(html, "review-callout") == []
    assert "need review" not in visible_text(html)
    assert "needs review" not in visible_text(html)


def test_the_callout_counts_the_transactions_and_links_to_review(
    site: Site, builders: Builders
) -> None:
    site.start()
    builders.import_rows(
        [
            ("2026-11-03", "ACME WIDGETS PTY", "45.00"),
            ("2026-11-05", "GADGET HUT 77", "12.50"),
            ("2026-11-09", "BOLT AND NUT CO", "8.20"),
            ("2026-11-02", GROCER, "15.10"),
        ]
    )

    html = _page(site)

    [callout] = elements_with_testid(html, "review-callout")
    assert callout.child_text("review-callout-text") == "3 transactions need review"
    assert link_href(html, "Review them →") == "/review"
    assert html.index('data-testid="review-callout"') < html.index('aria-label="Summary"')


def test_the_callout_reads_in_the_singular_for_one(site: Site, builders: Builders) -> None:
    site.start()
    builders.import_rows([("2026-11-03", "ACME WIDGETS PTY", "45.00")])

    [callout] = elements_with_testid(_page(site), "review-callout")

    assert callout.child_text("review-callout-text") == "1 transaction needs review"


def test_a_reviewed_row_leaves_the_callout(site: Site, builders: Builders) -> None:
    site.start()
    builders.import_rows([("2026-11-03", "ACME WIDGETS PTY", "45.00")])
    [item] = site.review_items()

    site.review_update(item, reviewed=True)

    assert elements_with_testid(_page(site), "review-callout") == []


@pytest.mark.parametrize("query", ["", "?month=2026-11"])
def test_the_page_has_no_inline_styles_or_scripts(two_months: Site, query: str) -> None:
    html = _page(two_months, query)
    assert "style=" not in html
    assert html.count("<script") == html.count("<script src=")


def test_the_empty_dashboard_has_no_inline_styles_or_scripts(site: Site) -> None:
    site.start()
    html = _page(site)
    assert "style=" not in html
    assert html.count("<script") == html.count("<script src=")


def test_amounts_use_the_accounts_currency(site: Site, builders: Builders) -> None:
    site.start(currency="GBP")
    builders.import_rows([("2026-11-03", "EXAMPLE SHOP NORTHTOWN", "54.20")])
    html = _page(site)
    assert elements_with_testid(html, "total")[0].text == "£54.20"
    chart = json.loads(html.split("data-chart='", 1)[1].split("'", 1)[0])
    assert chart["formatted"] == ["£54.20"]
