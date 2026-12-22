"""PRD 004: "Show hidden" on the transactions list, and Unhide."""

from pathlib import Path

import pytest

from tests.support import statements
from tests.support.builders import Builders
from tests.support.site import Site, TxRow

PENDING = "pending: F6 show hidden and unhide"

WINE = "SQ *EXAMPLE WINE CELLARS BRIGHTVALE"


def _row(site: Site, description: str) -> TxRow:
    return next(row for row in site.transactions() if row.description == description)


@pytest.mark.skip(reason=PENDING)
def test_f06_show_hidden_lists_it_and_unhide_brings_it_back(site: Site, tmp_path: Path) -> None:
    """PRD 004: hide the $55.35 purchase from Review, open Show hidden -> it is listed. Unhide ->
    it leaves that view, is back in the November 2026 list and on Review, spend $93.35."""
    site.start()
    site.confirm(site.upload(statements.layout_a(tmp_path, "november.pdf")))
    site.review_hide(next(item for item in site.review_items() if item.description == WINE))
    assert site.link_target("/transactions?month=2026-11", "Show hidden") == "/transactions/hidden"

    [hidden] = site.hidden_transactions()
    assert (hidden.description, hidden.amount, hidden.iso_date) == (WINE, "$55.35", "2026-11-01")

    site.unhide(hidden)

    assert site.hidden_transactions() == []
    assert WINE in [row.description for row in site.transactions("2026-11")]
    assert WINE in [item.description for item in site.review_items()]
    assert site.dashboard("2026-11").total == "$93.35"


@pytest.mark.skip(reason=PENDING)
def test_f06_an_unhidden_reviewed_transaction_stays_off_review(
    site: Site, builders: Builders
) -> None:
    """PRD 004: mark a transaction reviewed, hide it from the edit drawer, unhide it -> it is in
    the transactions list, with its note, and not on Review."""
    site.start()
    builders.import_rows([("2026-11-03", "ACME WIDGETS PTY", "45.00")])
    [item] = site.review_items()
    site.review_update(item, note="gate hardware", reviewed=True)
    [row] = site.transactions("2026-11")
    site.hide_from_drawer(row)
    [hidden] = site.hidden_transactions()

    site.unhide(hidden)

    [row] = site.transactions("2026-11")
    assert row.note == "gate hardware"
    assert site.review_items() == []
    assert site.review_count() == 0


@pytest.mark.skip(reason=PENDING)
def test_f06_show_hidden_lists_every_month_newest_first(site: Site, builders: Builders) -> None:
    """PRD 004: every hidden transaction from every month, newest first, with date, description,
    category and amount; available even when every transaction is hidden."""
    site.start()
    builders.import_rows(
        [
            ("2026-10-03", "WOOLWORTHS 1234 SYDNEY", "40.00"),
            ("2026-11-04", "NETFLIX.COM", "16.99"),
        ]
    )
    for row in site.transactions():
        site.hide_from_drawer(row)

    assert site.transactions() == []
    assert site.link_target("/transactions", "Show hidden") == "/transactions/hidden"
    hidden = site.hidden_transactions()
    assert [(row.iso_date, row.description, row.category, row.amount) for row in hidden] == [
        ("2026-11-04", "NETFLIX.COM", "Subscriptions", "$16.99"),
        ("2026-10-03", "WOOLWORTHS 1234 SYDNEY", "Groceries", "$40.00"),
    ]


@pytest.mark.skip(reason=PENDING)
def test_f06_show_hidden_with_none_hidden(site: Site, builders: Builders) -> None:
    """PRD 004: with none hidden the view says `No hidden transactions`."""
    site.start()
    builders.import_rows([("2026-11-04", "NETFLIX.COM", "16.99")])

    assert site.hidden_transactions() == []
    assert "No hidden transactions" in site.visible_text("/transactions/hidden")


@pytest.mark.skip(reason=PENDING)
def test_f06_categories_and_renames_apply_to_hidden_transactions(
    site: Site, builders: Builders
) -> None:
    """PRD 004: a learned rule and a merchant rename that change past transactions change hidden
    ones too, so an unhidden transaction is up to date."""
    site.start()
    builders.import_rows(
        [
            ("2026-11-02", "EXAMPLE BAKERY HILLTON", "4.50"),
            ("2026-11-09", "EXAMPLE BAKERY HILLTON", "6.20"),
        ]
    )
    first, second = site.transactions("2026-11")
    site.hide_from_drawer(first)
    site.edit_transaction(
        second, category="Eating Out & Takeaway", merchant="Corner Bakery", rename_all=True
    )
    [hidden] = site.hidden_transactions()

    site.unhide(hidden)

    rows = site.transactions("2026-11")
    assert [row.category for row in rows] == ["Eating Out & Takeaway"] * 2
    assert [row.merchant for row in rows] == ["Corner Bakery"] * 2
