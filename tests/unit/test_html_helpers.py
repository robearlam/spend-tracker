"""The page-reading helpers the acceptance driver relies on."""

import pytest

from tests.support.html import form_value, money_text, visible_text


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
