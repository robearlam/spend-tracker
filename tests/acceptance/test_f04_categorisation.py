"""PRD Feature 4: categories, merchant names, starter and learned rules.

Review-list effects of teaching a merchant (the ``couldn't categorise`` flag) belong to Feature 5
and are covered in ``test_f05_anomalies.py``.
"""

import pytest

from tests.support.builders import Builders
from tests.support.site import Site

PENDING_RULES = "pending: F4 categorisation and rules"
PENDING_CATEGORIES = "pending: F4 managing categories"

DEFAULT_CATEGORIES = [
    "Groceries",
    "Eating Out & Takeaway",
    "Bills & Utilities",
    "Subscriptions",
    "Transport & Fuel",
    "Home & Maintenance",
    "Shopping",
    "Fun & Entertainment",
    "Health & Personal Care",
    "Travel & Holidays",
    "Gifts & Charity",
    "Fees & Interest",
    "Other",
]


@pytest.mark.skip(reason=PENDING_RULES)
def test_f04_starter_rule_categorises_a_known_merchant(site: Site, builders: Builders) -> None:
    """PRD F4: import `WOOLWORTHS 1234 SYDNEY, 54.20` -> merchant WOOLWORTHS, Groceries."""
    site.start()
    builders.import_rows([("2026-11-03", "WOOLWORTHS 1234 SYDNEY", "54.20")])
    [row] = site.transactions("2026-11")
    assert row.merchant == "WOOLWORTHS"
    assert row.category == "Groceries"


@pytest.mark.skip(reason=PENDING_RULES)
def test_f04_learned_rule_applies_next_month(site: Site, builders: Builders) -> None:
    """PRD F4: `SQ *JOES BARBERS HILLTON` -> Other; set Health & Personal Care -> learned rule;
    next month `SQ *JOES BARBERS NORTHTOWN` -> Health & Personal Care, no question asked."""
    site.start()
    builders.import_rows([("2026-10-12", "SQ *JOES BARBERS HILLTON", "18.00")])
    [row] = site.transactions("2026-10")
    assert (row.merchant, row.category) == ("JOES BARBERS", "Other")
    site.edit_transaction(row, category="Health & Personal Care")
    learned = [rule for rule in site.rules() if rule.source == "Yours"]
    assert [(rule.keyword, rule.category) for rule in learned] == [
        ("JOES BARBERS", "Health & Personal Care")
    ]
    builders.import_rows([("2026-11-09", "SQ *JOES BARBERS NORTHTOWN", "18.00")])
    [november] = site.transactions("2026-11")
    assert november.category == "Health & Personal Care"


@pytest.mark.skip(reason=PENDING_RULES)
def test_f04_teaching_one_merchant_categorises_the_rest_of_the_import(
    site: Site, builders: Builders
) -> None:
    """PRD F4: three `EXAMPLE BAKERY` transactions, categorise one -> the other two follow."""
    site.start()
    builders.import_rows(
        [
            ("2026-11-02", "EXAMPLE BAKERY HILLTON", "4.50"),
            ("2026-11-09", "EXAMPLE BAKERY HILLTON", "6.20"),
            ("2026-11-16", "EXAMPLE BAKERY HILLTON", "3.80"),
        ]
    )
    rows = site.transactions("2026-11")
    assert {row.category for row in rows} == {"Other"}
    site.edit_transaction(rows[0], category="Eating Out & Takeaway")
    assert {row.category for row in site.transactions("2026-11")} == {"Eating Out & Takeaway"}


@pytest.mark.skip(reason=PENDING_RULES)
def test_f04_just_this_once_creates_no_rule(site: Site, builders: Builders) -> None:
    """PRD F4: a BUNNINGS purchase set to Gifts & Charity with "Just this once" -> only that one."""
    site.start()
    builders.import_rows([("2026-11-02", "BUNNINGS 0123 NORTHTOWN", "25.00")])
    [row] = site.transactions("2026-11")
    assert row.category == "Home & Maintenance"
    site.edit_transaction(row, category="Gifts & Charity", just_this_once=True)
    assert [r.category for r in site.transactions("2026-11")] == ["Gifts & Charity"]
    assert not [rule for rule in site.rules() if rule.source == "Yours"]
    builders.import_rows([("2026-11-20", "BUNNINGS 0123 NORTHTOWN", "31.00")])
    categories = {r.iso_date: r.category for r in site.transactions("2026-11")}
    assert categories == {"2026-11-02": "Gifts & Charity", "2026-11-20": "Home & Maintenance"}


@pytest.mark.skip(reason=PENDING_RULES)
def test_f04_learned_rule_overrides_the_starter_rule(site: Site, builders: Builders) -> None:
    """PRD F4: a NETFLIX transaction set to Fun & Entertainment -> future Netflix follows."""
    site.start()
    builders.import_rows([("2026-10-05", "NETFLIX.COM", "16.99")])
    [row] = site.transactions("2026-10")
    assert row.category == "Subscriptions"
    site.edit_transaction(row, category="Fun & Entertainment")
    builders.import_rows([("2026-11-05", "NETFLIX.COM", "16.99")])
    assert [r.category for r in site.transactions("2026-11")] == ["Fun & Entertainment"]


@pytest.mark.skip(reason=PENDING_RULES)
def test_f04_learned_rules_survive_a_restart(site: Site, builders: Builders) -> None:
    """PRD F4: restart the app -> learned rules are still there and still applied."""
    site.start()
    builders.import_rows([("2026-10-12", "SQ *JOES BARBERS HILLTON", "18.00")])
    site.edit_transaction(site.transactions("2026-10")[0], category="Health & Personal Care")
    restarted = site.restart()
    assert [(r.keyword, r.category) for r in restarted.rules() if r.source == "Yours"] == [
        ("JOES BARBERS", "Health & Personal Care")
    ]
    restarted_builders = Builders(restarted, builders.directory)
    restarted_builders.import_rows([("2026-11-09", "SQ *JOES BARBERS NORTHTOWN", "18.00")])
    assert [r.category for r in restarted.transactions("2026-11")] == ["Health & Personal Care"]


@pytest.mark.skip(reason=PENDING_CATEGORIES)
def test_f04_fresh_install_lists_the_thirteen_default_categories(site: Site) -> None:
    """PRD F4: Fresh install -> Categories & Rules lists the 13 default categories."""
    site.start()
    assert site.categories() == DEFAULT_CATEGORIES


@pytest.mark.skip(reason=PENDING_CATEGORIES)
def test_f04_added_category_is_available_everywhere(site: Site, builders: Builders) -> None:
    """PRD F4: Add `Pets` -> in every picker, usable for transactions, with its own colour."""
    site.start()
    site.add_category("Pets")
    assert "Pets" in site.categories()
    assert "Pets" in site.category_options()
    assert site.category_colours()["Pets"]
    builders.import_rows([("2026-11-03", "EXAMPLE PET SUPPLIES", "32.00")])
    site.edit_transaction(site.transactions("2026-11")[0], category="Pets")
    assert [row.category for row in site.transactions("2026-11")] == ["Pets"]


@pytest.mark.skip(reason=PENDING_CATEGORIES)
def test_f04_category_names_are_unique_ignoring_case(site: Site) -> None:
    """PRD F4: Add `groceries` when `Groceries` exists -> `A category called ... already exists`."""
    site.start()
    message = site.add_category("groceries")
    assert 'A category called "Groceries" already exists' in message
    assert site.categories() == DEFAULT_CATEGORIES


@pytest.mark.skip(reason=PENDING_CATEGORIES)
def test_f04_renaming_a_category_renames_it_everywhere(site: Site, builders: Builders) -> None:
    """PRD F4: Rename `Eating Out & Takeaway` to `Dining` -> transactions, rules and past months."""
    site.start()
    builders.import_rows(
        [("2026-10-05", "EXAMPLE DINER", "30.00")], teach={"EXAMPLE DINER": "Eating Out & Takeaway"}
    )
    site.rename_category("Eating Out & Takeaway", "Dining")
    assert "Dining" in site.categories()
    assert "Eating Out & Takeaway" not in site.categories()
    assert [row.category for row in site.transactions("2026-10")] == ["Dining"]
    assert [r.category for r in site.rules() if r.source == "Yours"] == ["Dining"]
    assert site.dashboard("2026-10").by_category["Dining"] == "$30.00"


@pytest.mark.skip(reason=PENDING_CATEGORIES)
def test_f04_deleting_a_category_moves_its_transactions_and_rules(
    site: Site, builders: Builders
) -> None:
    """PRD F4: Delete `Gifts & Charity` (5 transactions, 1 learned rule) choosing Shopping."""
    site.start()
    builders.import_rows(
        [(f"2026-11-{day:02d}", "EXAMPLE GIFT SHOP", "20.00") for day in range(1, 6)],
        teach={"EXAMPLE GIFT SHOP": "Gifts & Charity"},
    )
    assert {row.category for row in site.transactions("2026-11")} == {"Gifts & Charity"}
    assert "Move 5 transactions" in site.delete_category_prompt("Gifts & Charity")
    site.delete_category("Gifts & Charity", move_to="Shopping")
    assert {row.category for row in site.transactions("2026-11")} == {"Shopping"}
    assert [r.category for r in site.rules() if r.source == "Yours"] == ["Shopping"]
    assert "Gifts & Charity" not in site.categories()
    assert "Gifts & Charity" not in site.category_options()


@pytest.mark.skip(reason=PENDING_CATEGORIES)
def test_f04_other_cannot_be_deleted_or_renamed(site: Site) -> None:
    """PRD F4: delete or rename `Other` -> buttons disabled with the reason."""
    site.start()
    controls = site.category_controls("Other")
    assert not controls.can_delete
    assert not controls.can_rename
    assert controls.reason == "Other is used for transactions that don't match a rule"
