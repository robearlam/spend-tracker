"""The shipped starter rules file: well formed, and free of names that must not be in the repo."""

import re
from pathlib import Path

import pytest

from spend_tracker.domain import starter_rules
from spend_tracker.domain.categories import DEFAULT_CATEGORIES
from spend_tracker.domain.starter_rules import load_starter_rules

ROOT = Path(__file__).resolve().parents[2]
DENYLIST = ROOT / ".hygiene-denylist"

# The PRD's named merchants (feature 4), by keyword.
PRD_MERCHANTS = {
    "NETFLIX",
    "SPOTIFY",
    "AMAZON",
    "UBER",
    "APPLE",
    "GOOGLE",
    "AIRBNB",
    "MCDONALD'S",
    "WOOLWORTHS",
    "COLES",
    "ALDI",
    "BUNNINGS",
    "AMPOL",
    "TELSTRA",
}


def _denied_terms() -> list[str]:
    if not DENYLIST.exists():
        return []
    terms = []
    for line in DENYLIST.read_text(encoding="utf-8").splitlines():
        text = line.strip()
        if text and not text.startswith("#"):
            terms.append(text)
    return terms


def test_the_file_loads_with_a_useful_number_of_rules() -> None:
    assert len(load_starter_rules()) >= 60


def test_keys_and_keywords_are_unique() -> None:
    rules = load_starter_rules()
    assert len({rule.key for rule in rules}) == len(rules)
    assert len({rule.keyword for rule in rules}) == len(rules)


def test_keywords_are_upper_case_and_categories_are_known() -> None:
    known = {category.key for category in DEFAULT_CATEGORIES}
    for rule in load_starter_rules():
        assert rule.keyword == rule.keyword.upper()
        assert rule.category_key in known


def test_every_default_category_but_other_has_a_starter_rule() -> None:
    used = {rule.category_key for rule in load_starter_rules()}
    expected = {category.key for category in DEFAULT_CATEGORIES if category.key != "other"}
    assert used == expected


def test_the_prds_named_merchants_are_present() -> None:
    assert {rule.keyword for rule in load_starter_rules()} >= PRD_MERCHANTS


def test_no_keyword_contains_a_denied_term() -> None:
    for term in _denied_terms():
        pattern = re.compile(re.escape(term), re.IGNORECASE)
        for rule in load_starter_rules():
            assert not pattern.search(rule.keyword), rule.key


def test_a_bad_file_fails_at_load_time(monkeypatch: pytest.MonkeyPatch) -> None:
    class _Resource:
        def joinpath(self, *_: str) -> "_Resource":
            return self

        def read_text(self, encoding: str = "utf-8") -> str:
            return '[[rule]]\nkey = "a"\nkeyword = "lower"\ncategory = "groceries"\n'

    monkeypatch.setattr(starter_rules, "files", lambda _package: _Resource())
    load_starter_rules.cache_clear()
    try:
        with pytest.raises(ValueError, match="upper case"):
            load_starter_rules()
    finally:
        monkeypatch.undo()
        load_starter_rules.cache_clear()
