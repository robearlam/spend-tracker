"""Shipped starter rules, picked by category so tests never spell a brand name out.

A few tests check how the app treats the starter rules that ship with it. They take the rule
from the shipped data instead of quoting a merchant, so the test source stays free of real names
and follows the data file if it changes.
"""

from spend_tracker.domain.starter_rules import StarterRule, load_starter_rules


def starter(category_key: str, index: int = 0) -> StarterRule:
    """The ``index``-th shipped starter rule of a category, in file order."""
    return [rule for rule in load_starter_rules() if rule.category_key == category_key][index]


def first_by_keyword() -> StarterRule:
    """The starter rule whose keyword sorts first, as the rules list shows it."""
    return min(load_starter_rules(), key=lambda rule: rule.keyword)
