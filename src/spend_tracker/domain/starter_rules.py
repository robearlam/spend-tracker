"""The shipped starter rules: well-known brands mapped to a default category (PRD Feature 4).

They are data, not database rows: ``data/starter_rules.toml`` is reviewable in a pull request and
each rule has a stable ``key`` that user settings (turned off, or moved to another category after a
rename or delete) refer to.
"""

import tomllib
from dataclasses import dataclass
from functools import cache
from importlib.resources import files

from spend_tracker.domain.categories import DEFAULT_CATEGORIES


@dataclass(frozen=True, slots=True)
class StarterRule:
    key: str
    keyword: str  # upper case; matched as a whole word
    category_key: str  # a key from ``DEFAULT_CATEGORIES``


@cache
def load_starter_rules() -> tuple[StarterRule, ...]:
    """The rules in file order. Raises ``ValueError`` for a malformed file, so a bad edit fails
    the unit test rather than production."""
    resource = files("spend_tracker.domain").joinpath("data", "starter_rules.toml")
    document = tomllib.loads(resource.read_text(encoding="utf-8"))
    category_keys = {category.key for category in DEFAULT_CATEGORIES}
    rules: list[StarterRule] = []
    seen_keys: set[str] = set()
    for entry in document.get("rule", []):
        rule = StarterRule(
            key=str(entry["key"]),
            keyword=str(entry["keyword"]),
            category_key=str(entry["category"]),
        )
        if rule.key in seen_keys:
            raise ValueError(f"Duplicate starter rule key: {rule.key}")
        if not rule.keyword or rule.keyword != rule.keyword.upper():
            raise ValueError(f"Starter rule keyword must be upper case: {rule.key}")
        if rule.category_key not in category_keys:
            raise ValueError(f"Starter rule {rule.key} names an unknown category")
        seen_keys.add(rule.key)
        rules.append(rule)
    return tuple(rules)
