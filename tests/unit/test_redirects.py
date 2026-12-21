"""The shared ``next`` validator: only a URL inside the section on this site is followed."""

import pytest

from spend_tracker.web.redirects import same_site_path


@pytest.mark.parametrize(
    ("value", "section"),
    [
        ("/categories", "/categories"),
        ("/categories?q=a&page=2", "/categories"),
        ("/categories/rules/3/edit", "/categories"),
        ("/transactions", "/transactions"),
        ("/transactions?month=2026-11", "/transactions"),
    ],
)
def test_a_url_inside_the_section_is_kept(value: str, section: str) -> None:
    assert same_site_path(value, section) == value


@pytest.mark.parametrize(
    ("value", "section"),
    [
        ("//host", "/categories"),
        ("//host/categories", "/categories"),
        ("https://host/categories", "/categories"),
        ("\\\\host", "/categories"),
        ("/categories\\x", "/categories"),
        ("/categoriesfoo", "/categories"),
        ("/transactionsfoo", "/transactions"),
        ("/categories/../x", "/categories"),
        ("/categories/..", "/categories"),
        ("/categories\nSet-Cookie: a=b", "/categories"),
        ("/other", "/categories"),
        ("", "/categories"),
        (None, "/transactions"),
    ],
)
def test_anything_else_falls_back_to_the_section(value: str | None, section: str) -> None:
    assert same_site_path(value, section) == section
