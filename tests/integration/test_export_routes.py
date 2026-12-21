"""The CSV export download and the Settings link to it, through the real app."""

import csv
import io
from datetime import date

import pytest

from spend_tracker.services.export import EXPORT_CHUNK_ROWS
from tests.support.builders import Builders, Row
from tests.support.html import elements_with_testid, link_href
from tests.support.site import Site

ROWS: list[Row] = [
    ("2026-11-01", "EXAMPLE WINE CELLARS", "55.35"),
    ("2026-11-03", "SQ *JOES BARBERS HILLTON", "18.00"),
    ("2026-11-05", "EXAMPLE ONLINE MARKETPLACE", "-15.00"),
    ("2026-11-10", "PAYMENT - THANK YOU", "-500.00"),
]
EXPORT = "/settings/export.csv"


@pytest.fixture
def seeded(site: Site, builders: Builders) -> Site:
    site.start()
    builders.import_rows(ROWS)
    return site


def _export(site: Site) -> tuple[list[str], list[dict[str, str]]]:
    response = site.client.get(EXPORT)
    assert response.status_code == 200
    reader = csv.reader(io.StringIO(response.content.decode("utf-8-sig")))
    header = next(reader)
    return header, [dict(zip(header, row, strict=True)) for row in reader]


def test_logged_out_visitors_are_sent_to_login(site: Site) -> None:
    site.create_account()
    response = site.get(EXPORT)
    assert (response.status_code, response.headers["location"]) == (303, "/login")


def test_export_headers_and_one_row_per_transaction(seeded: Site) -> None:
    response = seeded.client.get(EXPORT)
    assert response.status_code == 200
    assert response.headers["content-type"] == "text/csv; charset=utf-8"
    assert (
        response.headers["content-disposition"]
        == 'attachment; filename="spend-tracker-transactions.csv"'
    )
    assert response.content.startswith(b"\xef\xbb\xbf")
    header, rows = _export(seeded)
    assert header == [
        "ID",
        "Date",
        "Description",
        "Merchant",
        "Category",
        "Type",
        "Amount",
        "Display amount",
        "Note",
        "Edited",
        "Original date",
        "Original amount",
        "Original type",
        "Import ID",
    ]
    assert len(rows) == len(ROWS)
    assert [row["Date"] for row in rows] == sorted(row["Date"] for row in rows)


def test_export_exact_amounts_and_original_values(seeded: Site) -> None:
    wine = seeded.transactions(search="WINE CELLARS")[0]
    seeded.edit_transaction(wine, date_=date(2026, 10, 30), amount="45.35")

    _, rows = _export(seeded)

    edited = next(row for row in rows if row["Description"] == "EXAMPLE WINE CELLARS")
    assert edited["Amount"] == "45.35"
    assert edited["Original amount"] == "55.35"
    assert edited["Date"] == "2026-10-30"
    assert edited["Original date"] == "2026-11-01"
    assert edited["Edited"] == "yes"
    assert edited["Display amount"] == "$45.35"
    assert edited["Type"] == "Purchase"
    refund = next(row for row in rows if "MARKETPLACE" in row["Description"])
    assert (refund["Type"], refund["Amount"], refund["Display amount"]) == (
        "Refund",
        "15.00",
        "\u2212$15.00",
    )
    repayment = next(row for row in rows if row["Type"] == "Repayment")
    assert repayment["Amount"] == "500.00"
    untouched = next(row for row in rows if "JOES" in row["Description"])
    assert (untouched["Edited"], untouched["Note"]) == ("no", "")


def test_export_escapes_formula_cells(seeded: Site) -> None:
    row = seeded.transactions(search="JOES")[0]
    seeded.edit_transaction(row, note='=HYPERLINK("x")')

    _, rows = _export(seeded)

    joes = next(r for r in rows if "JOES" in r["Description"])
    assert joes["Note"] == '\'=HYPERLINK("x")'


def test_a_category_name_starting_with_a_plus_is_escaped(seeded: Site) -> None:
    seeded.add_category("Fun")
    seeded.rename_category("Fun", "+Fun")
    seeded.edit_transaction(seeded.transactions(search="JOES")[0], category="+Fun")

    _, rows = _export(seeded)

    joes = next(r for r in rows if "JOES" in r["Description"])
    assert joes["Category"] == "'+Fun"


def test_an_export_of_more_than_one_chunk_has_every_row_once_in_order(
    site: Site, builders: Builders
) -> None:
    site.start()
    count = EXPORT_CHUNK_ROWS + 20
    many: list[Row] = [
        (date(2026, 11, 1 + n % 28).isoformat(), f"EXAMPLE ITEM {n:04d}", "1.00")
        for n in range(count)
    ]
    builders.import_rows(many)

    response = site.client.get(EXPORT)
    lines = response.content.decode("utf-8-sig").splitlines()
    header, rows = _export(site)

    assert sum(1 for line in lines if line.startswith("ID,Date,Description")) == 1
    assert len(rows) == count
    descriptions = [row["Description"] for row in rows]
    assert sorted(descriptions) == [f"EXAMPLE ITEM {n:04d}" for n in range(count)]
    assert len(set(descriptions)) == count
    dates = [row["Date"] for row in rows]
    assert dates == sorted(dates)
    assert header[0] == "ID"


def test_settings_links_to_export(seeded: Site) -> None:
    html = seeded.client.get("/settings").text
    assert link_href(html, "Export all transactions as CSV") == EXPORT
    [link] = elements_with_testid(html, "export-csv")
    assert "disabled" not in link.attrs
    assert "aria-disabled" not in link.attrs
