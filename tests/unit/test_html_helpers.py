"""The page-reading helpers the acceptance driver relies on."""

import pytest

from tests.support.html import (
    elements_with_testid,
    form_value,
    form_with_field,
    money_text,
    visible_text,
)
from tests.support.site import read_preview


def test_form_with_field_picks_the_form_by_one_input_value() -> None:
    html = (
        '<form><input name="correction" value="swap_date">'
        '<input name="file_index" value="0"></form>'
        '<form><input name="correction" value="no_balance">'
        '<input name="file_index" value="1"></form>'
    )
    assert form_with_field(html, "correction", "no_balance") == {
        "correction": "no_balance",
        "file_index": "1",
    }
    with pytest.raises(AssertionError, match="No form with"):
        form_with_field(html, "correction", "other")


def test_form_value_reads_a_hidden_input() -> None:
    html = (
        '<form><input name="username" value="owner">'
        '<input type="hidden" name="csrf_token" value="abc.123"><input name="empty"></form>'
    )
    assert form_value(html, "csrf_token") == "abc.123"
    assert form_value(html, "empty") == ""


def test_form_value_fails_when_the_input_is_missing() -> None:
    with pytest.raises(AssertionError, match="No input named"):
        form_value("<form></form>", "csrf_token")


def test_money_text_uses_the_real_minus_sign() -> None:
    assert money_text("-$15.00") == "\u2212$15.00"
    assert money_text("$15.00") == "$15.00"


def test_visible_text_drops_scripts_styles_and_collapses_whitespace() -> None:
    html = (
        "<html><head><title>Hidden</title><style>p {}</style></head>"
        "<body><p>Total   <b>$93.35</b></p><script>var x = 1;</script><p>Done</p></body></html>"
    )
    assert visible_text(html) == "Total $93.35 Done"


ROW = (
    '<table><tr data-testid="tx-row"><td><time datetime="2026-11-01">01/11/2026</time></td>'
    '<td><span data-testid="description" class="font-mono">EXAMPLE  CAFE</span>'
    '<br><span data-testid="merchant">EXAMPLE CAFE</span></td>'
    '<td><span data-testid="kind">Refund</span></td>'
    '<td><span data-testid="category"><i class="dot"></i>Other</span></td>'
    '<td><span data-testid="amount">$5.50</span> <span>CR</span></td></tr>'
    '<tr data-testid="tx-row"><td><time datetime="2026-11-02">02/11/2026</time></td>'
    '<td><span data-testid="description">SECOND</span></td></tr></table>'
)


def test_elements_with_testid_reads_nested_test_ids_and_times() -> None:
    first, second = elements_with_testid(ROW, "tx-row")

    assert first.child_text("description") == "EXAMPLE CAFE"
    assert first.child_text("merchant") == "EXAMPLE CAFE"
    assert first.child_text("kind") == "Refund"
    assert first.child_text("category") == "Other"
    assert first.child_text("amount") == "$5.50"
    assert first.times == [("2026-11-01", "01/11/2026")]
    assert "CR" in first.text
    assert first.child_text("missing") == ""
    assert second.times == [("2026-11-02", "02/11/2026")]
    assert second.child_text("description") == "SECOND"
    assert second.child_text("amount") == ""  # a row never borrows its neighbour's cells


def test_elements_with_testid_keeps_attributes_and_page_order() -> None:
    html = '<details data-testid="file-section" open><b data-testid="file-name">a.pdf</b></details>'

    [section] = elements_with_testid(html, "file-section")

    assert "open" in section.attrs
    assert [e.text for e in elements_with_testid(html, "file-name")] == ["a.pdf"]
    assert elements_with_testid(html, "nothing") == []


def test_read_preview_turns_a_page_into_rows_notes_and_a_token() -> None:
    html = (
        ROW
        + '<li data-testid="date-column">Each line has one date</li>'
        + '<span data-testid="unreadable-line">03/11/2026 bad line</span>'
        + '<p data-testid="warning">Totals do not match</p>'
        + '<input type="hidden" name="preview_id" value="abc123">'
    )

    preview = read_preview(html)

    assert [(r.iso_date, r.date, r.kind, r.amount) for r in preview.to_import] == [
        ("2026-11-01", "01/11/2026", "Refund", "$5.50"),
        ("2026-11-02", "02/11/2026", "", ""),
    ]
    assert preview.unreadable == ["03/11/2026 bad line"]
    assert preview.warnings == ["Totals do not match"]
    assert preview.date_column == "Each line has one date"
    hidden_id = "abc123"
    assert preview.token == hidden_id
    assert "Each line has one date" in preview.text


def test_read_preview_of_a_page_without_a_preview_has_no_token() -> None:
    preview = read_preview("<p>Couldn't read any transactions from this PDF</p>")

    assert preview.token == ""
    assert preview.to_import == []
    assert "Couldn't read any transactions" in preview.text
