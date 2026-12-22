"""PRD 002: the Review page groups a merchant's flagged, unreviewed transactions into one card.

The PRD calls the bakery ``EXAMPLE BAKERY``. The merchant name derived from the description
``EXAMPLE BAKERY HILLTON`` keeps the suburb, and the PRD leaves that derivation unchanged, so the
bakery's name and rule are matched by how they start.
"""

import pytest

from tests.support.builders import Builders, Row
from tests.support.html import money_text
from tests.support.site import ReviewCardView, Site, TxRow

PENDING_GROUPS = "pending: F5 review cards grouped by merchant"
PENDING_UNDO = "pending: F5 undo of a group review"

BAKERY_AND_BARBER: list[Row] = [
    ("2026-11-02", "EXAMPLE BAKERY HILLTON", "4.50"),
    ("2026-11-09", "EXAMPLE BAKERY HILLTON", "6.20"),
    ("2026-11-16", "EXAMPLE BAKERY HILLTON", "3.80"),
    ("2026-11-17", "SQ *JOES BARBERS HILLTON", "18.00"),
]
BAKERY_DATES = ["2026-11-02", "2026-11-09", "2026-11-16"]
EATING_OUT = "Eating Out & Takeaway"


def _reasons(item: TxRow) -> str:
    return " | ".join(item.reasons).lower()


def _cards(site: Site) -> list[ReviewCardView]:
    return [card for page in site.review_pages() for card in page]


def _bakery_row(site: Site) -> TxRow:
    return next(item for item in site.review_items() if "BAKERY" in item.description)


def _bakery_transactions(site: Site) -> list[TxRow]:
    rows = [row for row in site.transactions("2026-11") if "BAKERY" in row.description]
    return sorted(rows, key=lambda row: row.iso_date)


def _import_new_merchant_after_history(builders: Builders, rows: list[Row]) -> None:
    """More than three months of history with nothing from the new merchant, then ``rows``."""
    builders.import_rows(
        [(f"2026-{month:02d}-10", "WOOLWORTHS 1234 SYDNEY", "50.00") for month in range(6, 11)]
    )
    builders.import_rows(rows)


@pytest.mark.skip(reason=PENDING_GROUPS)
def test_f05_a_merchant_with_several_open_transactions_is_one_group_card(
    site: Site, builders: Builders
) -> None:
    """PRD 002: three bakery rows and one barber row -> a `JOES BARBERS` single card, then a
    bakery group card with `3 transactions`, total `$14.50`, listing the three rows. Badge 4."""
    site.start()
    builders.import_rows(BAKERY_AND_BARBER)

    barber, bakery = _cards(site)

    assert not barber.grouped
    assert barber.merchant == "JOES BARBERS"
    assert [row.amount for row in barber.rows] == ["$18.00"]
    assert bakery.grouped
    assert bakery.merchant.startswith("EXAMPLE BAKERY")
    assert bakery.count == "3 transactions"
    assert bakery.total == "$14.50"
    assert [row.iso_date for row in bakery.rows] == BAKERY_DATES
    assert [row.description for row in bakery.rows] == ["EXAMPLE BAKERY HILLTON"] * 3
    assert [row.amount for row in bakery.rows] == ["$4.50", "$6.20", "$3.80"]
    assert all("couldn't categorise" in _reasons(row) for row in bakery.rows)
    assert site.review_count() == 4


@pytest.mark.skip(reason=PENDING_GROUPS)
def test_f05_just_this_once_on_a_group_reviews_every_row_without_a_rule(
    site: Site, builders: Builders
) -> None:
    """PRD 002: Eating Out & Takeaway, "Just this once", Mark reviewed -> all three rows are
    categorised and reviewed, no rule, the group leaves, badge 1; the November list still shows
    three separate rows."""
    site.start()
    builders.import_rows(BAKERY_AND_BARBER)

    site.review_update(_bakery_row(site), category=EATING_OUT, just_this_once=True, reviewed=True)

    assert [item.merchant for item in site.review_items()] == ["JOES BARBERS"]
    assert site.review_count() == 1
    assert [rule for rule in site.rules() if rule.source == "Yours"] == []
    rows = _bakery_transactions(site)
    assert [row.iso_date for row in rows] == BAKERY_DATES
    assert [row.category for row in rows] == [EATING_OUT] * 3


@pytest.mark.skip(reason=PENDING_GROUPS)
def test_f05_choosing_a_category_on_a_group_teaches_the_merchant(
    site: Site, builders: Builders
) -> None:
    """PRD 002: the same without "Just this once" -> the same result, plus a learned rule
    for the bakery -> Eating Out & Takeaway."""
    site.start()
    builders.import_rows(BAKERY_AND_BARBER)

    site.review_update(_bakery_row(site), category=EATING_OUT, reviewed=True)

    assert [item.merchant for item in site.review_items()] == ["JOES BARBERS"]
    assert site.review_count() == 1
    [rule] = [rule for rule in site.rules() if rule.source == "Yours"]
    assert rule.keyword.startswith("EXAMPLE BAKERY")
    assert rule.category == EATING_OUT
    rows = _bakery_transactions(site)
    assert [row.iso_date for row in rows] == BAKERY_DATES
    assert [row.category for row in rows] == [EATING_OUT] * 3


@pytest.mark.skip(reason=PENDING_GROUPS)
def test_f05_a_group_keeps_each_rows_reasons_and_saves_the_note_on_all(
    site: Site, builders: Builders
) -> None:
    """PRD 002: two `ACME WIDGETS PTY` rows, one also `new merchant over $150` -> one group card
    with each row's own chips; add note `gate hardware`, Mark reviewed -> both reviewed with it."""
    site.start()
    _import_new_merchant_after_history(
        builders,
        [
            ("2026-11-03", "ACME WIDGETS PTY", "400.00"),
            ("2026-11-10", "ACME WIDGETS PTY", "45.00"),
        ],
    )

    [card] = _cards(site)
    assert card.grouped
    assert card.count == "2 transactions"
    assert card.total == "$445.00"
    large, small = card.rows
    assert "couldn't categorise" in _reasons(large)
    assert "over $150" in _reasons(large)
    assert "couldn't categorise" in _reasons(small)
    assert "over $150" not in _reasons(small)

    site.review_update(large, note="gate hardware", reviewed=True)

    assert site.review_items() == []
    assert site.review_count() == 0
    acme = [row for row in site.transactions("2026-11") if "ACME" in row.description]
    assert [row.note for row in acme] == ["gate hardware"] * 2


@pytest.mark.skip(reason=PENDING_GROUPS)
def test_f05_mark_reviewed_keeps_differing_categories_in_a_group(
    site: Site, builders: Builders
) -> None:
    """PRD 002: the group's transactions have different categories -> the picker starts on
    `Keep current categories` and Mark reviewed leaves each one's category as it is."""
    site.start()
    _import_new_merchant_after_history(
        builders,
        [
            ("2026-11-03", "ACME WIDGETS PTY", "400.00"),
            ("2026-11-10", "ACME WIDGETS PTY", "45.00"),
        ],
    )
    large = next(row for row in site.transactions("2026-11") if row.amount == "$400.00")
    site.edit_transaction(large, category="Shopping", just_this_once=True)
    assert "Keep current categories" in site.visible_text("/review")

    site.review_update(site.review_items()[0], reviewed=True)

    assert site.review_items() == []
    categories = {
        row.amount: row.category
        for row in site.transactions("2026-11")
        if "ACME" in row.description
    }
    assert categories == {"$400.00": "Shopping", "$45.00": "Other"}


@pytest.mark.skip(reason=PENDING_GROUPS)
def test_f05_groups_are_made_by_merchant_name_not_description(
    site: Site, builders: Builders
) -> None:
    """PRD 002: `SQ *JOES BARBERS HILLTON` and `SQ *JOES BARBERS NORTHTOWN` are both
    `JOES BARBERS`, so they share one card; a refund is subtracted from its total."""
    site.start()
    builders.import_rows(
        [
            ("2026-11-03", "SQ *JOES BARBERS HILLTON", "18.00"),
            ("2026-11-12", "SQ *JOES BARBERS NORTHTOWN", "20.00"),
            ("2026-11-14", "SQ *JOES BARBERS HILLTON", "-5.00"),
        ]
    )

    [card] = _cards(site)

    assert card.grouped
    assert card.merchant == "JOES BARBERS"
    assert card.count == "3 transactions"
    assert card.total == "$33.00"
    assert [row.amount for row in card.rows] == ["$18.00", "$20.00", money_text("-$5.00")]


@pytest.mark.skip(reason=PENDING_GROUPS)
def test_f05_a_page_counts_cards_and_never_splits_a_group(site: Site, builders: Builders) -> None:
    """PRD 002: pagination counts cards (a group is one card) and a group is never split across
    pages: 49 newer single cards and a group of three fill page one; one older card follows."""
    site.start()
    suffixes = [f"Q{letter}" for letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"]
    suffixes += [f"Z{letter}" for letter in "ABCDEFGHIJKLMNOPQRSTUVW"]
    builders.import_rows(
        [("2026-11-20", f"EXAMPLE SHOP {suffix}", "9.00") for suffix in suffixes]
        + [
            ("2026-11-02", "ACME WIDGETS PTY", "10.00"),
            ("2026-11-05", "ACME WIDGETS PTY", "11.00"),
            ("2026-11-10", "ACME WIDGETS PTY", "12.00"),
            ("2026-11-01", "EXAMPLE CORNER STALL", "8.00"),
        ]
    )

    first, second = site.review_pages()

    assert len(first) == 50
    assert first[-1].grouped
    assert [row.amount for row in first[-1].rows] == ["$10.00", "$11.00", "$12.00"]
    assert [card.merchant for card in second] == ["EXAMPLE CORNER STALL"]
    assert site.review_count() == 53


@pytest.mark.skip(reason=PENDING_UNDO)
def test_f05_undo_puts_the_whole_group_back(site: Site, builders: Builders) -> None:
    """PRD 002: Undo on the "Marked reviewed" toast puts the whole group back in the review list;
    it doesn't revert categories or rules."""
    site.start()
    builders.import_rows(BAKERY_AND_BARBER)

    site.review_mark_reviewed_and_undo(_bakery_row(site), category=EATING_OUT)

    assert site.review_count() == 4
    barber, bakery = _cards(site)
    assert bakery.grouped
    assert [row.iso_date for row in bakery.rows] == BAKERY_DATES
    assert [row.category for row in bakery.rows] == [EATING_OUT] * 3
    assert [rule.category for rule in site.rules() if rule.source == "Yours"] == [EATING_OUT]

    # A later categorising save elsewhere must not take the group off the list again.
    site.review_update(barber.rows[0], category="Health & Personal Care")

    assert sorted(row.iso_date for row in site.review_items()) == BAKERY_DATES
    assert site.review_count() == 3
