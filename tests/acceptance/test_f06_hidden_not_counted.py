"""PRD 004: a transaction hidden from the edit drawer isn't counted anywhere (ADR-011)."""

from pathlib import Path

import pytest

from tests.support import statements
from tests.support.builders import Builders, Row
from tests.support.site import Site, TxRow

PENDING = "pending: F6 hidden transactions are not counted"

WINE = "SQ *EXAMPLE WINE CELLARS BRIGHTVALE"


def _row(site: Site, description: str, month: str | None = None) -> TxRow:
    return next(row for row in site.transactions(month) if row.description == description)


def _import_layout_a(site: Site, directory: Path) -> Path:
    path = statements.layout_a(directory, "november.pdf")
    site.confirm(site.upload(path))
    return path


@pytest.mark.skip(reason=PENDING)
def test_f08_hide_from_the_edit_drawer_takes_it_off_the_list(
    site: Site, builders: Builders
) -> None:
    """PRD 004: open a `WOOLWORTHS 1234 SYDNEY` purchase, categorised automatically and never on
    Review, press Hide -> it leaves the transactions list."""
    site.start()
    builders.import_rows(
        [
            ("2026-11-03", "WOOLWORTHS 1234 SYDNEY", "50.00"),
            ("2026-11-04", "NETFLIX.COM", "16.99"),
        ]
    )
    assert site.review_count() == 0

    site.hide_from_drawer(_row(site, "WOOLWORTHS 1234 SYDNEY"))

    assert [row.description for row in site.transactions("2026-11")] == ["NETFLIX.COM"]


@pytest.mark.skip(reason=PENDING)
def test_f06_the_list_and_dashboard_leave_a_hidden_transaction_out(
    site: Site, tmp_path: Path
) -> None:
    """PRD 004: November 2026 has 6 transactions, hide one -> the list shows 5, and the summary's
    count and spend cover those 5; the dashboard goes from $93.35 to $38.00."""
    site.start()
    _import_layout_a(site, tmp_path)
    assert len(site.transactions("2026-11")) == 6
    assert site.dashboard("2026-11").total == "$93.35"

    site.hide_from_drawer(_row(site, WINE))

    assert len(site.transactions("2026-11")) == 5
    assert site.list_summary("2026-11") == "5 transactions · spend $38.00"
    dashboard = site.dashboard("2026-11")
    assert dashboard.total == "$38.00"
    assert not any("WINE CELLARS" in name for name in dashboard.top_merchants)


@pytest.mark.skip(reason=PENDING)
def test_f06_importing_again_lists_a_hidden_transaction_as_a_duplicate(
    site: Site, tmp_path: Path
) -> None:
    """PRD 004: hide the $55.35 purchase, import the same statement again -> `0 to import`,
    7 duplicates, and the purchase is still hidden."""
    site.start()
    path = _import_layout_a(site, tmp_path)
    site.hide_from_drawer(_row(site, WINE))

    again = site.upload(path)

    assert "0 to import" in again.text
    assert again.to_import == []
    assert len(again.duplicates) == 7
    assert WINE not in [row.description for row in site.transactions()]


@pytest.mark.skip(reason=PENDING)
def test_f06_the_dashboard_opens_on_the_latest_month_with_a_visible_transaction(
    site: Site, builders: Builders
) -> None:
    """PRD 004: hide the only transaction in the latest month -> the dashboard opens on the latest
    month that still has a visible transaction."""
    site.start()
    builders.import_rows(
        [
            ("2026-10-03", "WOOLWORTHS 1234 SYDNEY", "40.00"),
            ("2026-11-03", "WOOLWORTHS 1234 SYDNEY", "25.00"),
        ]
    )
    assert site.dashboard().total == "$25.00"
    [november] = site.transactions("2026-11")

    site.hide_from_drawer(november)

    dashboard = site.dashboard()
    assert dashboard.total == "$40.00"
    assert "October 2026" in dashboard.text


@pytest.mark.skip(reason=PENDING)
def test_f06_a_hidden_recurring_payment_leaves_insights(site: Site, builders: Builders) -> None:
    """PRD 004: `NETFLIX.COM` $16.99 monthly for 4 months, hide all 4 -> it is not in the
    subscriptions list on Insights."""
    site.start()
    months = ["2026-08", "2026-09", "2026-10", "2026-11"]
    builders.import_rows(
        [(f"{month}-05", "NETFLIX.COM", "16.99") for month in months]
        + [(f"{month}-08", "SPOTIFY", "13.99") for month in months]
    )
    assert "NETFLIX" in site.insights("2026-11").text.upper()

    for row in [row for row in site.transactions() if row.description == "NETFLIX.COM"]:
        site.hide_from_drawer(row)

    text = site.insights("2026-11").text.upper()
    assert "NETFLIX" not in text
    assert "SPOTIFY" in text


@pytest.mark.skip(reason=PENDING)
def test_f06_the_csv_export_leaves_a_hidden_transaction_out(site: Site, tmp_path: Path) -> None:
    """PRD 004: hide the $55.35 purchase, export the CSV -> that purchase is not in the file."""
    site.start()
    _import_layout_a(site, tmp_path)
    before = site.export_csv()
    assert WINE in before

    site.hide_from_drawer(_row(site, WINE))

    after = site.export_csv()
    assert WINE not in after
    assert "EXAMPLE CARAVAN PARK" in after
    assert after.splitlines()[0] == before.splitlines()[0]


@pytest.mark.skip(reason=PENDING)
def test_f06_a_hidden_transaction_stays_hidden_after_a_restart(site: Site, tmp_path: Path) -> None:
    """PRD 004: hide a transaction and restart the app -> it is still hidden, and its old edit
    address answers as if it did not exist."""
    site.start()
    _import_layout_a(site, tmp_path)
    wine = _row(site, WINE)
    site.hide_from_drawer(wine)

    restarted = site.restart()

    assert WINE not in [row.description for row in restarted.transactions()]
    assert restarted.get(f"/transactions/{wine.id}/edit").status_code == 404


@pytest.mark.skip(reason=PENDING)
def test_f06_a_hidden_transaction_stays_part_of_its_import(site: Site, tmp_path: Path) -> None:
    """PRD 004: the import's saved counts don't change, its done page leaves the hidden spend out,
    and deleting it deletes hidden transactions too and counts them in the question."""
    site.start()
    path = _import_layout_a(site, tmp_path)
    [record] = site.import_history()
    assert site.import_done_spend(record) == "$177.60"
    site.hide_from_drawer(_row(site, WINE))

    [after] = site.import_history()
    assert (after.imported, after.duplicates) == (7, 0)
    assert site.import_done_spend(after) == "$122.25"
    question = site.visible_text(f"/import/history/{after.id}/delete")
    assert "Delete this import and its 7 transactions?" in question

    site.delete_import(after)

    assert len(site.upload(path).to_import) == 7


@pytest.mark.skip(reason=PENDING)
def test_f05_later_checks_ignore_hidden_transactions(site: Site, builders: Builders) -> None:
    """PRD 004: hidden transactions are not in a later import's category median."""
    site.start()
    builders.import_rows(
        [(f"2026-{month:02d}-10", "WOOLWORTHS 1234 SYDNEY", "50.00") for month in range(1, 6)]
    )
    large: list[Row] = [
        (f"2026-05-{day:02d}", "WOOLWORTHS 1234 SYDNEY", "900.00") for day in range(11, 17)
    ]
    builders.import_rows(large)
    for row in [row for row in site.transactions() if row.amount == "$900.00"]:
        site.hide_from_drawer(row)

    builders.import_rows([("2026-06-10", "WOOLWORTHS 1234 SYDNEY", "210.00")])

    [item] = [item for item in site.review_items() if item.amount == "$210.00"]
    assert "3× your usual groceries spend" in " ".join(item.reasons).lower()  # noqa: RUF001


@pytest.mark.skip(reason=PENDING)
def test_f07_budgets_ignore_hidden_transactions(site: Site, builders: Builders) -> None:
    """PRD 004: hidden transactions are not in a budget's spending or in Suggest budgets."""
    site.start()
    builders.import_rows(
        [(f"2026-{month:02d}-10", "WOOLWORTHS 1234 SYDNEY", "700.00") for month in range(7, 11)]
        + [("2026-10-20", "WOOLWORTHS 1234 SYDNEY", "600.00")]
    )
    site.set_budget("Groceries", "1200")
    assert "$100 over budget" in site.insights("2026-10").text

    [extra] = [row for row in site.transactions("2026-10") if row.amount == "$600.00"]
    site.hide_from_drawer(extra)

    assert "over budget" not in site.insights("2026-10").text
    assert "over budget" not in site.dashboard("2026-10").text
    assert site.suggest_budgets("2026-10")["Groceries"] == "$630"
