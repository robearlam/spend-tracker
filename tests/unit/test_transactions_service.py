"""The transactions list service against a real migrated SQLite database."""

from datetime import UTC, date, datetime

import pytest
from sqlalchemy import select

from spend_tracker.db.models import Category, ImportBatch, Transaction
from spend_tracker.domain.periods import PeriodKind
from spend_tracker.domain.thresholds import TRANSACTIONS_PAGE_SIZE
from spend_tracker.services import auth, paging, transactions
from spend_tracker.services.session import Session
from spend_tracker.services.transactions import TransactionList


@pytest.fixture
def batch_id(db_session: Session) -> int:
    auth.create_account(
        db_session,
        username="owner",
        password="correct-horse-1234",  # noqa: S106
        confirm_password="correct-horse-1234",  # noqa: S106
        currency="AUD",
        date_format="DD/MM/YYYY",
        date_format_set_by_user=False,
    )
    batch = ImportBatch(
        created_at=datetime(2026, 12, 1, tzinfo=UTC),
        file_names=["a.pdf"],
        imported_count=0,
        duplicate_count=0,
    )
    db_session.add(batch)
    db_session.commit()
    return batch.id


def _category(session: Session, name: str) -> int:
    return session.scalars(select(Category.id).where(Category.name == name)).one()


def _add(
    session: Session,
    batch: int,
    day: date,
    description: str,
    amount_minor: int,
    *,
    kind: str = "purchase",
    merchant: str | None = None,
    category: str = "Other",
) -> None:
    session.add(
        Transaction(
            original_date=day,
            original_amount_minor=amount_minor,
            original_description=description,
            original_type=kind,
            date=day,
            amount_minor=amount_minor,
            type=kind,
            merchant=merchant or description.title(),
            category_id=_category(session, category),
            note=None,
            edited=False,
            categorised_by="none",
            reviewed=False,
            import_batch_id=batch,
        )
    )
    session.flush()


def _list(
    session: Session,
    *,
    month: str | None = None,
    search: str = "",
    category_id: int | None = None,
    kind: str | None = None,
    page: int = 1,
) -> TransactionList:
    return transactions.list_transactions(
        session, month=month, search=search, category_id=category_id, kind=kind, page=page
    )


def _descriptions(result: TransactionList) -> list[str]:
    return [row.description for row in result.rows]


@pytest.fixture
def seeded(db_session: Session, batch_id: int) -> Session:
    _add(db_session, batch_id, date(2026, 10, 31), "EXAMPLE OCTOBER END", 1000)
    _add(db_session, batch_id, date(2026, 11, 1), "EXAMPLE NOV FIRST", 2000, category="Groceries")
    _add(db_session, batch_id, date(2026, 11, 20), "EXAMPLE BAKERY", 500, category="Groceries")
    _add(db_session, batch_id, date(2026, 11, 20), "EXAMPLE SHOP", 700, kind="purchase")
    _add(db_session, batch_id, date(2026, 11, 21), "EXAMPLE REFUND", 300, kind="refund")
    _add(db_session, batch_id, date(2026, 11, 25), "PAYMENT THANK YOU", 9000, kind="repayment")
    _add(db_session, batch_id, date(2026, 12, 31), "EXAMPLE NEW YEARS EVE", 4000)
    _add(db_session, batch_id, date(2027, 1, 1), "EXAMPLE NEW YEARS DAY", 6000)
    db_session.commit()
    return db_session


def test_no_transactions_gives_an_empty_result_with_no_picker(
    db_session: Session, batch_id: int
) -> None:
    result = _list(db_session)
    assert not result.has_any_transactions
    assert result.rows == []
    assert result.picker is None
    assert result.pagination.total == 0


def test_the_latest_month_with_data_is_the_default(seeded: Session) -> None:
    result = _list(seeded)
    assert result.month == "2027-01"
    assert _descriptions(result) == ["EXAMPLE NEW YEARS DAY"]


@pytest.mark.parametrize("requested", ["garbage", "2026-13", "2030-01", "2020-01", "", "2026-9"])
def test_an_unknown_month_falls_back_to_the_latest(seeded: Session, requested: str) -> None:
    assert _list(seeded, month=requested).month == "2027-01"


def test_the_month_boundaries_split_rows_by_date(seeded: Session) -> None:
    assert _descriptions(_list(seeded, month="2026-12")) == ["EXAMPLE NEW YEARS EVE"]
    assert _descriptions(_list(seeded, month="2026-10")) == ["EXAMPLE OCTOBER END"]
    november = _descriptions(_list(seeded, month="2026-11"))
    assert "EXAMPLE NOV FIRST" in november
    assert "EXAMPLE OCTOBER END" not in november


def test_an_in_range_month_without_rows_is_shown_empty(db_session: Session, batch_id: int) -> None:
    _add(db_session, batch_id, date(2026, 9, 5), "EXAMPLE A", 100)
    _add(db_session, batch_id, date(2026, 11, 5), "EXAMPLE B", 100)
    result = _list(db_session, month="2026-10")
    assert result.month == "2026-10"
    assert result.rows == []
    assert result.has_any_transactions
    assert result.picker is not None
    assert (result.picker.previous, result.picker.next) == ("2026-09", "2026-11")


def test_all_months_lists_everything_newest_first(seeded: Session) -> None:
    result = _list(seeded, month="all")
    assert result.all_months
    assert result.month is None
    assert result.picker is not None
    assert (result.picker.previous, result.picker.next) == (None, None)
    days = [row.date for row in result.rows]
    assert days == sorted(days, reverse=True)
    assert len(result.rows) == 8


def test_rows_are_ordered_by_date_then_id_descending(seeded: Session) -> None:
    result = _list(seeded, month="2026-11")
    assert _descriptions(result)[:3] == ["PAYMENT THANK YOU", "EXAMPLE REFUND", "EXAMPLE SHOP"]
    assert _descriptions(result)[3] == "EXAMPLE BAKERY"


def test_the_picker_disables_next_on_the_latest_and_previous_on_the_earliest(
    seeded: Session,
) -> None:
    latest = _list(seeded, month="2027-01").picker
    earliest = _list(seeded, month="2026-10").picker
    middle = _list(seeded, month="2026-12").picker
    assert latest is not None
    assert earliest is not None
    assert middle is not None
    assert (latest.previous, latest.next) == ("2026-12", None)
    assert (earliest.previous, earliest.next) == (None, "2026-11")
    assert (middle.previous, middle.next) == ("2026-11", "2027-01")


def test_spend_is_purchases_minus_refunds_and_ignores_repayments(seeded: Session) -> None:
    result = _list(seeded, month="2026-11")
    assert result.pagination.total == 5
    assert result.spend_minor == 2000 + 500 + 700 - 300


def test_search_matches_description_or_merchant_ignoring_case(
    db_session: Session, batch_id: int
) -> None:
    _add(db_session, batch_id, date(2026, 11, 2), "PRINTED ONE", 100, merchant="Corner Bakery")
    _add(db_session, batch_id, date(2026, 11, 3), "FRESH BREAD CO", 100, merchant="Other Name")
    _add(db_session, batch_id, date(2026, 11, 4), "UNRELATED", 100, merchant="Nothing")
    assert _descriptions(_list(db_session, search="bakery")) == ["PRINTED ONE"]
    assert _descriptions(_list(db_session, search="FRESH bread")) == ["FRESH BREAD CO"]


@pytest.mark.parametrize(("term", "expected"), [("100%", ["SALE 100% OFF"]), ("a_b", ["A_B SHOP"])])
def test_percent_and_underscore_are_searched_literally(
    db_session: Session, batch_id: int, term: str, expected: list[str]
) -> None:
    _add(db_session, batch_id, date(2026, 11, 2), "SALE 100% OFF", 100)
    _add(db_session, batch_id, date(2026, 11, 3), "SALE 1000 OFF", 100)
    _add(db_session, batch_id, date(2026, 11, 4), "A_B SHOP", 100)
    _add(db_session, batch_id, date(2026, 11, 5), "AXB SHOP", 100)
    assert _descriptions(_list(db_session, search=term)) == expected


def test_search_folds_non_ascii_case_both_ways(db_session: Session, batch_id: int) -> None:
    _add(db_session, batch_id, date(2026, 11, 2), "CAFÉ ÉTOILE PARIS", 100, merchant="CAFÉ ÉTOILE")
    _add(db_session, batch_id, date(2026, 11, 3), "café du coin", 100, merchant="Café Du Coin")
    _add(db_session, batch_id, date(2026, 11, 4), "UNRELATED", 100, merchant="Nothing")
    assert _descriptions(_list(db_session, search="café")) == ["café du coin", "CAFÉ ÉTOILE PARIS"]
    assert _descriptions(_list(db_session, search="CAFÉ")) == ["café du coin", "CAFÉ ÉTOILE PARIS"]
    assert _descriptions(_list(db_session, search="étoile")) == ["CAFÉ ÉTOILE PARIS"]


def test_a_backslash_in_the_search_is_literal(db_session: Session, batch_id: int) -> None:
    _add(db_session, batch_id, date(2026, 11, 2), "ODD \\ NAME", 100)
    _add(db_session, batch_id, date(2026, 11, 3), "ODD NAME", 100)
    assert _descriptions(_list(db_session, search="\\")) == ["ODD \\ NAME"]


def test_filters_combine_with_and(seeded: Session) -> None:
    groceries = _category(seeded, "Groceries")
    assert _descriptions(_list(seeded, month="2026-11", category_id=groceries)) == [
        "EXAMPLE BAKERY",
        "EXAMPLE NOV FIRST",
    ]
    both = _list(seeded, month="2026-11", category_id=groceries, search="bakery", kind="purchase")
    assert _descriptions(both) == ["EXAMPLE BAKERY"]
    assert _list(seeded, month="2026-11", category_id=groceries, kind="refund").rows == []
    assert _descriptions(_list(seeded, month="2026-11", kind="refund")) == ["EXAMPLE REFUND"]
    assert _descriptions(_list(seeded, month="2026-11", kind="repayment")) == ["PAYMENT THANK YOU"]


def test_an_unknown_category_or_type_is_ignored(seeded: Session) -> None:
    result = _list(seeded, month="2026-11", category_id=99999, kind="nonsense")
    assert result.category_id is None
    assert result.kind is None
    assert result.pagination.total == 5
    assert not result.filtered


@pytest.mark.parametrize(
    ("count", "pages", "first_page", "second_page"),
    [
        (49, 1, 49, 0),
        (50, 1, 50, 0),
        (51, 2, 50, 1),
        (100, 2, 50, 50),
    ],
)
def test_paging_boundaries(
    db_session: Session,
    batch_id: int,
    count: int,
    pages: int,
    first_page: int,
    second_page: int,
) -> None:
    for number in range(count):
        day = date(2026, 11, 1 + number % 28)
        _add(db_session, batch_id, day, f"EXAMPLE ROW {number:03d}", 100)
    db_session.commit()
    first = _list(db_session, month="2026-11", page=1)
    assert first.pagination.page_count == pages
    assert first.pagination.total == count
    assert len(first.rows) == first_page
    if pages > 1:
        second = _list(db_session, month="2026-11", page=2)
        assert len(second.rows) == second_page
        assert {row.id for row in first.rows}.isdisjoint(row.id for row in second.rows)
        assert second.pagination.first == TRANSACTIONS_PAGE_SIZE + 1
        assert second.pagination.last == count


@pytest.mark.parametrize(("asked", "shown"), [(0, 1), (-4, 1), (1, 1), (2, 2), (3, 2), (999, 2)])
def test_a_page_out_of_range_is_clamped(
    db_session: Session, batch_id: int, asked: int, shown: int
) -> None:
    for number in range(51):
        _add(db_session, batch_id, date(2026, 11, 5), f"EXAMPLE ROW {number}", 100)
    db_session.commit()
    assert _list(db_session, month="2026-11", page=asked).pagination.page == shown


def test_the_footer_counts_read_as_first_to_last_of_total(seeded: Session) -> None:
    pagination = _list(seeded, month="2026-11").pagination
    assert (pagination.first, pagination.last, pagination.total) == (1, 5, 5)
    empty = _list(seeded, month="2026-11", search="no such thing").pagination
    assert (empty.first, empty.last, empty.total, empty.page_count) == (0, 0, 0, 1)


@pytest.mark.parametrize(
    ("page", "page_count", "window"),
    [
        (1, 9, (1, 2, 3, None, 9)),
        (5, 9, (1, None, 4, 5, 6, None, 9)),
        (9, 9, (1, None, 8, 9)),
        (3, 5, (1, 2, 3, 4, 5)),
        (1, 1, (1,)),
        (2, 3, (1, 2, 3)),
    ],
)
def test_the_page_window_elides_gaps(
    page: int, page_count: int, window: tuple[int | None, ...]
) -> None:
    assert paging.window(page, page_count) == window


def test_rows_carry_the_category_and_the_printed_description(seeded: Session) -> None:
    row = next(r for r in _list(seeded, month="2026-11").rows if r.description == "EXAMPLE BAKERY")
    assert row.category_name == "Groceries"
    assert row.amount_minor == 500
    assert row.type == "purchase"
    assert not row.edited
    assert row.note is None


def test_categories_are_offered_in_sort_order(seeded: Session) -> None:
    names = [option.name for option in _list(seeded).categories]
    assert names[0] == "Groceries"
    assert names[-1] == "Other"
    assert len(names) == 13


def test_the_list_never_commits_or_changes_stored_values(seeded: Session) -> None:
    stored = select(Transaction.id, Transaction.amount_minor, Transaction.date)
    before = seeded.execute(stored).all()
    _list(seeded, month="all")
    assert not seeded.new
    assert not seeded.dirty
    after = seeded.execute(stored).all()
    assert before == after


def _timeframe(
    session: Session,
    *,
    month: str | None = None,
    week: str | None = None,
    year: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    shown_from: str | None = None,
    shown_to: str | None = None,
    search: str = "",
) -> tuple[TransactionList, transactions.TimeframeView]:
    result = transactions.list_transactions(
        session,
        month=month,
        search=search,
        category_id=None,
        kind=None,
        page=1,
        week=week,
        year=year,
        date_from=date_from,
        date_to=date_to,
        shown_from=shown_from,
        shown_to=shown_to,
    )
    assert result.timeframe is not None
    return result, result.timeframe


def _choice(view: transactions.TimeframeView, kind: PeriodKind) -> str:
    return "&".join(f"{name}={value}" for name, value in dict(view.choices)[kind])


def test_a_week_runs_monday_to_sunday_across_a_year_end(seeded: Session) -> None:
    result, view = _timeframe(seeded, week="2027-01-03")

    assert view.kind is PeriodKind.WEEK
    assert view.params == (("week", "2026-12-28"),)
    assert _descriptions(result) == ["EXAMPLE NEW YEARS DAY", "EXAMPLE NEW YEARS EVE"]
    assert (result.pagination.total, result.spend_minor) == (2, 10000)
    assert result.month is None
    assert not result.all_months
    assert result.picker is None
    assert view.label("DD/MM/YYYY") == "28/12/2026 \u2013 03/01/2027"


def test_a_year_lists_and_counts_the_whole_year_with_the_filters(seeded: Session) -> None:
    result, view = _timeframe(seeded, year="2026")
    searched, _ = _timeframe(seeded, year="2026", search="bakery")

    assert result.pagination.total == 7
    assert result.spend_minor == 1000 + 2000 + 500 + 700 - 300 + 4000
    assert view.label("DD/MM/YYYY") == "2026"
    assert (searched.pagination.total, searched.spend_minor) == (1, 500)


def test_a_custom_range_includes_both_days(seeded: Session) -> None:
    result, view = _timeframe(seeded, date_from="2026-10-31", date_to="2026-11-01")

    assert _descriptions(result) == ["EXAMPLE NOV FIRST", "EXAMPLE OCTOBER END"]
    assert result.spend_minor == 3000
    assert view.kind is PeriodKind.CUSTOM
    assert (view.from_value, view.to_value) == ("2026-10-31", "2026-11-01")
    assert (view.previous, view.next, view.range_error) == (None, None, None)
    assert view.label("DD/MM/YYYY") == ""


@pytest.mark.parametrize(
    ("kind", "first_value", "second_value", "last_value", "before_last"),
    [
        ("week", "2026-10-26", "2026-11-02", "2026-12-28", "2026-12-21"),
        ("year", "2026", "2027", "2027", "2026"),
    ],
)
def test_the_arrows_stop_at_the_first_and_last_period_with_data(
    seeded: Session,
    kind: str,
    first_value: str,
    second_value: str,
    last_value: str,
    before_last: str,
) -> None:
    def view_of(value: str) -> transactions.TimeframeView:
        return _timeframe(
            seeded,
            week=value if kind == "week" else None,
            year=value if kind == "year" else None,
        )[1]

    first = view_of("2026-10-31" if kind == "week" else first_value)
    last = view_of("2027-01-01" if kind == "week" else last_value)

    assert (first.previous, first.next) == (None, ((kind, second_value),))
    assert (last.previous, last.next) == (((kind, before_last),), None)


@pytest.mark.parametrize(
    ("week", "year", "shown"),
    [
        ("2020-01-01", None, (("week", "2026-10-26"),)),
        ("2030-01-01", None, (("week", "2026-12-28"),)),
        ("banana", None, (("week", "2026-12-28"),)),
        (None, "2001", (("year", "2026"),)),
        (None, "2050", (("year", "2027"),)),
        (None, "9999", (("year", "2027"),)),
        (None, "", (("year", "2027"),)),
    ],
)
def test_an_unusable_or_outside_week_or_year_shows_one_with_data(
    seeded: Session, week: str | None, year: str | None, shown: tuple[tuple[str, str], ...]
) -> None:
    assert _timeframe(seeded, week=week, year=year)[1].params == shown


def test_a_week_inside_the_data_without_rows_is_shown_empty(seeded: Session) -> None:
    result, view = _timeframe(seeded, week="2026-11-09")

    assert view.params == (("week", "2026-11-09"),)
    assert result.rows == []
    assert result.has_any_transactions


def test_choices_hold_the_last_day_of_the_timeframe_shown(seeded: Session) -> None:
    _, view = _timeframe(seeded, month="2026-11")

    assert [kind for kind, _ in view.choices] == list(PeriodKind)
    assert _choice(view, PeriodKind.MONTH) == "month=2026-11"
    assert _choice(view, PeriodKind.YEAR) == "year=2026"
    assert _choice(view, PeriodKind.ALL) == "month=all"
    assert _choice(view, PeriodKind.CUSTOM) == "from=2026-11-01&to=2026-11-30"
    # The week of 30/11 has nothing: the nearest earlier transaction (25/11) picks the week.
    assert _choice(view, PeriodKind.WEEK) == "week=2026-11-23"


def test_all_time_choices_hold_the_last_date_with_data(seeded: Session) -> None:
    result, view = _timeframe(seeded, month="all")

    assert result.all_months
    assert view.period is None
    assert view.label("DD/MM/YYYY") == "All time"
    assert _choice(view, PeriodKind.MONTH) == "month=2027-01"
    assert _choice(view, PeriodKind.CUSTOM) == "from=2026-10-31&to=2027-01-01"


def test_choices_fall_forward_when_nothing_is_earlier(seeded: Session) -> None:
    _, view = _timeframe(seeded, date_from="2020-01-01", date_to="2020-01-31")

    assert _choice(view, PeriodKind.WEEK) == "week=2026-10-26"
    assert _choice(view, PeriodKind.MONTH) == "month=2026-10"
    assert _choice(view, PeriodKind.YEAR) == "year=2026"


def test_a_choice_stays_on_a_period_with_data_only_after_the_anchor_day(seeded: Session) -> None:
    _, view = _timeframe(seeded, date_from="2027-01-01", date_to="2027-01-01")
    _, earlier = _timeframe(seeded, date_from="2026-01-01", date_to="2026-01-31")

    assert _choice(view, PeriodKind.YEAR) == "year=2027"
    # Anchored on 31/01/2026, before any data: the year 2026 has some, so it is the one.
    assert _choice(earlier, PeriodKind.YEAR) == "year=2026"


def test_choices_ignore_the_filters_and_hidden_rows(seeded: Session) -> None:
    _, searched = _timeframe(seeded, month="2026-11", search="bakery")
    for row in seeded.scalars(select(Transaction).where(Transaction.date == date(2026, 11, 25))):
        row.hidden = True
    seeded.commit()
    _, hidden = _timeframe(seeded, month="2026-11")

    assert _choice(searched, PeriodKind.WEEK) == "week=2026-11-23"
    assert _choice(hidden, PeriodKind.WEEK) == "week=2026-11-16"


def test_a_reversed_range_keeps_the_shown_one_and_the_typed_values(seeded: Session) -> None:
    result, view = _timeframe(
        seeded,
        date_from="2026-11-04",
        date_to="2026-10-31",
        shown_from="2026-10-31",
        shown_to="2026-11-01",
    )

    assert view.range_error == "The end date must be on or after the start date"
    assert (view.from_value, view.to_value) == ("2026-11-04", "2026-10-31")
    assert view.params == (("from", "2026-10-31"), ("to", "2026-11-01"))
    assert len(result.rows) == 2


@pytest.mark.parametrize(("date_from", "date_to"), [("", "2026-11-04"), ("2026-11-04", None)])
def test_a_missing_date_keeps_the_shown_range_without_a_message(
    seeded: Session, date_from: str, date_to: str | None
) -> None:
    _, view = _timeframe(
        seeded,
        date_from=date_from,
        date_to=date_to,
        shown_from="2026-10-31",
        shown_to="2026-11-01",
    )

    assert view.range_error is None
    assert (view.from_value, view.to_value) == ("2026-10-31", "2026-11-01")


def test_a_bad_range_with_none_shown_is_the_latest_month(seeded: Session) -> None:
    result, view = _timeframe(seeded, month="2026-10", date_from="2026-11-04", date_to="2026-10-31")

    assert result.month == "2027-01"
    assert view.kind is PeriodKind.MONTH
    assert view.range_error is None


def test_there_is_no_timeframe_without_data(db_session: Session, batch_id: int) -> None:
    result = transactions.list_transactions(
        db_session, month=None, search="", category_id=None, kind=None, page=1, year="2026"
    )

    assert result.timeframe is None
    assert not result.has_any_transactions


def test_days_group_consecutive_rows_of_one_day(seeded: Session) -> None:
    days = _list(seeded, month="2026-11").days
    assert [day for day, _ in days] == [
        date(2026, 11, 25),
        date(2026, 11, 21),
        date(2026, 11, 20),
        date(2026, 11, 1),
    ]
    assert len(days[2][1]) == 2
