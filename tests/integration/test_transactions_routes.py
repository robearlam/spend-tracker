"""The transactions page through the real app: months, filters, paging, rows and empty states."""

import re
from urllib.parse import quote

import pytest
from fastapi import FastAPI
from sqlalchemy import select

from spend_tracker.db.engine import SessionFactory
from spend_tracker.db.models import Transaction
from tests.support.builders import Builders, Row
from tests.support.html import (
    elements_with_testid,
    form_value,
    forms_by_action,
    hidden_fields,
    link_href,
    rel_href,
    select_options,
    visible_text,
)
from tests.support.site import Site

NOVEMBER: list[Row] = [
    ("2026-11-03", "EXAMPLE FRESHWAY 3021", "76.40"),
    ("2026-11-03", "EXAMPLE CORNER BAKERY", "12.60"),
    ("2026-11-05", "EXAMPLE ONLINE MARKETPLACE", "-15.00"),
    ("2026-11-10", "PAYMENT - THANK YOU", "-500.00"),
    ("2026-10-20", "EXAMPLE METRO FUEL", "71.85"),
]
STATEMENT_SIZE = 40


def _page(site: Site, query: str = "") -> str:
    response = site.client.get(f"/transactions{query}", follow_redirects=False)
    assert response.status_code == 200
    html: str = response.text
    return html


def _import_many(builders: Builders, count: int, month: str = "2026-11") -> None:
    """``count`` distinct purchases in one month, imported as statements of 40 lines each."""
    rows: list[Row] = [
        (f"{month}-{1 + number % 28:02d}", f"EXAMPLE SHOP {number:03d}", "10.00")
        for number in range(count)
    ]
    for start in range(0, count, STATEMENT_SIZE):
        builders.import_rows(rows[start : start + STATEMENT_SIZE])


def _row_descriptions(html: str) -> list[str]:
    return [e.child_text("description") for e in elements_with_testid(html, "tx-row")]


@pytest.fixture
def november(site: Site, builders: Builders) -> Site:
    site.start()
    builders.import_rows(NOVEMBER)
    return site


def test_a_logged_out_visitor_is_sent_to_login(site: Site) -> None:
    site.create_account()
    response = site.get("/transactions")
    assert (response.status_code, response.headers["location"]) == (303, "/login")


def test_the_latest_month_with_data_is_shown_by_default(november: Site) -> None:
    html = _page(november)
    assert elements_with_testid(html, "month-label")[0].text == "November 2026"
    assert len(elements_with_testid(html, "tx-row")) == 4


@pytest.mark.parametrize("query", ["?month=2030-01", "?month=banana", "?month=2026-13", "?month="])
def test_an_unknown_month_shows_the_latest(november: Site, query: str) -> None:
    assert elements_with_testid(_page(november, query), "month-label")[0].text == "November 2026"


def test_a_month_in_range_without_rows_is_shown_empty(site: Site, builders: Builders) -> None:
    site.start()
    builders.import_rows(
        [("2026-09-05", "EXAMPLE AUGUST ISH", "5.00"), ("2026-11-05", "EXAMPLE B", "5.00")]
    )
    html = _page(site, "?month=2026-10")
    assert elements_with_testid(html, "month-label")[0].text == "October 2026"
    assert "No transactions in October 2026" in visible_text(html)
    assert elements_with_testid(html, "tx-row") == []


def test_rows_of_a_statement_spanning_two_months_split_between_them(
    site: Site, builders: Builders
) -> None:
    site.start()
    builders.import_rows(
        [
            ("2026-12-16", "EXAMPLE DECEMBER ONE", "5.00"),
            ("2026-12-31", "EXAMPLE NEW YEARS EVE", "6.00"),
            ("2027-01-01", "EXAMPLE NEW YEARS DAY", "7.00"),
            ("2027-01-15", "EXAMPLE JANUARY LAST", "8.00"),
        ]
    )
    december = _row_descriptions(_page(site, "?month=2026-12"))
    january = _row_descriptions(_page(site, "?month=2027-01"))
    assert december == ["EXAMPLE NEW YEARS EVE", "EXAMPLE DECEMBER ONE"]
    assert january == ["EXAMPLE JANUARY LAST", "EXAMPLE NEW YEARS DAY"]


def test_all_months_lists_every_month_newest_first(november: Site) -> None:
    html = _page(november, "?month=all")
    assert elements_with_testid(html, "month-label")[0].text == "All time"
    assert _row_descriptions(html)[-1] == "EXAMPLE METRO FUEL"
    assert len(_row_descriptions(html)) == 5


def test_a_refund_is_green_with_a_tag_and_a_real_minus(november: Site) -> None:
    html = _page(november)
    row = next(r for r in elements_with_testid(html, "tx-row") if r.attrs["data-kind"] == "refund")
    amount = row.nested[[n.testid for n in row.nested].index("amount")]
    assert amount.text == "\u2212$15.00"
    assert "text-ui-positive" in amount.attrs["class"]
    assert "Refund" in row.text


def test_a_repayment_is_muted_tagged_and_has_no_category_but_can_be_edited(november: Site) -> None:
    html = _page(november)
    row = next(
        r for r in elements_with_testid(html, "tx-row") if r.attrs["data-kind"] == "repayment"
    )
    assert "text-ui-subtle" in row.attrs["class"]
    assert "Repayment · not counted" in row.text
    assert row.child_text("category") == ""
    assert "\u2014" in row.text
    assert f"/transactions/{row.attrs['data-id']}/edit?next=" in _page(november)
    assert row.child_text("amount") == "$500.00"


def test_each_row_has_an_iso_time_the_formatted_date_and_a_mono_description(
    november: Site,
) -> None:
    row = elements_with_testid(_page(november), "tx-row")[-1]
    assert row.times[0] == ("2026-11-03", "03/11/2026")
    description = row.nested[[n.testid for n in row.nested].index("description")]
    assert "font-mono" in description.attrs["class"]
    assert description.text == "EXAMPLE FRESHWAY 3021"  # same day: the later id is listed first
    assert row.child_text("category") == "Other"


def test_each_editable_row_links_to_its_edit_drawer(november: Site) -> None:
    html = _page(november)
    assert html.count('aria-label="Edit transaction"') == 4  # purchases, the refund, the repayment
    assert len(elements_with_testid(html, "tx-row")) == 4
    assert '<div id="drawer"></div>' in html
    assert 'hx-target="#drawer"' in html
    assert "/edit?next=/transactions" in html


@pytest.mark.parametrize(
    "path",
    [
        "/transactions?month=2026-11",
        "/transactions?from=2026-11-01&to=2026-11-30",
        "/transactions?month=2026-11&q=shop&type=purchase&page=2",
    ],
)
def test_every_row_links_to_its_delete_question_and_back(
    site: Site, builders: Builders, path: str
) -> None:
    site.start()
    _import_many(builders, 60)
    if "page=2" not in path:
        builders.import_rows([("2026-11-10", "PAYMENT - THANK YOU", "-500.00")])
    response = site.client.get(path, follow_redirects=False)

    rows = elements_with_testid(response.text, "tx-row")

    assert rows
    if "page=2" not in path:
        assert "repayment" in {row.attrs["data-kind"] for row in rows}
    for row in rows:
        [button] = [child for child in row.nested if child.testid == "row-delete"]
        address = f"/transactions/{row.attrs['data-id']}/delete?next={quote(path)}"
        assert button.attrs["href"] == button.attrs["hx-get"] == address
        assert "data-dialog-open" in button.attrs
        assert button.attrs["aria-label"].startswith("Delete ")


def test_deleting_the_only_row_of_the_last_page_lands_on_the_first(
    site: Site, builders: Builders
) -> None:
    site.start()
    _import_many(builders, 51)
    second = site.list_view("/transactions?month=2026-11&page=2")
    [row] = second.rows

    after = site.confirm_delete(site.ask_row_delete(second, row))

    assert len(after.rows) == 50
    fields = hidden_fields(after.html, form_id="bulk-form")
    assert fields["next"] == ["/transactions?month=2026-11"]


def test_the_header_counts_and_sums_spend_without_repayments(november: Site) -> None:
    text = elements_with_testid(_page(november), "summary")[0].text
    assert text == "4 transactions · spend $74.00"


def test_the_header_follows_the_filters(november: Site) -> None:
    text = elements_with_testid(_page(november, "?q=bakery"), "summary")[0].text
    assert text == "1 transaction · spend $12.60"


def test_search_ignores_case_and_matches_the_description(november: Site) -> None:
    assert _row_descriptions(_page(november, "?q=fRESHway")) == ["EXAMPLE FRESHWAY 3021"]


def test_a_percent_sign_is_searched_literally(site: Site, builders: Builders) -> None:
    site.start()
    builders.import_rows(
        [("2026-11-03", "EXAMPLE 100% JUICE", "5.00"), ("2026-11-04", "EXAMPLE 1000 JUICE", "5.00")]
    )
    assert _row_descriptions(_page(site, "?q=100%25")) == ["EXAMPLE 100% JUICE"]


def test_the_type_filter_narrows_by_type_and_ignores_unknown_values(november: Site) -> None:
    assert len(_row_descriptions(_page(november, "?type=refund"))) == 1
    assert len(_row_descriptions(_page(november, "?type=repayment"))) == 1
    assert len(_row_descriptions(_page(november, "?type=purchase"))) == 2
    assert len(_row_descriptions(_page(november, "?type=bogus"))) == 4


def test_the_category_filter_narrows_and_ignores_unknown_ids(november: Site) -> None:
    html = _page(november)
    options = {label: value for value, label, _ in select_options(html, "category")}
    assert options["All categories"] == ""
    assert len(options) == 14
    assert len(_row_descriptions(_page(november, f"?category={options['Other']}"))) == 4
    groceries = _page(november, f"?category={options['Groceries']}")
    assert elements_with_testid(groceries, "tx-row") == []
    assert len(_row_descriptions(_page(november, "?category=abc"))) == 4
    assert len(_row_descriptions(_page(november, "?category=99999"))) == 4


def test_filters_combine_and_a_selected_option_is_marked(november: Site) -> None:
    html = _page(november, "?q=example&type=purchase&category=")
    assert _row_descriptions(html) == ["EXAMPLE CORNER BAKERY", "EXAMPLE FRESHWAY 3021"]
    selected = [value for value, _, chosen in select_options(html, "type") if chosen]
    assert selected == ["purchase"]


def test_no_match_offers_clear_filters_that_keeps_the_month(november: Site) -> None:
    html = _page(november, "?month=2026-10&q=nothing-like-this")
    assert "No transactions match" in visible_text(html)
    link = link_href(html, "Clear filters")
    assert link == "/transactions?month=2026-10"
    assert len(_row_descriptions(_page(november, link.removeprefix("/transactions")))) == 1


def test_a_fresh_install_shows_the_import_empty_state(site: Site) -> None:
    site.start()
    html = _page(site)
    assert "No transactions yet" in visible_text(html)
    assert link_href(html, "Import statements") == "/import"
    assert elements_with_testid(html, "month-picker") == []


def test_the_month_picker_disables_next_on_the_latest_and_previous_on_the_earliest(
    november: Site,
) -> None:
    latest = _page(november, "?month=2026-11")
    assert elements_with_testid(latest, "month-next")[0].attrs["aria-disabled"] == "true"
    assert "href" not in elements_with_testid(latest, "month-next")[0].attrs
    assert elements_with_testid(latest, "month-prev")[0].attrs["href"] == (
        "/transactions?month=2026-10"
    )
    earliest = _page(november, "?month=2026-10")
    assert elements_with_testid(earliest, "month-prev")[0].attrs["aria-disabled"] == "true"
    assert elements_with_testid(earliest, "month-next")[0].attrs["href"] == (
        "/transactions?month=2026-11"
    )


def test_all_time_has_no_arrows(november: Site) -> None:
    html = _page(november, "?month=all")
    for testid in ("month-prev", "month-next"):
        assert elements_with_testid(html, testid) == []


# -- timeframes (ADR-013) -----------------------------------------------------------------------


def _picker(html: str) -> dict[str, str]:
    """The picker's links, ``{name: href}``, in page order."""
    [picker] = elements_with_testid(html, "timeframe-picker")
    names = ["Week", "Month", "Year", "All time", "Custom range"]
    assert picker.text == " ".join(names)
    return {name: link_href(html, name) or "" for name in names}


def _current(html: str) -> list[str]:
    return re.findall(r'aria-current="page"\s+class="[^"]*min-w-11[^"]*">([^<]+)</a>', html)


def test_the_picker_links_to_each_timeframe_and_marks_the_current_one(november: Site) -> None:
    html = _page(november)

    assert _picker(html) == {
        "Week": "/transactions?week=2026-11-09",
        "Month": "/transactions?month=2026-11",
        "Year": "/transactions?year=2026",
        "All time": "/transactions?month=all",
        "Custom range": "/transactions?from=2026-11-01&to=2026-11-30",
    }
    assert _current(html) == ["Month"]
    assert _current(_page(november, "?year=2026")) == ["Year"]


@pytest.mark.parametrize(
    ("query", "unit", "previous", "following"),
    [
        ("?week=2026-10-21", "week", None, "/transactions?week=2026-10-26"),
        ("?week=2026-11-10", "week", "/transactions?week=2026-11-02", None),
        ("?year=2026", "year", None, None),
    ],
)
def test_week_and_year_arrows_name_their_unit(
    november: Site, query: str, unit: str, previous: str | None, following: str | None
) -> None:
    html = _page(november, query)

    for testid, label, href in (
        ("month-prev", f"Previous {unit}", previous),
        ("month-next", f"Next {unit}", following),
    ):
        [arrow] = elements_with_testid(html, testid)
        assert arrow.attrs["aria-label"] == label
        assert arrow.attrs.get("href") == href
        assert arrow.attrs.get("aria-disabled") == (None if href else "true")


def test_the_range_form_is_prefilled_and_carries_the_filters(november: Site) -> None:
    html = _page(november, "?from=2026-10-20&to=2026-11-05&q=example&type=purchase")

    [form] = [f for f in forms_by_action(html, "/transactions") if "from" in f]
    assert form == {
        "shown_from": "2026-10-20",
        "shown_to": "2026-11-05",
        "q": "example",
        "type": "purchase",
        "from": "2026-10-20",
        "to": "2026-11-05",
    }
    assert elements_with_testid(html, "month-picker") == []
    assert elements_with_testid(html, "month-label") == []


def test_a_reversed_range_answers_200_and_keeps_the_typed_values(november: Site) -> None:
    html = _page(
        november,
        "?from=2026-11-05&to=2026-10-20&shown_from=2026-11-01&shown_to=2026-11-04",
    )

    assert "The end date must be on or after the start date" in visible_text(html)
    assert form_value(html, "from") == "2026-11-05"
    assert form_value(html, "to") == "2026-10-20"
    assert _row_descriptions(html) == ["EXAMPLE CORNER BAKERY", "EXAMPLE FRESHWAY 3021"]


@pytest.mark.parametrize(
    "query", ["?from=&to=2026-11-04", "?to=banana", "?from=9999-12-31&to=9999-12-31"]
)
def test_an_unusable_range_with_none_shown_is_the_latest_month(november: Site, query: str) -> None:
    html = _page(november, query)

    assert elements_with_testid(html, "month-label")[0].text == "November 2026"
    assert "The end date" not in visible_text(html)


@pytest.mark.parametrize(
    ("query", "label"),
    [("?week=banana", "09/11/2026 \u2013 15/11/2026"), ("?year=9999", "2026")],
)
def test_an_unusable_week_or_year_shows_the_latest(november: Site, query: str, label: str) -> None:
    assert elements_with_testid(_page(november, query), "month-label")[0].text == label


@pytest.mark.parametrize(
    "query", ["?week=2026-10-27", "?from=2026-10-01&to=2026-10-02", "?year=2026"]
)
def test_an_empty_week_year_or_range_says_so(site: Site, builders: Builders, query: str) -> None:
    site.start()
    builders.import_rows([("2025-09-05", "EXAMPLE A", "5.00"), ("2027-11-05", "EXAMPLE B", "5.00")])

    html = _page(site, query)

    assert "No transactions in this timeframe" in visible_text(html)
    assert elements_with_testid(html, "tx-row") == []


@pytest.mark.parametrize(
    ("timeframe", "kept"),
    [
        ("week=2026-11-02", "week=2026-11-02"),
        ("year=2026", "year=2026"),
        ("from=2026-11-01&to=2026-11-30", "from=2026-11-01&to=2026-11-30"),
    ],
)
def test_clear_filters_and_the_edit_link_keep_the_timeframe(
    november: Site, timeframe: str, kept: str
) -> None:
    empty = _page(november, f"?{timeframe}&q=nothing-like-this")
    listed = _page(november, f"?{timeframe}&q=example")

    assert "No transactions match" in visible_text(empty)
    assert link_href(empty, "Clear filters") == f"/transactions?{kept}"
    edit = f"/edit?next={quote(f'/transactions?{kept}&q=example')}"
    assert edit in listed
    assert link_href(listed, "Dashboard") == "/dashboard"
    assert link_href(listed, "Transactions") == "/transactions"
    assert link_href(listed, "Insights") == "/insights"


@pytest.mark.parametrize("timeframe", ["week=2026-11-02", "year=2026"])
def test_paging_and_the_picker_keep_the_timeframe_and_filters(
    site: Site, builders: Builders, timeframe: str
) -> None:
    site.start()
    builders.import_rows(
        [("2026-11-04", f"EXAMPLE SHOP {number:03d}", "1.00") for number in range(40)]
    )
    builders.import_rows(
        [("2026-11-05", f"EXAMPLE STORE {number:03d}", "1.00") for number in range(11)]
    )

    html = _page(site, f"?{timeframe}&q=example")

    assert elements_with_testid(html, "summary")[0].text == "51 transactions · spend $51.00"
    assert rel_href(html, "next") == f"/transactions?{timeframe}&q=example&page=2"
    assert _picker(html)["Month"] == "/transactions?month=2026-11&q=example"
    name, value = timeframe.split("=")
    assert f'<input type="hidden" name="{name}" value="{value}" form="list-filters">' in html


def test_an_empty_database_ignores_the_timeframe(site: Site) -> None:
    site.start()

    html = _page(site, "?year=2026")

    assert "No transactions yet" in visible_text(html)
    assert elements_with_testid(html, "timeframe-picker") == []
    assert elements_with_testid(html, "month-picker") == []


def test_the_picked_month_follows_to_dashboard_and_insights_links(november: Site) -> None:
    html = _page(november, "?month=2026-10")
    assert link_href(html, "Dashboard") == "/dashboard?month=2026-10"
    assert link_href(html, "Transactions") == "/transactions?month=2026-10"
    assert link_href(html, "Insights") == "/insights?month=2026-10"
    assert link_href(html, "Import") == "/import"


def test_the_nav_carries_no_month_on_other_pages(november: Site) -> None:
    html = november.client.get("/import").text
    assert link_href(html, "Dashboard") == "/dashboard"


@pytest.mark.parametrize(
    ("count", "pages", "last_page_rows"), [(49, 1, 49), (50, 1, 50), (51, 2, 1), (100, 2, 50)]
)
def test_paging_boundaries(
    site: Site, builders: Builders, count: int, pages: int, last_page_rows: int
) -> None:
    site.start()
    _import_many(builders, count)
    first = _page(site, "?month=2026-11")
    assert len(_row_descriptions(first)) == min(count, 50)
    assert (f"1\u2013{min(count, 50)} of {count}") in elements_with_testid(first, "range")[0].text
    assert (rel_href(first, "next") is not None) == (pages > 1)
    assert len(site.transactions("2026-11")) == count  # the driver follows every next link
    last = _page(site, f"?month=2026-11&page={pages}")
    assert len(_row_descriptions(last)) == last_page_rows


def test_paging_links_keep_the_filters_and_an_oversized_page_clamps(
    site: Site, builders: Builders
) -> None:
    site.start()
    _import_many(builders, 51)
    html = _page(site, "?month=2026-11&q=shop&type=purchase")
    assert rel_href(html, "next") == "/transactions?month=2026-11&q=shop&type=purchase&page=2"
    clamped = _page(site, "?month=2026-11&page=999")
    assert elements_with_testid(clamped, "range")[0].text == "51\u201351 of 51"
    assert len(_row_descriptions(clamped)) == 1
    assert len(_row_descriptions(_page(site, "?month=2026-11&page=0"))) == 50
    assert len(_row_descriptions(_page(site, "?month=2026-11&page=abc"))) == 50


def test_changing_the_display_settings_never_changes_stored_values(
    november: Site,
) -> None:
    app = november.client.app
    assert isinstance(app, FastAPI)
    factory: SessionFactory = app.state.session_factory

    def stored() -> list[tuple[int, int, str]]:
        with factory() as session:
            return [
                (t.id, t.amount_minor, t.date.isoformat())
                for t in session.scalars(select(Transaction).order_by(Transaction.id))
            ]

    before = stored()
    assert elements_with_testid(_page(november), "amount")[0].text == "$500.00"
    november.update_settings(currency="JPY", date_format="YYYY-MM-DD")
    html = _page(november)
    assert elements_with_testid(html, "tx-row")[0].times[0] == ("2026-11-10", "2026-11-10")
    assert elements_with_testid(html, "amount")[0].text == "¥500"
    assert stored() == before
