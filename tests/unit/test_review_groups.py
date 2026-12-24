"""Review group cards (ADR-009): grouping, order, paging, the group save and card changes."""

import logging
from datetime import date

import pytest
from sqlalchemy import event, select

from spend_tracker.db.models import Category, Flag, ImportBatch, LearnedRule, Transaction
from spend_tracker.domain.errors import (
    RuleValueTooLongError,
    TransactionNotFoundError,
    UnknownCategoryError,
)
from spend_tracker.domain.thresholds import REVIEW_PAGE_SIZE
from spend_tracker.services import auth, imports, review, transactions
from spend_tracker.services.session import Session
from tests.fakes.clock import FakeClock


@pytest.fixture(autouse=True)
def account(db_session: Session) -> None:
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
def batch(db_session: Session) -> int:
    row = ImportBatch(created_at=FakeClock().now(), file_names=["a.pdf"], imported_count=0)
    db_session.add(row)
    db_session.commit()
    return row.id


def _category(session: Session, name: str) -> int:
    return session.scalars(select(Category.id).where(Category.name == name)).one()


def _add(
    session: Session,
    batch: int,
    merchant: str,
    day: int,
    *,
    amount: int = 1000,
    kind: str = "purchase",
    category: str = "Shopping",
    note: str | None = None,
    reviewed: bool = False,
    flagged: bool = True,
    by: str = "none",
) -> Transaction:
    row = Transaction(
        original_date=date(2026, 11, day),
        original_amount_minor=amount,
        original_description=merchant.upper(),
        original_type=kind,
        date=date(2026, 11, day),
        amount_minor=amount,
        type=kind,
        merchant=merchant,
        category_id=_category(session, category),
        categorised_by=by,
        note=note,
        reviewed=reviewed,
        import_batch_id=batch,
    )
    session.add(row)
    session.flush()
    if flagged:
        _flag(session, row)
    session.commit()
    return row


def _flag(session: Session, row: Transaction) -> None:
    session.add(
        Flag(transaction_id=row.id, code="uncategorised", params={}, created_at=FakeClock().now())
    )
    session.flush()


def _cards(session: Session, page: int = 1) -> tuple[review.Card, ...]:
    return review.review_items(session, "AUD", page).items


def _group(card: review.Card) -> review.ReviewGroup:
    assert isinstance(card, review.ReviewGroup)
    return card


def _save(
    session: Session,
    rows: list[Transaction],
    *,
    category: str | None = None,
    note: str | None = None,
    reviewed: bool = True,
    remember: bool = True,
    keyword: str = "",
) -> review.GroupResult:
    return review.update_group(
        session,
        FakeClock(),
        [row.id for row in rows],
        category_id=_category(session, category) if category else None,
        note=note,
        reviewed=reviewed,
        remember_rule=remember,
        rule_keyword=keyword,
    )


def _state(session: Session, row: Transaction) -> tuple[int, str, bool, str | None]:
    session.expire_all()
    found = session.get_one(Transaction, row.id)
    return (found.category_id, found.categorised_by, found.reviewed, found.note)


def _rules(session: Session) -> list[tuple[str, str]]:
    return [(rule.kind, rule.value) for rule in session.scalars(select(LearnedRule))]


# -- listing -------------------------------------------------------------------------------------


def test_case_and_space_variants_of_a_merchant_are_one_group(
    db_session: Session, batch: int
) -> None:
    old = _add(db_session, batch, "Acme  Widgets", 1)
    new = _add(db_session, batch, "ACME WIDGETS", 2)

    [card] = _cards(db_session)

    group = _group(card)
    assert group.transaction_ids == (old.id, new.id)
    assert group.merchant == "ACME WIDGETS"  # the newest member's spelling


def test_cards_are_ordered_by_their_newest_member_and_rows_oldest_first(
    db_session: Session, batch: int
) -> None:
    first = _add(db_session, batch, "ALPHA", 1)
    single = _add(db_session, batch, "BRAVO", 5)
    second = _add(db_session, batch, "ALPHA", 5)  # same date as BRAVO, added later: newer
    third = _add(db_session, batch, "ALPHA", 3)

    cards = _cards(db_session)

    assert _group(cards[0]).transaction_ids == (first.id, third.id, second.id)
    assert cards[1].element_id == f"review-card-{single.id}"


def test_shared_and_differing_category_and_note(db_session: Session, batch: int) -> None:
    _add(db_session, batch, "ALPHA", 1, note="same")
    _add(db_session, batch, "ALPHA", 2, note="same")
    _add(db_session, batch, "BRAVO", 3, note="one")
    _add(db_session, batch, "BRAVO", 4, category="Groceries")

    mixed, shared = [_group(card) for card in _cards(db_session)]

    assert (shared.category_id, shared.note, shared.notes_match) == (
        _category(db_session, "Shopping"),
        "same",
        True,
    )
    assert (mixed.category_id, mixed.note, mixed.notes_match) == (None, "", False)


def test_the_total_subtracts_refunds(db_session: Session, batch: int) -> None:
    _add(db_session, batch, "ALPHA", 1, amount=500)
    _add(db_session, batch, "ALPHA", 2, amount=1200, kind="refund")

    assert _group(_cards(db_session)[0]).total_minor == -700


def test_a_group_of_two_at_the_page_boundary_is_not_split(db_session: Session, batch: int) -> None:
    for index in range(REVIEW_PAGE_SIZE - 1):
        _add(db_session, batch, f"SHOP {index}", 20)
    _add(db_session, batch, "ALPHA", 9)
    _add(db_session, batch, "ALPHA", 10)
    _add(db_session, batch, "BRAVO", 1)

    listing = review.review_items(db_session, "AUD", 1)
    second = review.review_items(db_session, "AUD", 2)

    assert len(listing.items) == REVIEW_PAGE_SIZE
    assert len(_group(listing.items[-1]).items) == 2
    assert (listing.pagination.total, listing.total) == (REVIEW_PAGE_SIZE + 1, 52)
    assert len(second.items) == 1


def test_the_element_id_is_stable_while_the_group_shrinks(db_session: Session, batch: int) -> None:
    _add(db_session, batch, "ALPHA", 1)
    two = _add(db_session, batch, "ALPHA", 2)
    _add(db_session, batch, "ALPHA", 3)
    before = _cards(db_session)[0].element_id

    review.update_card(
        db_session,
        FakeClock(),
        two.id,
        category_id=None,
        note=None,
        reviewed=True,
        remember_rule=False,
        rule_keyword="",
    )

    assert _cards(db_session)[0].element_id == before
    assert before.startswith("review-group-")


@pytest.mark.parametrize(("reviewed", "flagged"), [(True, True), (False, False)])
def test_a_reviewed_or_unflagged_twin_leaves_a_single_card(
    db_session: Session, batch: int, reviewed: bool, flagged: bool
) -> None:
    row = _add(db_session, batch, "ALPHA", 1)
    _add(db_session, batch, "ALPHA", 2, reviewed=reviewed, flagged=flagged)

    [card] = _cards(db_session)

    assert card.element_id == f"review-card-{row.id}"


def test_the_listing_runs_the_same_queries_however_many_cards_and_members(
    db_session: Session, batch: int
) -> None:
    statements: list[str] = []

    def record(*args: object) -> None:
        statements.append(str(args[2]))

    def count() -> int:
        statements.clear()
        engine = db_session.get_bind()
        event.listen(engine, "before_cursor_execute", record)
        review.review_items(db_session, "AUD", 1)
        event.remove(engine, "before_cursor_execute", record)
        return len(statements)

    _add(db_session, batch, "ALPHA", 1)
    _add(db_session, batch, "ALPHA", 2)
    few = count()
    for index in range(12):
        _add(db_session, batch, f"SHOP {index % 4}", 1 + index)
        _add(db_session, batch, "ALPHA", 1 + index)

    assert few > 0
    assert count() == few


# -- the group save ------------------------------------------------------------------------------


def test_a_chosen_category_overwrites_every_member_and_learns_one_rule(
    db_session: Session, batch: int
) -> None:
    by_hand = _add(db_session, batch, "ALPHA", 1, category="Groceries", by="user")
    other = _add(db_session, batch, "ALPHA", 2)

    result = _save(db_session, [by_hand, other], category="Shopping", reviewed=False)

    shopping = _category(db_session, "Shopping")
    for row in (by_hand, other):
        assert _state(db_session, row)[:3] == (shopping, "user", True)
    assert _rules(db_session) == [("merchant", "ALPHA")]
    assert (result.reviewed, result.remaining, result.key) == (True, 0, "ALPHA")
    assert (result.summary.merchant, result.summary.count, result.summary.total_minor) == (
        "ALPHA",
        2,
        2000,
    )


def test_an_edited_keyword_makes_a_keyword_rule(db_session: Session, batch: int) -> None:
    rows = [_add(db_session, batch, "ALPHA STORE", day) for day in (1, 2)]

    _save(db_session, rows, category="Groceries", keyword="alpha")

    assert _rules(db_session) == [("keyword", "ALPHA")]


def test_a_blank_category_changes_none_and_makes_no_rule(db_session: Session, batch: int) -> None:
    one = _add(db_session, batch, "ALPHA", 1, category="Groceries")
    two = _add(db_session, batch, "ALPHA", 2)

    _save(db_session, [one, two])

    assert _state(db_session, one)[:3] == (_category(db_session, "Groceries"), "none", True)
    assert _state(db_session, two)[:3] == (_category(db_session, "Shopping"), "none", True)
    assert _rules(db_session) == []


@pytest.mark.parametrize(
    ("note", "expected", "summary"),
    [
        (None, ["first", None], ""),
        ("  both  ", ["both", "both"], "both"),
        ("", [None, None], ""),
    ],
)
def test_the_note_keeps_replaces_or_clears(
    db_session: Session,
    batch: int,
    note: str | None,
    expected: list[str | None],
    summary: str,
) -> None:
    rows = [
        _add(db_session, batch, "ALPHA", 1, note="first"),
        _add(db_session, batch, "ALPHA", 2),
    ]

    result = _save(db_session, rows, note=note)

    assert [_state(db_session, row)[3] for row in rows] == expected
    assert result.summary.note == summary


def test_only_submitted_open_transactions_are_saved(db_session: Session, batch: int) -> None:
    one = _add(db_session, batch, "ALPHA", 1)
    done = _add(db_session, batch, "ALPHA", 2, reviewed=True, note="old")
    later = _add(db_session, batch, "ALPHA", 3)

    result = _save(db_session, [one, done], note="new")

    assert result.summary.count == 1
    assert _state(db_session, done)[3] == "old"
    assert [card.element_id for card in _cards(db_session)] == [f"review-card-{later.id}"]
    with pytest.raises(TransactionNotFoundError):
        _save(db_session, [one, done])
    with pytest.raises(TransactionNotFoundError):
        review.card_of(db_session, "AUD", [9999])


@pytest.mark.parametrize(
    ("category_id", "keyword", "error"),
    [(9999, "", UnknownCategoryError), (None, "K" * 256, RuleValueTooLongError)],
)
def test_a_refused_save_changes_nothing(
    db_session: Session,
    batch: int,
    category_id: int | None,
    keyword: str,
    error: type[Exception],
) -> None:
    rows = [_add(db_session, batch, "ALPHA", day) for day in (1, 2)]
    before = [_state(db_session, row) for row in rows]

    with pytest.raises(error):
        review.update_group(
            db_session,
            FakeClock(),
            [row.id for row in rows],
            category_id=category_id or _category(db_session, "Groceries"),
            note="typed",
            reviewed=True,
            remember_rule=True,
            rule_keyword=keyword,
        )
    db_session.rollback()

    assert [_state(db_session, row) for row in rows] == before
    assert _rules(db_session) == []


def test_the_group_log_line_has_counts_only(
    db_session: Session, batch: int, caplog: pytest.LogCaptureFixture
) -> None:
    rows = [_add(db_session, batch, "SECRET SHOP", day, amount=4321) for day in (1, 2)]

    with caplog.at_level(logging.INFO):
        _save(db_session, rows, note="private words")

    assert "2 transactions" in caplog.text
    for secret in ("SECRET", "private", "4321", "43.21"):
        assert secret not in caplog.text


# -- kept flags and group undo -------------------------------------------------------------------


def _codes(session: Session, row: Transaction) -> list[str]:
    query = select(Flag.code).where(Flag.transaction_id == row.id).order_by(Flag.id)
    return list(session.scalars(query))


def _reasons(card: review.Card) -> list[list[tuple[str, str]]]:
    return [[(r.code, r.text) for r in item.reasons] for item in _group(card).items]


def _edit(session: Session, row: Transaction, category: str) -> None:
    """The edit drawer's save: a category for one transaction, just this once."""
    transactions.save_edit(
        session,
        FakeClock(),
        row.id,
        category_id=_category(session, category),
        note=None,
        remember_rule=False,
        rule_keyword="",
    )


def _update_one(session: Session, row: Transaction, category: str) -> None:
    review.update_card(
        session,
        FakeClock(),
        row.id,
        category_id=_category(session, category),
        note=None,
        reviewed=True,
        remember_rule=False,
        rule_keyword="",
    )


def test_undo_lists_a_recategorised_group_again_and_keeps_what_was_saved(
    db_session: Session, batch: int
) -> None:
    rows = [_add(db_session, batch, "ALPHA", day) for day in (1, 2)]

    result = _save(db_session, rows, category="Groceries", note="kept")
    review.clear_resolved_flags(db_session)
    db_session.commit()

    assert result.transaction_ids == tuple(row.id for row in rows)
    assert [_codes(db_session, row) for row in rows] == [["uncategorised_kept"]] * 2
    assert _cards(db_session) == ()

    review.undo_group(db_session, list(result.transaction_ids))

    [card] = _cards(db_session)
    assert _reasons(card) == [[("uncategorised", "Couldn't categorise")]] * 2
    groceries = _category(db_session, "Groceries")
    for row in rows:
        assert _state(db_session, row) == (groceries, "user", False, "kept")
    assert _rules(db_session) == [("merchant", "ALPHA")]


def test_an_undone_group_stays_listed_through_a_later_edit(db_session: Session, batch: int) -> None:
    rows = [_add(db_session, batch, "ALPHA", day) for day in (1, 2)]

    result = _save(db_session, rows)
    review.undo_group(db_session, list(result.transaction_ids))
    _edit(db_session, rows[0], "Groceries")

    [card] = _cards(db_session)
    assert _group(card).transaction_ids == result.transaction_ids


def test_a_note_only_or_refused_group_save_keeps_no_flag(db_session: Session, batch: int) -> None:
    rows = [_add(db_session, batch, "ALPHA", day) for day in (1, 2)]

    _save(db_session, rows, note="later", reviewed=False)
    with pytest.raises(UnknownCategoryError):
        review.update_group(
            db_session,
            FakeClock(),
            [row.id for row in rows],
            category_id=9999,
            note=None,
            reviewed=True,
            remember_rule=False,
            rule_keyword="",
        )

    assert [_codes(db_session, row) for row in rows] == [["uncategorised"]] * 2


def test_a_single_card_categorising_save_still_sweeps_the_flag(
    db_session: Session, batch: int
) -> None:
    row = _add(db_session, batch, "ALPHA", 1)

    _update_one(db_session, row, "Groceries")

    assert _codes(db_session, row) == []


@pytest.mark.parametrize("ids", [[], [9999], None])
def test_undo_with_nothing_reviewed_is_not_found(
    db_session: Session, batch: int, ids: list[int] | None
) -> None:
    row = _add(db_session, batch, "ALPHA", 1)

    with pytest.raises(TransactionNotFoundError):
        review.undo_group(db_session, [row.id] if ids is None else ids)


def test_undo_changes_only_the_reviewed_ones(db_session: Session, batch: int) -> None:
    done = _add(db_session, batch, "ALPHA", 1, reviewed=True, note="old")
    waiting = _add(db_session, batch, "ALPHA", 2)
    other = _add(db_session, batch, "ALPHA", 3, reviewed=True)

    review.undo_group(db_session, [done.id, waiting.id, 9999])

    assert [_state(db_session, row)[2] for row in (done, waiting, other)] == [False, False, True]
    assert _state(db_session, done)[3] == "old"


def test_kept_flags_are_not_counted_in_the_import_summary(db_session: Session, batch: int) -> None:
    rows = [_add(db_session, batch, "ALPHA", day) for day in (1, 2)]
    db_session.add(
        Flag(
            transaction_id=rows[0].id,
            code="new_merchant",
            params={"threshold_minor": 15000},
            created_at=FakeClock().now(),
        )
    )
    db_session.commit()

    _save(db_session, rows)
    summary = review.batch_flag_summary(db_session, batch)

    assert summary.total == 1
    assert len(summary.lines) == 1


def test_flagging_the_batch_again_adds_no_second_uncategorised_flag(
    db_session: Session, batch: int
) -> None:
    rows = [_add(db_session, batch, "ALPHA", day) for day in (1, 2)]
    _save(db_session, rows)

    assert review.flag_batch(db_session, FakeClock(), batch) == 0

    assert [_codes(db_session, row) for row in rows] == [["uncategorised_kept"]] * 2


@pytest.mark.parametrize("whole_import", [False, True])
def test_deleting_removes_kept_flags(db_session: Session, batch: int, whole_import: bool) -> None:
    rows = [_add(db_session, batch, "ALPHA", day) for day in (1, 2)]
    _save(db_session, rows)

    if whole_import:
        imports.delete_import(db_session, batch)
    else:
        for row_id in [row.id for row in rows]:
            transactions.delete_transaction(db_session, row_id)

    assert list(db_session.scalars(select(Flag.code))) == []


# -- the load position (ADR-012) -----------------------------------------------------------------


def _after(session: Session, position: review.LoadPosition, page: int = 2) -> review.ReviewPage:
    return review.review_items(session, "AUD", page, after=position)


def _fill(session: Session, batch: int, count: int, day: int) -> list[Transaction]:
    return [_add(session, batch, f"SHOP {index}", day) for index in range(count)]


def test_a_load_that_holds_everything_has_no_next_position(db_session: Session, batch: int) -> None:
    _fill(db_session, batch, REVIEW_PAGE_SIZE, 20)

    assert review.review_items(db_session, "AUD", 1).next_after is None


def test_the_next_position_is_the_newest_member_of_the_last_card(
    db_session: Session, batch: int
) -> None:
    _fill(db_session, batch, REVIEW_PAGE_SIZE - 1, 20)
    _add(db_session, batch, "ALPHA", 8)
    newest = _add(db_session, batch, "ALPHA", 9)
    _add(db_session, batch, "BRAVO", 1)

    position = review.review_items(db_session, "AUD", 1).next_after

    assert position == review.LoadPosition(date(2026, 11, 9), newest.id)


def test_after_returns_the_cards_strictly_below_and_breaks_a_date_tie_by_id(
    db_session: Session, batch: int
) -> None:
    lower = _add(db_session, batch, "ALPHA", 5)
    at = _add(db_session, batch, "BRAVO", 5)
    _add(db_session, batch, "CHARLIE", 5)
    older = _add(db_session, batch, "DELTA", 4)

    listing = _after(db_session, review.LoadPosition(date(2026, 11, 5), at.id), page=7)

    assert [card.element_id for card in listing.items] == [
        f"review-card-{lower.id}",
        f"review-card-{older.id}",
    ]
    assert listing.page == 7  # a label, not clamped
    assert review.review_items(db_session, "AUD", 7).page == 1


def test_reviewing_cards_above_the_position_skips_nothing(db_session: Session, batch: int) -> None:
    rows = _fill(db_session, batch, REVIEW_PAGE_SIZE, 20)
    left = _add(db_session, batch, "ZULU", 1)
    position = review.review_items(db_session, "AUD", 1).next_after
    assert position is not None

    for row in rows[:3]:
        row.reviewed = True
    db_session.commit()

    assert [card.element_id for card in _after(db_session, position).items] == [
        f"review-card-{left.id}"
    ]


def test_a_group_losing_its_newest_member_comes_back_below_with_the_same_key(
    db_session: Session, batch: int
) -> None:
    _fill(db_session, batch, REVIEW_PAGE_SIZE - 1, 20)
    _add(db_session, batch, "ALPHA", 2)
    newest = _add(db_session, batch, "ALPHA", 10)
    _add(db_session, batch, "BRAVO", 5)
    first = review.review_items(db_session, "AUD", 1)
    assert first.next_after is not None
    key = first.items[-1].card_key

    newest.reviewed = True
    db_session.commit()

    again = _after(db_session, first.next_after).items
    assert [card.merchant for card in again] == ["BRAVO", "ALPHA"]
    assert again[-1].card_key == key


def test_the_whole_list_snapshot_reports_changes_beyond_the_first_load(
    db_session: Session, batch: int
) -> None:
    _fill(db_session, batch, REVIEW_PAGE_SIZE, 20)
    gone = _add(db_session, batch, "YANKEE", 2)
    first_of_pair = _add(db_session, batch, "ZULU", 1)
    second_of_pair = _add(db_session, batch, "ZULU", 1)
    snapshot = review.page_snapshot(db_session)
    assert len(snapshot.cards) == REVIEW_PAGE_SIZE + 2
    old_id = snapshot.cards["ZULU"].element_id

    gone.reviewed = True
    second_of_pair.reviewed = True
    db_session.commit()
    changes = review.card_changes(db_session, "AUD", snapshot, "SHOP 0")

    assert changes.removed == (f"review-card-{gone.id}",)
    [(was, card)] = changes.changed
    assert (was, card.element_id) == (old_id, f"review-card-{first_of_pair.id}")


# -- card changes --------------------------------------------------------------------------------


def test_card_changes_report_a_group_that_turned_single_and_what_the_saved_merchant_has(
    db_session: Session, batch: int
) -> None:
    saved = _add(db_session, batch, "ALPHA", 20)
    stays = _add(db_session, batch, "ALPHA", 19)
    bravo_one = _add(db_session, batch, "BRAVO", 10)
    bravo_two = _add(db_session, batch, "BRAVO", 11)
    snapshot = review.page_snapshot(db_session, 1)
    old_id = snapshot.cards["BRAVO"].element_id

    for row in (saved, bravo_two):
        row.reviewed = True
    db_session.commit()
    changes = review.card_changes(db_session, "AUD", snapshot, "ALPHA")

    assert changes.saved is not None
    assert changes.saved.element_id == f"review-card-{stays.id}"
    assert changes.removed == ()
    [(was, card)] = changes.changed
    assert (was, card.element_id) == (old_id, f"review-card-{bravo_one.id}")
