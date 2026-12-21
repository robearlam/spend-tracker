"""The rules service against a real migrated SQLite database."""

from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy import select

from spend_tracker.db.models import Category, Flag, ImportBatch, StarterRuleSetting, Transaction
from spend_tracker.domain.categorisation import CategorisedBy, RuleKind
from spend_tracker.domain.errors import (
    DuplicateRuleError,
    RuleNotFoundError,
    RuleValueError,
    RuleValueTooLongError,
    UnknownCategoryError,
)
from spend_tracker.services import auth, rules
from spend_tracker.services.session import Session
from tests.fakes.clock import FakeClock
from tests.support.starter import first_by_keyword, starter

SUB = starter("subscriptions")  # a shipped starter rule, taken from the data
SUB2 = starter("subscriptions", 1)
FIRST = first_by_keyword()
SUB_MERCHANT = f"{SUB.keyword}.COM"


@pytest.fixture(autouse=True)
def account(db_session: Session) -> None:
    """Creating the account seeds the default categories."""
    auth.create_account(
        db_session,
        username="owner",
        password="correct-horse-1234",  # noqa: S106
        confirm_password="correct-horse-1234",  # noqa: S106
        currency="AUD",
        date_format="DD/MM/YYYY",
        date_format_set_by_user=False,
    )


@pytest.fixture
def batch_id(db_session: Session) -> int:
    batch = ImportBatch(
        created_at=datetime(2026, 12, 1, tzinfo=UTC),
        file_names=["a.pdf"],
        imported_count=0,
        duplicate_count=0,
    )
    db_session.add(batch)
    db_session.commit()
    return batch.id


def _category(session: Session, name: str) -> Category:
    return session.scalars(select(Category).where(Category.name == name)).one()


def _add(
    session: Session,
    batch: int,
    description: str,
    *,
    merchant: str,
    kind: str = "purchase",
    category: str = "Other",
    by: str = "none",
    reviewed: bool = False,
    day: date = date(2026, 11, 3),
) -> Transaction:
    transaction = Transaction(
        original_date=day,
        original_amount_minor=1000,
        original_description=description,
        original_type=kind,
        date=day,
        amount_minor=1000,
        type=kind,
        merchant=merchant,
        category_id=_category(session, category).id,
        note=None,
        edited=False,
        categorised_by=by,
        reviewed=reviewed,
        import_batch_id=batch,
    )
    session.add(transaction)
    session.flush()
    return transaction


def _learn(
    session: Session, clock: FakeClock, merchant: str, category: str, keyword: str = ""
) -> rules.LearnedResult:
    return rules.learn_rule(
        session,
        clock,
        merchant=merchant,
        keyword=keyword,
        category_id=_category(session, category).id,
    )


# -- the categoriser -----------------------------------------------------------------------------


def test_a_starter_rule_categorises_through_its_default_category(db_session: Session) -> None:
    assignment = rules.load_categoriser(db_session).assign(SUB_MERCHANT, SUB_MERCHANT, "purchase")
    assert (assignment.name, assignment.categorised_by) == ("Subscriptions", CategorisedBy.STARTER)


def test_no_rule_gives_other_and_none(db_session: Session) -> None:
    assignment = rules.load_categoriser(db_session).assign(
        "EXAMPLE CAFE", "EXAMPLE CAFE", "purchase"
    )
    assert (assignment.name, assignment.categorised_by) == ("Other", CategorisedBy.NONE)


def test_a_repayment_is_other_whatever_the_rules_say(db_session: Session) -> None:
    categoriser = rules.load_categoriser(db_session)
    assignment = categoriser.assign("ANNUAL FEE PAYMENT", "ANNUAL FEE PAYMENT", "repayment")
    assert (assignment.name, assignment.categorised_by) == ("Other", CategorisedBy.NONE)


def test_a_learned_rule_beats_the_starter_rule(
    db_session: Session, fake_clock: FakeClock, batch_id: int
) -> None:
    _learn(db_session, fake_clock, SUB_MERCHANT, "Fun & Entertainment")
    assignment = rules.load_categoriser(db_session).assign(SUB_MERCHANT, SUB_MERCHANT, "purchase")
    assert (assignment.name, assignment.categorised_by) == (
        "Fun & Entertainment",
        CategorisedBy.LEARNED,
    )


def test_a_starter_rule_that_is_turned_off_is_skipped(db_session: Session) -> None:
    db_session.add(StarterRuleSetting(rule_key=SUB.key, enabled=False, category_id=None))
    db_session.flush()
    assignment = rules.load_categoriser(db_session).assign(SUB_MERCHANT, SUB_MERCHANT, "purchase")
    assert assignment.categorised_by == CategorisedBy.NONE


def test_a_starter_override_moves_the_rule_to_that_category(db_session: Session) -> None:
    shopping = _category(db_session, "Shopping")
    db_session.add(StarterRuleSetting(rule_key=SUB.key, enabled=True, category_id=shopping.id))
    db_session.flush()
    assignment = rules.load_categoriser(db_session).assign(SUB_MERCHANT, SUB_MERCHANT, "purchase")
    assert assignment.name == "Shopping"


def test_a_starter_rule_whose_category_is_gone_is_inactive(db_session: Session) -> None:
    subscriptions = _category(db_session, "Subscriptions")
    subscriptions.name_key = "renamed"
    db_session.flush()
    assignment = rules.load_categoriser(db_session).assign(SUB_MERCHANT, SUB_MERCHANT, "purchase")
    assert assignment.categorised_by == CategorisedBy.NONE


# -- learning ------------------------------------------------------------------------------------


def test_a_blank_keyword_or_the_merchant_itself_makes_a_merchant_rule(
    db_session: Session, fake_clock: FakeClock
) -> None:
    blank = _learn(db_session, fake_clock, "JOES BARBERS", "Shopping", "  ")
    same = _learn(db_session, fake_clock, "joes  barbers", "Gifts & Charity", "Joes Barbers")
    assert (blank.kind, blank.value) == (RuleKind.MERCHANT, "JOES BARBERS")
    assert (same.kind, same.value, same.created) == (RuleKind.MERCHANT, "JOES BARBERS", False)
    assert same.id == blank.id


def test_a_different_keyword_makes_a_keyword_rule(
    db_session: Session, fake_clock: FakeClock
) -> None:
    learned = _learn(db_session, fake_clock, "JOES BARBERS HILLTON", "Shopping", " joes ")
    assert (learned.kind, learned.value, learned.created) == (RuleKind.KEYWORD, "JOES", True)


def test_teaching_again_changes_the_category_and_keeps_the_created_date(
    db_session: Session, fake_clock: FakeClock
) -> None:
    first = _learn(db_session, fake_clock, "JOES BARBERS", "Shopping")
    created = rules.list_rules(db_session, search="", source="yours", page=1).rows[0].created_on
    fake_clock.advance(timedelta(days=3))
    again = _learn(db_session, fake_clock, "JOES BARBERS", "Health & Personal Care")
    [row] = rules.list_rules(db_session, search="", source="yours", page=1).rows
    assert again.id == first.id
    assert (row.category_name, row.created_on) == ("Health & Personal Care", created)


# -- re-categorising -----------------------------------------------------------------------------


def _move(
    session: Session, *, kind: RuleKind, value: str, category: str, exclude: int | None
) -> int:
    return rules.recategorise_matching(
        session,
        kind=kind,
        value=value,
        category_id=_category(session, category).id,
        exclude_id=exclude,
    )


def test_a_merchant_rule_moves_the_merchants_other_transactions(
    db_session: Session, batch_id: int
) -> None:
    edited = _add(db_session, batch_id, "EXAMPLE BAKERY HILLTON", merchant="EXAMPLE BAKERY HILLTON")
    sibling = _add(
        db_session, batch_id, "EXAMPLE BAKERY HILLTON", merchant="EXAMPLE BAKERY HILLTON"
    )
    other_shop = _add(db_session, batch_id, "EXAMPLE SHOP", merchant="EXAMPLE SHOP")

    moved = _move(
        db_session,
        kind=RuleKind.MERCHANT,
        value="EXAMPLE BAKERY HILLTON",
        category="Groceries",
        exclude=edited.id,
    )

    db_session.refresh(sibling)
    db_session.refresh(edited)
    db_session.refresh(other_shop)
    assert moved == 1
    assert (sibling.category_id, sibling.categorised_by) == (
        _category(db_session, "Groceries").id,
        "learned",
    )
    assert edited.category_id == _category(db_session, "Other").id  # the edited id is excluded
    assert other_shop.category_id == _category(db_session, "Other").id


def test_a_keyword_rule_moves_transactions_whose_description_contains_it(
    db_session: Session, batch_id: int
) -> None:
    near = _add(
        db_session, batch_id, "SQ *JOES BARBERS NORTHTOWN", merchant="JOES BARBERS NORTHTOWN"
    )
    far = _add(db_session, batch_id, "SQ *JANES SALON", merchant="JANES SALON")
    moved = _move(
        db_session, kind=RuleKind.KEYWORD, value="joes barbers", category="Shopping", exclude=None
    )
    db_session.refresh(near)
    db_session.refresh(far)
    assert moved == 1
    assert near.category_id == _category(db_session, "Shopping").id
    assert far.category_id == _category(db_session, "Other").id


def test_a_keyword_with_like_wildcards_matches_only_itself(
    db_session: Session, batch_id: int
) -> None:
    percent = _add(db_session, batch_id, "SALE 50% OFF", merchant="SALE")
    plain = _add(db_session, batch_id, "SALE 500 OFF", merchant="SALE 500")
    moved = _move(db_session, kind=RuleKind.KEYWORD, value="50%", category="Shopping", exclude=None)
    db_session.refresh(percent)
    db_session.refresh(plain)
    assert moved == 1
    assert percent.category_id == _category(db_session, "Shopping").id
    assert plain.category_id == _category(db_session, "Other").id


def test_a_hand_categorised_transaction_is_not_moved(db_session: Session, batch_id: int) -> None:
    by_hand = _add(
        db_session,
        batch_id,
        "EXAMPLE SHOP",
        merchant="EXAMPLE SHOP",
        category="Gifts & Charity",
        by="user",
    )
    moved = _move(
        db_session, kind=RuleKind.MERCHANT, value="EXAMPLE SHOP", category="Shopping", exclude=None
    )
    db_session.refresh(by_hand)
    assert moved == 0
    assert by_hand.category_id == _category(db_session, "Gifts & Charity").id


def test_reviewed_rows_move_only_when_they_are_in_other(db_session: Session, batch_id: int) -> None:
    reviewed_elsewhere = _add(
        db_session,
        batch_id,
        "EXAMPLE SHOP",
        merchant="EXAMPLE SHOP",
        category="Gifts & Charity",
        by="starter",
        reviewed=True,
    )
    reviewed_other = _add(
        db_session, batch_id, "EXAMPLE SHOP", merchant="EXAMPLE SHOP", reviewed=True
    )
    unreviewed_elsewhere = _add(
        db_session,
        batch_id,
        "EXAMPLE SHOP",
        merchant="EXAMPLE SHOP",
        category="Gifts & Charity",
        by="starter",
    )
    moved = _move(
        db_session, kind=RuleKind.MERCHANT, value="EXAMPLE SHOP", category="Shopping", exclude=None
    )
    for item in (reviewed_elsewhere, reviewed_other, unreviewed_elsewhere):
        db_session.refresh(item)
    shopping = _category(db_session, "Shopping").id
    assert moved == 2
    assert reviewed_elsewhere.category_id == _category(db_session, "Gifts & Charity").id
    assert (reviewed_other.category_id, unreviewed_elsewhere.category_id) == (shopping, shopping)


def test_a_repayment_is_not_moved(db_session: Session, batch_id: int) -> None:
    repayment = _add(
        db_session, batch_id, "EXAMPLE SHOP", merchant="EXAMPLE SHOP", kind="repayment"
    )
    moved = _move(
        db_session, kind=RuleKind.MERCHANT, value="EXAMPLE SHOP", category="Shopping", exclude=None
    )
    db_session.refresh(repayment)
    assert moved == 0
    assert repayment.category_id == _category(db_session, "Other").id


def test_a_hand_categorised_row_stays_when_a_rule_for_its_merchant_is_learned_later(
    db_session: Session, fake_clock: FakeClock, batch_id: int
) -> None:
    mine = _add(
        db_session,
        batch_id,
        SUB_MERCHANT,
        merchant=SUB_MERCHANT,
        category="Gifts & Charity",
        by="user",
    )
    _learn(db_session, fake_clock, SUB_MERCHANT, "Fun & Entertainment")
    moved = _move(
        db_session,
        kind=RuleKind.MERCHANT,
        value=SUB_MERCHANT,
        category="Fun & Entertainment",
        exclude=None,
    )
    db_session.refresh(mine)
    assert moved == 0
    assert mine.category_id == _category(db_session, "Gifts & Charity").id


# -- listing -------------------------------------------------------------------------------------


def test_the_list_shows_learned_rules_first_newest_first_then_starters_by_keyword(
    db_session: Session, fake_clock: FakeClock
) -> None:
    _learn(db_session, fake_clock, "OLD SHOP", "Shopping")
    fake_clock.advance(timedelta(days=1))
    _learn(db_session, fake_clock, "NEW SHOP", "Groceries")

    listing = rules.list_rules(db_session, search="", source="all", page=1)

    assert [(r.source, r.keyword) for r in listing.rows[:3]] == [
        ("yours", "NEW SHOP"),
        ("yours", "OLD SHOP"),
        ("starter", FIRST.keyword),
    ]
    assert [r.newest for r in listing.rows[:3]] == [True, False, False]
    assert listing.rows[0].created_on == fake_clock.today()
    assert len(listing.rows) == 10


def test_the_source_filter_and_the_search_narrow_the_list(
    db_session: Session, fake_clock: FakeClock
) -> None:
    _learn(db_session, fake_clock, SUB_MERCHANT, "Fun & Entertainment")
    yours = rules.list_rules(db_session, search="", source="yours", page=1)
    assert [r.keyword for r in yours.rows] == [SUB_MERCHANT]
    starter = rules.list_rules(db_session, search=SUB.keyword.lower(), source="starter", page=1)
    assert [(r.source, r.keyword) for r in starter.rows] == [("starter", SUB.keyword)]
    both = rules.list_rules(db_session, search=f" {SUB.keyword.title()} ", source="all", page=1)
    assert [r.source for r in both.rows] == ["yours", "starter"]
    assert both.search == SUB.keyword.title()
    nothing = rules.list_rules(db_session, search="zzzzzz", source="all", page=1)
    assert nothing.rows == []
    assert nothing.pagination.total == 0


def test_an_unknown_source_means_all_and_the_page_is_clamped(db_session: Session) -> None:
    listing = rules.list_rules(db_session, search="", source="banana", page=999)
    assert listing.source == "all"
    pagination = listing.pagination
    assert pagination.page == pagination.page_count
    assert listing.rows
    assert pagination.last == pagination.total


def test_matches_count_the_transactions_a_rule_fits(
    db_session: Session, fake_clock: FakeClock, batch_id: int
) -> None:
    _add(db_session, batch_id, SUB_MERCHANT, merchant=SUB_MERCHANT)
    _add(db_session, batch_id, SUB_MERCHANT, merchant=SUB_MERCHANT)
    pine = f"PINE{SUB2.keyword} CAFE"
    payment = f"{SUB.keyword} PAYMENT"
    _add(db_session, batch_id, pine, merchant=pine)
    _add(db_session, batch_id, payment, merchant=payment, kind="repayment")
    _learn(db_session, fake_clock, SUB_MERCHANT, "Fun & Entertainment")

    listing = rules.list_rules(db_session, search="", source="all", page=1)
    counts = {(r.source, r.keyword): r.matches for r in listing.rows}
    other = rules.list_rules(db_session, search=SUB2.keyword.lower(), source="starter", page=1)

    assert counts[("yours", SUB_MERCHANT)] == 2
    assert other.rows[0].keyword == SUB2.keyword
    assert other.rows[0].matches == 0  # whole word: PINE<keyword> is not <keyword>
    own = rules.list_rules(db_session, search=SUB.keyword.lower(), source="starter", page=1)
    assert own.rows[0].matches == 2


def test_a_disabled_starter_rule_is_listed_as_off(db_session: Session) -> None:
    db_session.add(StarterRuleSetting(rule_key=SUB.key, enabled=False, category_id=None))
    db_session.flush()
    [row] = rules.list_rules(db_session, search=SUB.keyword.lower(), source="starter", page=1).rows
    assert row.enabled is False


def test_listed_rules_carry_their_ids_and_keys(db_session: Session, fake_clock: FakeClock) -> None:
    learned = _learn(db_session, fake_clock, "NEW SHOP", "Groceries")
    rows = rules.list_rules(db_session, search="", source="all", page=1).rows
    assert (rows[0].rule_id, rows[0].starter_key) == (learned.id, None)
    assert (rows[1].rule_id, rows[1].starter_key) == (None, FIRST.key)


# -- editing a learned rule ----------------------------------------------------------------------


def _shop_rule(session: Session, clock: FakeClock) -> int:
    return _learn(session, clock, "EXAMPLE SHOP", "Shopping").id


def _states(session: Session, *items: Transaction) -> list[tuple[int, str]]:
    for item in items:
        session.refresh(item)
    return [(item.category_id, item.categorised_by) for item in items]


def test_an_edit_that_changes_nothing_is_not_a_change(
    db_session: Session, fake_clock: FakeClock
) -> None:
    rule_id = _shop_rule(db_session, fake_clock)
    shopping = _category(db_session, "Shopping").id
    preview = rules.preview_rule_edit(
        db_session, rule_id, category_id=shopping, keyword=" example   shop "
    )
    assert (preview.changed, preview.past_matches) == (False, 0)
    assert (
        rules.save_rule_edit(
            db_session, rule_id, category_id=shopping, keyword="EXAMPLE SHOP", recategorise=True
        )
        == 0
    )


def test_the_preview_count_is_what_yes_moves(
    db_session: Session, fake_clock: FakeClock, batch_id: int
) -> None:
    rule_id = _shop_rule(db_session, fake_clock)
    first = _add(db_session, batch_id, "EXAMPLE SHOP", merchant="EXAMPLE SHOP")
    second = _add(db_session, batch_id, "EXAMPLE SHOP", merchant="EXAMPLE SHOP", by="starter")
    mine = _add(db_session, batch_id, "EXAMPLE SHOP", merchant="EXAMPLE SHOP", by="user")
    reviewed = _add(
        db_session,
        batch_id,
        "EXAMPLE SHOP",
        merchant="EXAMPLE SHOP",
        category="Gifts & Charity",
        by="starter",
        reviewed=True,
    )
    repayment = _add(
        db_session, batch_id, "EXAMPLE SHOP", merchant="EXAMPLE SHOP", kind="repayment"
    )
    gifts = _category(db_session, "Gifts & Charity").id

    preview = rules.preview_rule_edit(
        db_session, rule_id, category_id=gifts, keyword="EXAMPLE SHOP"
    )
    assert (preview.changed, preview.past_matches) == (True, 2)
    other = _category(db_session, "Other").id
    # Asking changes nothing.
    assert _states(db_session, first, second) == [(other, "none"), (other, "starter")]

    moved = rules.save_rule_edit(
        db_session, rule_id, category_id=gifts, keyword="EXAMPLE SHOP", recategorise=True
    )

    assert moved == preview.past_matches
    assert _states(db_session, first, second) == [(gifts, "learned"), (gifts, "learned")]
    # Hand-categorised and repayment rows are never moved.
    assert _states(db_session, mine, repayment) == [(other, "user"), (other, "none")]
    assert reviewed.category_id == gifts  # reviewed and categorised: left where it was


def test_no_saves_the_rule_and_moves_no_transaction(
    db_session: Session, fake_clock: FakeClock, batch_id: int
) -> None:
    rule_id = _shop_rule(db_session, fake_clock)
    row = _add(db_session, batch_id, "EXAMPLE SHOP", merchant="EXAMPLE SHOP")
    gifts = _category(db_session, "Gifts & Charity").id

    moved = rules.save_rule_edit(
        db_session, rule_id, category_id=gifts, keyword="EXAMPLE SHOP", recategorise=False
    )

    db_session.refresh(row)
    assert moved == 0
    assert row.category_id == _category(db_session, "Other").id
    assert rules.get_learned(db_session, rule_id).category_id == gifts


def test_a_changed_keyword_becomes_a_normalised_keyword_rule(
    db_session: Session, fake_clock: FakeClock, batch_id: int
) -> None:
    rule_id = _shop_rule(db_session, fake_clock)
    near = _add(db_session, batch_id, "THE EXAMPLE SHOPPERS HUB", merchant="HUB")
    shopping = _category(db_session, "Shopping").id

    preview = rules.preview_rule_edit(
        db_session, rule_id, category_id=shopping, keyword=" example  shoppers "
    )
    assert (preview.kind, preview.value, preview.past_matches) == (
        RuleKind.KEYWORD,
        "EXAMPLE SHOPPERS",
        1,
    )
    rules.save_rule_edit(
        db_session, rule_id, category_id=shopping, keyword=" example  shoppers ", recategorise=True
    )
    detail = rules.get_learned(db_session, rule_id)
    assert (detail.kind, detail.value) == (RuleKind.KEYWORD, "EXAMPLE SHOPPERS")
    assert _states(db_session, near) == [(shopping, "learned")]


def test_an_unchanged_keyword_keeps_its_kind(db_session: Session, fake_clock: FakeClock) -> None:
    rule_id = _shop_rule(db_session, fake_clock)
    preview = rules.preview_rule_edit(
        db_session,
        rule_id,
        category_id=_category(db_session, "Gifts & Charity").id,
        keyword="Example Shop",
    )
    assert preview.kind == RuleKind.MERCHANT


def test_an_empty_keyword_is_refused(db_session: Session, fake_clock: FakeClock) -> None:
    rule_id = _shop_rule(db_session, fake_clock)
    with pytest.raises(RuleValueError) as error:
        rules.preview_rule_edit(
            db_session, rule_id, category_id=_category(db_session, "Shopping").id, keyword="   "
        )
    assert error.value.message == "Enter a merchant name or keyword"


def test_a_keyword_that_collides_with_another_rule_is_refused(
    db_session: Session, fake_clock: FakeClock
) -> None:
    rule_id = _shop_rule(db_session, fake_clock)
    _learn(db_session, fake_clock, "JOES BARBERS", "Health & Personal Care", "JOES")
    shopping = _category(db_session, "Shopping").id
    with pytest.raises(DuplicateRuleError) as error:
        rules.save_rule_edit(
            db_session, rule_id, category_id=shopping, keyword="joes", recategorise=True
        )
    assert error.value.message == 'A rule for "JOES" already exists'
    assert rules.get_learned(db_session, rule_id).value == "EXAMPLE SHOP"


def test_an_edit_to_an_unknown_category_or_rule_is_refused(
    db_session: Session, fake_clock: FakeClock
) -> None:
    rule_id = _shop_rule(db_session, fake_clock)
    with pytest.raises(UnknownCategoryError):
        rules.preview_rule_edit(db_session, rule_id, category_id=9999, keyword="X")
    with pytest.raises(RuleNotFoundError):
        rules.get_learned(db_session, 9999)
    with pytest.raises(RuleNotFoundError):
        rules.delete_learned_rule(db_session, 9999)


def test_deleting_a_learned_rule_keeps_the_categories_it_gave(
    db_session: Session, fake_clock: FakeClock, batch_id: int
) -> None:
    rule_id = _shop_rule(db_session, fake_clock)
    row = _add(
        db_session,
        batch_id,
        "EXAMPLE SHOP",
        merchant="EXAMPLE SHOP",
        category="Shopping",
        by="learned",
    )
    rules.delete_learned_rule(db_session, rule_id)
    db_session.refresh(row)
    assert row.category_id == _category(db_session, "Shopping").id
    assert not [r for r in rules.list_rules(db_session, search="", source="yours", page=1).rows]


# -- starter rules -------------------------------------------------------------------------------


def test_a_starter_rule_can_be_turned_off_and_on_again(db_session: Session) -> None:
    rules.set_starter_enabled(db_session, SUB.key, False)
    off = rules.load_categoriser(db_session).assign(SUB_MERCHANT, SUB_MERCHANT, "purchase")
    assert off.categorised_by == CategorisedBy.NONE
    [row] = rules.list_rules(db_session, search=SUB.keyword.lower(), source="starter", page=1).rows
    assert row.enabled is False
    rules.set_starter_enabled(db_session, SUB.key, True)
    on = rules.load_categoriser(db_session).assign(SUB_MERCHANT, SUB_MERCHANT, "purchase")
    assert on.categorised_by == CategorisedBy.STARTER


def test_toggling_a_starter_rule_keeps_its_pinned_category(db_session: Session) -> None:
    shopping = _category(db_session, "Shopping")
    rules.pin_starter_rules(db_session, _category(db_session, "Subscriptions").id, shopping.id)
    rules.set_starter_enabled(db_session, SUB.key, False)
    rules.set_starter_enabled(db_session, SUB.key, True)
    assert rules.load_categoriser(db_session).assign(
        SUB_MERCHANT, SUB_MERCHANT, "purchase"
    ).name == ("Shopping")


def test_an_unknown_starter_key_is_refused(db_session: Session) -> None:
    with pytest.raises(RuleNotFoundError):
        rules.set_starter_enabled(db_session, "no-such-rule", False)


# -- re-categorising follows the categoriser ------------------------------------------------------


def test_a_shorter_keyword_leaves_rows_a_longer_learned_keyword_owns(
    db_session: Session, fake_clock: FakeClock, batch_id: int
) -> None:
    _learn(db_session, fake_clock, "X", "Groceries", keyword="EXAMPLE BAKERY")
    owned = _add(db_session, batch_id, "EXAMPLE BAKERY HILLTON", merchant="EXAMPLE BAKERY HILLTON")
    free = _add(db_session, batch_id, "EXAMPLE SHOP", merchant="EXAMPLE SHOP")

    moved = _move(
        db_session, kind=RuleKind.KEYWORD, value="EXAMPLE", category="Shopping", exclude=None
    )

    other, shopping = _category(db_session, "Other").id, _category(db_session, "Shopping").id
    assert moved == 1
    assert _states(db_session, owned, free) == [(other, "none"), (shopping, "learned")]


def test_a_learned_keyword_beats_a_longer_starter_keyword(
    db_session: Session, fake_clock: FakeClock, batch_id: int
) -> None:
    row = _add(db_session, batch_id, SUB_MERCHANT, merchant=SUB_MERCHANT, category="Subscriptions")
    moved = _move(
        db_session, kind=RuleKind.KEYWORD, value=SUB.keyword[:3], category="Shopping", exclude=None
    )
    assert moved == 1
    assert _states(db_session, row) == [(_category(db_session, "Shopping").id, "learned")]


def test_a_longer_new_keyword_takes_rows_from_a_shorter_rule(
    db_session: Session, fake_clock: FakeClock, batch_id: int
) -> None:
    _learn(db_session, fake_clock, "X", "Groceries", keyword="EXAMPLE")
    row = _add(
        db_session,
        batch_id,
        "EXAMPLE BAKERY HILLTON",
        merchant="EXAMPLE BAKERY HILLTON",
        category="Groceries",
        by="learned",
    )
    moved = _move(
        db_session, kind=RuleKind.KEYWORD, value="EXAMPLE BAKERY", category="Shopping", exclude=None
    )
    assert moved == 1
    assert _states(db_session, row) == [(_category(db_session, "Shopping").id, "learned")]


def test_a_merchant_rule_wins_a_tie_with_a_keyword_rule_of_equal_length(
    db_session: Session, fake_clock: FakeClock, batch_id: int
) -> None:
    _learn(db_session, fake_clock, "X", "Groceries", keyword="EXAMPLE CAFE")
    row = _add(db_session, batch_id, "EXAMPLE CAFE", merchant="EXAMPLE CAFE")
    moved = _move(
        db_session, kind=RuleKind.MERCHANT, value="EXAMPLE CAFE", category="Shopping", exclude=None
    )
    assert moved == 1
    assert _states(db_session, row) == [(_category(db_session, "Shopping").id, "learned")]


def test_a_keyword_rule_loses_a_tie_with_an_existing_merchant_rule(
    db_session: Session, fake_clock: FakeClock, batch_id: int
) -> None:
    _learn(db_session, fake_clock, "EXAMPLE CAFE", "Groceries")
    row = _add(db_session, batch_id, "EXAMPLE CAFE", merchant="EXAMPLE CAFE")
    moved = _move(
        db_session, kind=RuleKind.KEYWORD, value="EXAMPLE CAFE", category="Shopping", exclude=None
    )
    assert moved == 0
    assert _states(db_session, row) == [(_category(db_session, "Other").id, "none")]


def test_the_preview_counts_what_yes_moves_when_a_longer_rule_owns_some_rows(
    db_session: Session, fake_clock: FakeClock, batch_id: int
) -> None:
    _learn(db_session, fake_clock, "X", "Groceries", keyword="EXAMPLE BAKERY")
    rule_id = _learn(db_session, fake_clock, "Y", "Shopping", keyword="EXAMPLE SHOP").id
    owned = _add(db_session, batch_id, "EXAMPLE BAKERY HILLTON", merchant="EXAMPLE BAKERY HILLTON")
    free = _add(db_session, batch_id, "EXAMPLE SHOP TWO", merchant="EXAMPLE SHOP TWO")
    gifts = _category(db_session, "Gifts & Charity").id

    preview = rules.preview_rule_edit(db_session, rule_id, category_id=gifts, keyword="EXAMPLE")
    assert (preview.kind, preview.past_matches) == (RuleKind.KEYWORD, 1)
    assert _states(db_session, owned, free)[1][1] == "none"  # asking changes nothing

    moved = rules.save_rule_edit(
        db_session, rule_id, category_id=gifts, keyword="EXAMPLE", recategorise=True
    )
    assert moved == preview.past_matches
    other = _category(db_session, "Other").id
    assert _states(db_session, owned, free) == [(other, "none"), (gifts, "learned")]


def test_a_non_ascii_keyword_and_merchant_match_whatever_the_case(
    db_session: Session, batch_id: int
) -> None:
    by_keyword = _add(db_session, batch_id, "café étoile paris", merchant="x")
    by_merchant = _add(db_session, batch_id, "other", merchant="Café Doré")
    kw = _move(
        db_session, kind=RuleKind.KEYWORD, value="CAFÉ ÉTOILE", category="Shopping", exclude=None
    )
    mr = _move(
        db_session, kind=RuleKind.MERCHANT, value="CAFÉ DORÉ", category="Groceries", exclude=None
    )
    assert (kw, mr) == (1, 1)
    shopping, groceries = (_category(db_session, n).id for n in ("Shopping", "Groceries"))
    assert _states(db_session, by_keyword, by_merchant) == [
        (shopping, "learned"),
        (groceries, "learned"),
    ]


# -- keyword length ------------------------------------------------------------------------------


def test_a_keyword_of_255_characters_is_accepted_and_256_is_refused(
    db_session: Session, fake_clock: FakeClock
) -> None:
    accepted = _learn(db_session, fake_clock, "EXAMPLE SHOP", "Shopping", keyword="K" * 255)
    assert len(accepted.value) == 255
    with pytest.raises(RuleValueTooLongError) as caught:
        _learn(db_session, fake_clock, "EXAMPLE SHOP", "Shopping", keyword="K" * 256)
    assert caught.value.message == "Keyword must be 255 characters or fewer"
    assert len(rules.list_rules(db_session, search="", source="yours", page=1).rows) == 1


def test_an_edit_to_a_too_long_keyword_is_refused_and_changes_nothing(
    db_session: Session, fake_clock: FakeClock
) -> None:
    rule_id = _shop_rule(db_session, fake_clock)
    gifts = _category(db_session, "Gifts & Charity").id
    with pytest.raises(RuleValueTooLongError):
        rules.preview_rule_edit(db_session, rule_id, category_id=gifts, keyword="K" * 256)
    with pytest.raises(RuleValueTooLongError):
        rules.save_rule_edit(
            db_session, rule_id, category_id=gifts, keyword="K" * 256, recategorise=True
        )
    detail = rules.get_learned(db_session, rule_id)
    assert (detail.value, detail.category_id) == (
        "EXAMPLE SHOP",
        _category(db_session, "Shopping").id,
    )


# -- clearing "couldn't categorise" flags --------------------------------------------------------


def _flag(session: Session, row: Transaction, code: str = "uncategorised") -> None:
    session.add(Flag(transaction_id=row.id, code=code, params={}, created_at=FakeClock().now()))
    session.flush()


def _flag_codes(session: Session) -> list[tuple[int, str]]:
    return [
        (tx_id, code)
        for tx_id, code in session.execute(
            select(Flag.transaction_id, Flag.code).order_by(Flag.transaction_id, Flag.code)
        )
    ]


def test_recategorise_matching_clears_the_flags_of_the_rows_it_moves_only(
    db_session: Session, batch_id: int
) -> None:
    mine = [
        _add(db_session, batch_id, "EXAMPLE BAKERY HILLTON", merchant="EXAMPLE BAKERY HILLTON")
        for _ in range(2)
    ]
    other = _add(db_session, batch_id, "EXAMPLE SHOP", merchant="EXAMPLE SHOP")
    for row in (*mine, other):
        _flag(db_session, row)

    _move(
        db_session,
        kind=RuleKind.MERCHANT,
        value="EXAMPLE BAKERY HILLTON",
        category="Groceries",
        exclude=None,
    )

    assert _flag_codes(db_session) == [(other.id, "uncategorised")]
    db_session.refresh(mine[0])
    assert mine[0].reviewed is False  # swept, not reviewed


def test_a_flag_on_a_row_still_uncategorised_is_kept(db_session: Session, batch_id: int) -> None:
    waiting = _add(db_session, batch_id, "EXAMPLE SHOP", merchant="EXAMPLE SHOP")
    _flag(db_session, waiting)

    moved = _move(
        db_session, kind=RuleKind.MERCHANT, value="NOBODY", category="Groceries", exclude=None
    )

    assert moved == 0
    assert _flag_codes(db_session) == [(waiting.id, "uncategorised")]


def test_only_the_uncategorised_flag_is_cleared(db_session: Session, batch_id: int) -> None:
    row = _add(db_session, batch_id, "EXAMPLE BAKERY", merchant="EXAMPLE BAKERY")
    _flag(db_session, row)
    _flag(db_session, row, "new_merchant")

    _move(
        db_session,
        kind=RuleKind.MERCHANT,
        value="EXAMPLE BAKERY",
        category="Groceries",
        exclude=None,
    )

    assert _flag_codes(db_session) == [(row.id, "new_merchant")]


def test_editing_a_rule_and_moving_the_past_clears_the_flags_it_resolves(
    db_session: Session, batch_id: int, fake_clock: FakeClock
) -> None:
    rule_id = _shop_rule(db_session, fake_clock)
    row = _add(db_session, batch_id, "EXAMPLE SHOP", merchant="EXAMPLE SHOP")
    _flag(db_session, row)

    rules.save_rule_edit(
        db_session,
        rule_id,
        category_id=_category(db_session, "Gifts & Charity").id,
        keyword="EXAMPLE SHOP",
        recategorise=True,
    )

    assert _flag_codes(db_session) == []


def test_set_user_category_marks_the_row_clears_its_flag_and_learns_a_rule(
    db_session: Session, batch_id: int, fake_clock: FakeClock
) -> None:
    row = _add(db_session, batch_id, "EXAMPLE BAKERY HILLTON", merchant="EXAMPLE BAKERY HILLTON")
    sibling = _add(
        db_session, batch_id, "EXAMPLE BAKERY HILLTON", merchant="EXAMPLE BAKERY HILLTON"
    )
    _flag(db_session, row)
    _flag(db_session, sibling)
    groceries = _category(db_session, "Groceries").id

    change = rules.set_user_category(
        db_session,
        fake_clock,
        row,
        groceries,
        remember_rule=True,
        keyword="EXAMPLE BAKERY HILLTON",
        merchant_before="EXAMPLE BAKERY HILLTON",
    )

    assert (change.created, change.moved) == (True, 1)
    assert (row.category_id, row.categorised_by) == (groceries, "user")
    assert _flag_codes(db_session) == []


def test_set_user_category_just_this_once_makes_no_rule_and_moves_no_other_row(
    db_session: Session, batch_id: int, fake_clock: FakeClock
) -> None:
    row = _add(db_session, batch_id, "EXAMPLE BAKERY HILLTON", merchant="EXAMPLE BAKERY HILLTON")
    sibling = _add(
        db_session, batch_id, "EXAMPLE BAKERY HILLTON", merchant="EXAMPLE BAKERY HILLTON"
    )
    _flag(db_session, row)
    _flag(db_session, sibling)

    change = rules.set_user_category(
        db_session,
        fake_clock,
        row,
        _category(db_session, "Groceries").id,
        remember_rule=False,
        keyword="",
        merchant_before=row.merchant,
    )

    assert (change.created, change.moved) == (False, 0)
    assert rules.list_rules(db_session, search="", source="yours", page=1).rows == []
    assert _flag_codes(db_session) == [(sibling.id, "uncategorised")]
