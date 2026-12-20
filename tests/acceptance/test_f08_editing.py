"""PRD Feature 8: editing transactions and managing imports."""

from datetime import date
from pathlib import Path

import pytest

from tests.support import statements
from tests.support.builders import Builders
from tests.support.site import Site, TxRow

PENDING_EDIT = "pending: F8 editing transactions"
PENDING_IMPORTS = "pending: F8 import history"


def _wine_cellars(site: Site) -> TxRow:
    return site.transactions("2026-11", search="WINE CELLARS")[0]


@pytest.mark.skip(reason=PENDING_EDIT)
def test_f08_editing_date_and_amount_moves_spend_between_months(site: Site, tmp_path: Path) -> None:
    """PRD F8: edit a $55.35 purchase on 01/11/2026 to $45.35 on 30/10/2026."""
    site.start()
    site.confirm(site.upload(statements.layout_a(tmp_path, "november.pdf")))
    site.edit_transaction(_wine_cellars(site), date_=date(2026, 10, 30), amount="45.35")
    assert site.dashboard("2026-11").total == "$38.00"  # $93.35 - $55.35
    assert site.dashboard("2026-10").total == "$129.60"  # $84.25 + $45.35
    [edited] = site.transactions("2026-10", search="WINE CELLARS")
    assert edited.edited
    assert "01/11/2026" in edited.original
    assert "$55.35" in edited.original


@pytest.mark.skip(reason=PENDING_EDIT)
def test_f08_reimport_after_editing_finds_duplicates_and_keeps_edits(
    site: Site, tmp_path: Path
) -> None:
    """PRD F8: after that edit, re-import the same statement -> `0 to import`, edits kept."""
    site.start()
    path = statements.layout_a(tmp_path, "november.pdf")
    site.confirm(site.upload(path))
    site.edit_transaction(_wine_cellars(site), date_=date(2026, 10, 30), amount="45.35")
    again = site.upload(path)
    assert "0 to import" in again.text
    assert len(again.duplicates) == 7
    [kept] = site.transactions("2026-10", search="WINE CELLARS")
    assert kept.edited
    assert kept.amount == "$45.35"


@pytest.mark.skip(reason=PENDING_EDIT)
def test_f08_renaming_a_merchant_renames_past_and_future_transactions(
    site: Site, tmp_path: Path, builders: Builders
) -> None:
    """PRD F8: rename `EXAMPLE PROVIDORE` to `Hilltop Deli`, Yes -> past, top merchants, future."""
    site.start()
    site.confirm(site.upload(statements.layout_a(tmp_path, "november.pdf")))
    [first, _second] = site.transactions("2026-11", search="PROVIDORE")
    question = site.rename_merchant_prompt(first, "Hilltop Deli")
    assert "Rename all 2 transactions from EXAMPLE PROVIDORE" in question
    assert 'and future ones, to "Hilltop Deli"?' in question
    site.edit_transaction(first, merchant="Hilltop Deli", rename_all=True)
    assert {row.merchant for row in site.transactions("2026-11", search="PROVIDORE")} == {
        "Hilltop Deli"
    }
    assert "Hilltop Deli" in site.dashboard("2026-11").top_merchants
    builders.import_rows([("2026-12-04", "SQ *EXAMPLE PROVIDORE HILLTON", "21.00")])
    [december] = site.transactions("2026-12")
    assert december.merchant == "Hilltop Deli"


@pytest.mark.skip(reason=PENDING_EDIT)
def test_f08_just_this_transaction_renames_only_one(
    site: Site, tmp_path: Path, builders: Builders
) -> None:
    """PRD F8: merchant rename answered `Just this transaction` -> only that one changes."""
    site.start()
    site.confirm(site.upload(statements.layout_a(tmp_path, "november.pdf")))
    [first, _second] = site.transactions("2026-11", search="PROVIDORE")
    site.edit_transaction(first, merchant="Hilltop Deli", rename_all=False)
    merchants = [row.merchant for row in site.transactions("2026-11", search="PROVIDORE")]
    assert sorted(merchants) == ["EXAMPLE PROVIDORE", "Hilltop Deli"]
    builders.import_rows([("2026-12-04", "SQ *EXAMPLE PROVIDORE HILLTON", "21.00")])
    assert [row.merchant for row in site.transactions("2026-12")] == ["EXAMPLE PROVIDORE"]


@pytest.mark.skip(reason=PENDING_EDIT)
def test_f08_deleting_a_transaction_removes_it_from_totals(site: Site, tmp_path: Path) -> None:
    """PRD F8: delete one transaction -> gone from the transactions list and monthly totals."""
    site.start()
    site.confirm(site.upload(statements.layout_a(tmp_path, "november.pdf")))
    site.delete_transaction(_wine_cellars(site))
    assert site.transactions("2026-11", search="WINE CELLARS") == []
    assert site.dashboard("2026-11").total == "$38.00"


@pytest.mark.skip(reason=PENDING_IMPORTS)
def test_f08_deleting_an_import_removes_its_transactions_but_keeps_rules(
    site: Site, tmp_path: Path
) -> None:
    """PRD F8: history shows `7 imported, 0 duplicates`; Delete this import -> transactions gone,
    learned rule kept, importing the same PDF again -> `7 to import`.

    The PRD's learned rule is JOES BARBERS; here it is taught from the statement's own wine
    cellar purchase, so the rule outlives the transactions it came from.
    """
    site.start()
    path = statements.layout_a(tmp_path, "november.pdf")
    site.confirm(site.upload(path))
    site.edit_transaction(_wine_cellars(site), category="Gifts & Charity")
    [record] = site.import_history()
    assert (record.imported, record.duplicates) == (7, 0)
    assert "november.pdf" in record.files
    site.delete_import(record)
    assert site.transactions() == []
    assert [(r.keyword, r.category) for r in site.rules() if r.source == "Yours"] == [
        ("EXAMPLE WINE CELLARS", "Gifts & Charity")
    ]
    assert "7 to import" in site.upload(path).text
