"""The mockups' fictional dataset seeds through the product's own import, as a person would."""

from tests.support.builders import Builders
from tests.support.site import Site


def test_seeding_imports_the_earlier_statements_and_leaves_the_new_ones(
    site: Site, builders: Builders
) -> None:
    seeded = builders.seed_design_dataset()

    text = site.visible_text("/import")
    assert "Recent imports" in text
    assert "01/12/2026 1 16/10/2026 \u2013 15/11/2026 4" in text
    assert "01/12/2026 2 16/08/2026 \u2013 15/10/2026 8" in text
    assert [path.name for path in seeded.new_statements] == [
        "statement-2026-12.pdf",
        "statement-2027-01.pdf",
    ]
    assert seeded.scanned.name == "scanned-statement.pdf"


def test_the_new_statements_read_the_way_the_mockups_show(site: Site, builders: Builders) -> None:
    seeded = builders.seed_design_dataset()

    preview = site.upload(*seeded.new_statements)

    december = [row for row in preview.to_import if row.iso_date.startswith("2026-12")]
    assert [row.kind for row in december].count("Repayment") == 1
    assert [row.kind for row in december].count("Refund") == 1
    assert sum(1 for row in december if row.description == "CORNER BAKERY") == 2
    assert preview.unreadable == ["18/11/2026 17/11/2026 0000 OVERSEAS TXN FEE amount unclear"]
    assert len(preview.to_import) == 10
    assert [(row.iso_date, row.description) for row in preview.duplicates] == [
        ("2026-11-02", "STREAMBOX.COM")
    ]
