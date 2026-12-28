"""The Reporting page's service (ADR-014), against a real migrated SQLite database."""

from datetime import UTC, date, datetime

import pytest
from sqlalchemy import select

from spend_tracker.db.models import Category, ImportBatch, Transaction
from spend_tracker.services import auth, hidden, reporting
from spend_tracker.services.session import Session

# (date, amount_minor, type, category name)
Seed = tuple[date, int, str, str]


def _seed(session: Session, rows: list[Seed]) -> dict[str, int]:
    """An account (which creates the categories) and ``rows``; returns the category ids."""
    auth.create_account(
        session,
        username="owner",
        password="correct-horse-1234",  # noqa: S106
        confirm_password="correct-horse-1234",  # noqa: S106
        currency="AUD",
        date_format="DD/MM/YYYY",
        date_format_set_by_user=False,
    )
    ids = {name: ident for ident, name in session.execute(select(Category.id, Category.name))}
    batch = ImportBatch(
        created_at=datetime(2026, 12, 1, tzinfo=UTC),
        file_names=["a.pdf"],
        imported_count=len(rows),
        duplicate_count=0,
    )
    session.add(batch)
    session.flush()
    for day, amount, kind, category in rows:
        session.add(
            Transaction(
                original_date=day,
                original_amount_minor=amount,
                original_description="EXAMPLE SHOP",
                original_type=kind,
                date=day,
                amount_minor=amount,
                type=kind,
                merchant="Example Shop",
                category_id=ids[category],
                note=None,
                edited=False,
                categorised_by="none",
                reviewed=False,
                import_batch_id=batch.id,
            )
        )
    session.commit()
    return ids


ROWS: list[Seed] = [
    (date(2026, 9, 5), 10000, "purchase", "Groceries"),
    (date(2026, 11, 5), 20000, "purchase", "Groceries"),
    (date(2026, 11, 6), 3000, "refund", "Groceries"),
    (date(2026, 11, 7), 90000, "repayment", "Other"),
    (date(2026, 11, 8), 5000, "purchase", "Shopping"),
]


def test_with_no_transactions_there_is_nothing_to_report(db_session: Session) -> None:
    report = reporting.spending_report(db_session)

    assert not report.has_any_transactions
    assert report.timeframe is None
    assert report.comparison is None
    assert not report.no_earlier_data


def test_refunds_subtract_and_repayments_are_left_out(db_session: Session) -> None:
    _seed(db_session, ROWS)

    report = reporting.spending_report(db_session, month="2026-11")

    assert (report.total_minor, report.count) == (22000, 3)


def test_a_category_narrows_the_total_and_the_comparison(db_session: Session) -> None:
    ids = _seed(db_session, ROWS)

    report = reporting.spending_report(db_session, month="2026-11", category_id=ids["Shopping"])

    assert report.category_id == ids["Shopping"]
    assert (report.total_minor, report.count) == (5000, 1)
    assert report.comparison is not None
    assert report.comparison.previous_minor == 0


def test_an_empty_previous_month_after_the_first_data_compares_with_nothing_spent(
    db_session: Session,
) -> None:
    _seed(db_session, ROWS)

    comparison = reporting.spending_report(db_session, month="2026-11").comparison

    assert comparison is not None
    assert comparison.label("DD/MM/YYYY") == "October 2026"
    assert (comparison.previous_minor, comparison.change_minor) == (0, 22000)
    assert comparison.percent is None


def test_a_custom_range_is_named_by_its_two_days(db_session: Session) -> None:
    _seed(db_session, ROWS)

    comparison = reporting.spending_report(
        db_session, date_from="2026-11-01", date_to="2026-11-10"
    ).comparison

    assert comparison is not None
    assert comparison.label("DD/MM/YYYY") == "22/10/2026 \u2013 31/10/2026"


def test_a_previous_timeframe_before_the_data_has_no_comparison(db_session: Session) -> None:
    _seed(db_session, ROWS)

    report = reporting.spending_report(db_session, month="2026-09")

    assert report.comparison is None
    assert report.no_earlier_data


def test_data_in_another_category_still_counts_as_earlier_data(db_session: Session) -> None:
    ids = _seed(db_session, ROWS)

    report = reporting.spending_report(db_session, month="2026-10", category_id=ids["Shopping"])

    assert not report.no_earlier_data
    assert report.comparison is not None
    assert report.comparison.previous_minor == 0
    assert (report.total_minor, report.count) == (0, 0)


def test_all_time_has_no_comparison_and_no_message(db_session: Session) -> None:
    _seed(db_session, ROWS)

    report = reporting.spending_report(db_session, month="all")

    assert report.total_minor == 32000
    assert report.comparison is None
    assert not report.no_earlier_data


def test_an_unknown_category_means_all_categories(db_session: Session) -> None:
    _seed(db_session, ROWS)

    report = reporting.spending_report(db_session, month="2026-11", category_id=999)

    assert report.category_id is None
    assert report.total_minor == 22000


# -- spend over time (T051) ----------------------------------------------------------------------


def _over_time(report: reporting.SpendReport) -> reporting.OverTime:
    assert report.over_time is not None
    return report.over_time


def _values(over_time: reporting.OverTime) -> dict[str, list[int]]:
    return {series.label: series.values_minor for series in over_time.series}


def test_with_no_transactions_there_is_no_chart(db_session: Session) -> None:
    assert reporting.spending_report(db_session).over_time is None


def test_month_bars_link_to_their_month_only_where_there_is_data(db_session: Session) -> None:
    _seed(db_session, ROWS)

    bars = _over_time(reporting.spending_report(db_session, year="2026")).bars

    assert [bar.link for bar in bars] == [
        *[None] * 8,  # January to August, before the first transaction
        (("month", "2026-09"),),
        (("month", "2026-10"),),  # no spend, but inside the data
        (("month", "2026-11"),),
        None,  # December, after the last
    ]


def test_year_bars_link_to_their_year_and_day_bars_nowhere(db_session: Session) -> None:
    _seed(db_session, [(date(2024, 1, 15), 100, "purchase", "Groceries"), *ROWS])

    years = _over_time(reporting.spending_report(db_session, month="all"))
    days = _over_time(reporting.spending_report(db_session, month="2026-11"))

    assert [bar.link for bar in years.bars] == [
        (("year", "2024"),),
        (("year", "2025"),),
        (("year", "2026"),),
    ]
    assert [bar.link for bar in days.bars] == [None] * 30


def test_the_top_five_categories_are_named_and_the_rest_summed(db_session: Session) -> None:
    amounts = {
        "Groceries": 700,
        "Shopping": 600,
        "Transport & Fuel": 500,
        "Subscriptions": 400,
        "Home & Maintenance": 300,
        "Other": 200,
        "Bills & Utilities": 100,
    }
    _seed(db_session, [(date(2026, 11, 3), v, "purchase", k) for k, v in amounts.items()])

    series = _over_time(reporting.spending_report(db_session, month="2026-11")).series

    assert [s.label for s in series] == [*list(amounts)[:5], "All other categories"]
    assert (series[-1].colour_index, series[-1].values_minor[2]) == (13, 300)
    colours = {c.name: c.colour_index for c in reporting.spending_report(db_session).categories}
    assert [s.colour_index for s in series[:5]] == [colours[s.label] for s in series[:5]]


def test_five_or_fewer_keys_have_no_other_series(db_session: Session) -> None:
    _seed(db_session, ROWS)

    series = _over_time(reporting.spending_report(db_session, year="2026")).series

    assert [s.label for s in series] == ["Groceries", "Shopping"]  # repayments never count


def test_a_key_is_clamped_per_bar_and_ranked_by_its_net_spend(db_session: Session) -> None:
    _seed(
        db_session,
        [
            (date(2026, 10, 5), 8000, "purchase", "Shopping"),
            (date(2026, 11, 5), 7500, "refund", "Shopping"),
            (date(2026, 11, 6), 1000, "purchase", "Groceries"),
        ],
    )

    over_time = _over_time(reporting.spending_report(db_session, year="2026"))

    assert [s.label for s in over_time.series] == ["Groceries", "Shopping"]  # 1000 against net 500
    assert _values(over_time)["Shopping"][9:11] == [8000, 0]


def test_a_chosen_category_shows_its_merchants_coloured_by_rank(db_session: Session) -> None:
    ids = _seed(db_session, ROWS)

    over_time = _over_time(
        reporting.spending_report(db_session, month="2026-11", category_id=ids["Groceries"])
    )

    [series] = over_time.series
    assert (series.label, series.colour_index) == ("Example Shop", 1)
    assert series.values_minor[4:6] == [20000, 0]  # the refund's day counts as nothing


def test_a_timeframe_with_only_refunds_has_every_bar_and_no_series(db_session: Session) -> None:
    _seed(db_session, [(date(2026, 11, 5), 500, "refund", "Groceries")])

    over_time = _over_time(reporting.spending_report(db_session, month="2026-11"))

    assert len(over_time.bars) == 30
    assert over_time.series == []


# -- breakdown (T052) ----------------------------------------------------------------------------


def _breakdown(report: reporting.SpendReport) -> reporting.Breakdown:
    assert report.breakdown is not None
    return report.breakdown


def _rows(breakdown: reporting.Breakdown) -> list[tuple[str, int, int | None, int | None]]:
    return [(r.name, r.spend_minor, r.share_tenths, r.change_minor) for r in breakdown.rows]


def test_with_no_transactions_there_is_no_breakdown(db_session: Session) -> None:
    assert reporting.spending_report(db_session).breakdown is None


def test_categories_are_listed_by_spend_with_share_and_change(db_session: Session) -> None:
    ids = _seed(
        db_session,
        [
            (date(2026, 10, 1), 3000, "purchase", "Groceries"),
            (date(2026, 10, 2), 9000, "purchase", "Shopping"),
            (date(2026, 10, 3), 2000, "purchase", "Subscriptions"),
            (date(2026, 10, 4), 4000, "purchase", "Transport & Fuel"),  # not listed in November
            (date(2026, 11, 1), 5000, "purchase", "Shopping"),
            (date(2026, 11, 2), 5000, "purchase", "Groceries"),  # ties with Shopping
            (date(2026, 11, 3), 2000, "purchase", "Subscriptions"),
            (date(2026, 11, 4), 1000, "purchase", "Bills & Utilities"),  # new this month
            (date(2026, 11, 5), 700, "refund", "Other"),  # negative
            (date(2026, 11, 6), 400, "purchase", "Home & Maintenance"),
            (date(2026, 11, 7), 400, "refund", "Home & Maintenance"),  # net zero
            (date(2026, 11, 8), 90000, "repayment", "Health & Personal Care"),
        ],
    )

    breakdown = _breakdown(reporting.spending_report(db_session, month="2026-11"))

    assert _rows(breakdown) == [
        ("Groceries", 5000, 385, 2000),
        ("Shopping", 5000, 385, -4000),
        ("Subscriptions", 2000, 154, 0),
        ("Bills & Utilities", 1000, 77, 1000),
        ("Home & Maintenance", 0, None, 0),
        ("Other", -700, None, -700),
    ]
    assert [r.category_id for r in breakdown.rows] == [ids[r.name] for r in breakdown.rows]
    assert breakdown.positive_count == 4
    assert [r.name for r in breakdown.slices] == [r.name for r in breakdown.rows[:4]]


def test_without_a_comparison_no_row_has_a_change(db_session: Session) -> None:
    _seed(db_session, ROWS)

    breakdown = _breakdown(reporting.spending_report(db_session, month="all"))

    assert [r.change_minor for r in breakdown.rows] == [None, None]


# (date, amount_minor, type, merchant), all in Groceries
MerchantSeed = tuple[date, int, str, str]


def _seed_merchants(session: Session, rows: list[MerchantSeed]) -> int:
    """``rows`` as Groceries transactions of their merchants; returns the category's id."""
    ids = _seed(session, [(day, amount, kind, "Groceries") for day, amount, kind, _ in rows])
    seeded = session.scalars(select(Transaction).order_by(Transaction.id)).all()
    for transaction, row in zip(seeded, rows, strict=True):
        transaction.merchant = row[3]
    session.commit()
    return ids["Groceries"]


def test_the_top_five_merchants_are_named_and_the_rest_summed(db_session: Session) -> None:
    october, november = date(2026, 10, 5), date(2026, 11, 5)
    groceries = _seed_merchants(
        db_session,
        [
            (october, 1000, "purchase", "ALPHA"),
            (october, 250, "purchase", "FOXTROT"),
            (october, 4000, "purchase", "GONE"),  # only in the previous month
            (november, 7000, "purchase", "ALPHA"),
            (november, 6000, "purchase", "BRAVO"),
            (november, 5000, "purchase", "CHARLIE"),
            (november, 4000, "purchase", "ECHO"),  # ties with DELTA: by name
            (november, 4000, "purchase", "DELTA"),
            (november, 300, "purchase", "FOXTROT"),
            (november, 200, "purchase", "GOLF"),
        ],
    )

    report = reporting.spending_report(db_session, month="2026-11", category_id=groceries)

    breakdown = _breakdown(report)
    assert [(r.name, r.colour_index, r.spend_minor, r.change_minor) for r in breakdown.rows] == [
        ("ALPHA", 1, 7000, 6000),
        ("BRAVO", 2, 6000, 6000),
        ("CHARLIE", 3, 5000, 5000),
        ("DELTA", 4, 4000, 4000),
        ("ECHO", 5, 4000, 4000),
        # 500 now against FOXTROT's 250 and GONE's 4000 before.
        ("All other merchants", 13, 500, -3750),
    ]
    assert [(s.label, s.colour_index) for s in _over_time(report).series] == [
        (r.name, r.colour_index) for r in breakdown.rows
    ]
    assert all(r.category_id is None for r in breakdown.rows)
    assert breakdown.positive_count == 7
    assert report.comparison is not None
    assert sum(r.spend_minor for r in breakdown.rows) == report.total_minor
    assert sum(r.change_minor or 0 for r in breakdown.rows) == report.comparison.change_minor


def test_the_other_merchants_stay_last_whatever_their_amount(db_session: Session) -> None:
    day = date(2026, 11, 5)
    groceries = _seed_merchants(
        db_session, [(day, 100, "purchase", f"SHOP {number}") for number in range(12)]
    )

    breakdown = _breakdown(
        reporting.spending_report(db_session, month="2026-11", category_id=groceries)
    )

    assert len(breakdown.rows) == 6
    assert (breakdown.rows[-1].name, breakdown.rows[-1].spend_minor) == ("All other merchants", 700)


def test_five_or_fewer_merchants_have_no_other_row(db_session: Session) -> None:
    day = date(2026, 11, 5)
    groceries = _seed_merchants(
        db_session, [(day, 100, "purchase", f"SHOP {number}") for number in range(5)]
    )

    breakdown = _breakdown(
        reporting.spending_report(db_session, month="2026-11", category_id=groceries)
    )

    assert [r.name for r in breakdown.rows] == [f"SHOP {number}" for number in range(5)]


def test_a_category_of_only_refunds_has_only_the_other_row(db_session: Session) -> None:
    groceries = _seed_merchants(db_session, [(date(2026, 11, 5), 500, "refund", "ALPHA")])

    breakdown = _breakdown(
        reporting.spending_report(db_session, month="2026-11", category_id=groceries)
    )

    assert _rows(breakdown) == [("All other merchants", -500, None, None)]
    assert breakdown.positive_count == 0
    assert breakdown.slices == []


# -- top merchants, what changed and biggest purchases (T053) -------------------------------------


def test_with_no_transactions_there_are_no_reports(db_session: Session) -> None:
    report = reporting.spending_report(db_session, open_rank=1)

    assert (report.top_merchants, report.opened, report.movers, report.biggest) == (
        [],
        None,
        None,
        [],
    )


def test_top_merchants_are_ten_by_spend_then_name_leaving_out_nothing_spent(
    db_session: Session,
) -> None:
    day = date(2026, 11, 5)
    _seed_merchants(
        db_session,
        [
            (day, 2000, "purchase", "BRAVO"),
            (day, 2000, "purchase", "ALPHA"),
            (day, 900, "purchase", "NET ZERO"),
            (day, 900, "refund", "NET ZERO"),
            (day, 100, "refund", "NEGATIVE"),
            (day, 90000, "repayment", "REPAID"),
            *[(day, 1000, "purchase", f"SHOP {number:02d}") for number in range(10)],
            (day, 500, "refund", "ALPHA"),
        ],
    )

    top = reporting.spending_report(db_session, month="2026-11").top_merchants

    assert [m.name for m in top] == ["BRAVO", "ALPHA", *[f"SHOP {n:02d}" for n in range(8)]]
    assert [(m.spend_minor, m.count, m.bar_percent) for m in top[:3]] == [
        (2000, 1, 100),
        (1500, 2, 75),
        (1000, 1, 50),
    ]


def test_a_chosen_category_narrows_the_reports(db_session: Session) -> None:
    ids = _seed(db_session, ROWS)

    report = reporting.spending_report(db_session, month="2026-11", category_id=ids["Shopping"])

    assert [(m.name, m.spend_minor, m.count) for m in report.top_merchants] == [
        ("Example Shop", 5000, 1)
    ]
    assert [(p.amount_minor, p.category_name) for p in report.biggest] == [(5000, "Shopping")]


def test_the_opened_merchant_lists_purchases_and_refunds_newest_first(db_session: Session) -> None:
    ids = _seed(db_session, ROWS)

    report = reporting.spending_report(db_session, month="2026-11", open_rank=1)

    assert report.opened is not None
    assert report.opened.rank == 1
    assert [(r.date.day, r.amount_minor, r.is_refund) for r in report.opened.rows] == [
        (8, 5000, False),
        (6, -3000, True),
        (5, 20000, False),
    ]
    found = reporting.merchant_panel(
        db_session, rank=1, month="2026-11", category_id=ids["Groceries"]
    )
    assert found is not None
    timeframe, panel = found
    assert timeframe.params == (("month", "2026-11"),)
    assert [r.amount_minor for r in panel.rows] == [-3000, 20000]


def test_the_opened_merchant_is_paged_and_the_page_clamped(db_session: Session) -> None:
    day = date(2026, 11, 5)
    _seed_merchants(db_session, [(day, 100 + n, "purchase", "ALPHA") for n in range(51)])

    pages = [
        reporting.spending_report(db_session, month="2026-11", open_rank=1, page=page).opened
        for page in (1, 2, 10**30, -4)
    ]

    assert [(p.pagination.page, len(p.rows)) for p in pages if p] == [
        (1, 50),
        (2, 1),
        (2, 1),
        (1, 50),
    ]
    assert pages[1] is not None
    assert pages[1].rows[0].amount_minor == 100  # the same day: the oldest id last


@pytest.mark.parametrize("rank", [None, 0, -1, 2, 10**30])
def test_an_unknown_rank_opens_nothing(db_session: Session, rank: int | None) -> None:
    _seed_merchants(db_session, [(date(2026, 11, 5), 100, "purchase", "ALPHA")])

    assert reporting.spending_report(db_session, month="2026-11", open_rank=rank).opened is None
    if rank is not None:
        assert reporting.merchant_panel(db_session, rank=rank, month="2026-11") is None


def test_what_changed_compares_the_merchants_of_both_timeframes(db_session: Session) -> None:
    _seed_merchants(
        db_session,
        [
            (date(2026, 8, 5), 100, "purchase", "GONE"),
            (date(2026, 9, 5), 100, "purchase", "GONE"),
            (date(2026, 10, 5), 4000, "purchase", "GONE"),
            (date(2026, 8, 5), 100, "purchase", "ARRIVED"),
            (date(2026, 9, 5), 100, "purchase", "ARRIVED"),
            (date(2026, 11, 5), 700, "purchase", "ARRIVED"),
        ],
    )

    changed = reporting.spending_report(db_session, month="2026-11").movers

    assert changed is not None
    assert [(m.name, m.change_minor) for m in changed.risen] == [("ARRIVED", 700)]
    assert [(m.name, m.change_minor) for m in changed.fallen] == [("GONE", -4000)]


def test_an_empty_timeframe_after_a_spending_one_lists_what_fell(db_session: Session) -> None:
    _seed(
        db_session,
        [
            *ROWS,
            (date(2026, 10, 5), 100, "purchase", "Groceries"),  # a third month: regular
            (date(2027, 2, 1), 100, "purchase", "Groceries"),
        ],
    )

    after_spending = reporting.spending_report(db_session, month="2026-12")
    after_nothing = reporting.spending_report(db_session, month="2027-01")

    assert after_spending.movers is not None
    assert after_spending.movers.risen == []
    assert [m.change_minor for m in after_spending.movers.fallen] == [-22000]
    assert after_nothing.comparison is not None
    assert after_nothing.movers is None


def test_all_time_has_no_what_changed(db_session: Session) -> None:
    _seed(db_session, ROWS)

    assert reporting.spending_report(db_session, month="all").movers is None


# -- changes in regular spending (T056) -----------------------------------------------------------


def _monthly(merchant: str, months: range, amount: int = 100) -> list[MerchantSeed]:
    """A purchase on the 5th of each of these months of 2026."""
    return [(date(2026, month, 5), amount, "purchase", merchant) for month in months]


def _changed(session: Session, **asked: str) -> tuple[list[str], list[str]]:
    """The names listed as risen and as fallen."""
    found = reporting.spending_report(session, **asked).movers  # type: ignore[arg-type]  # str only
    assert found is not None
    return [m.name for m in found.risen], [m.name for m in found.fallen]


@pytest.mark.parametrize(
    ("earlier", "listed"),
    [
        ([], False),  # November alone
        ([(date(2026, 9, 5), "purchase")], False),  # two months
        ([(date(2026, 9, 5), "purchase"), (date(2026, 8, 5), "purchase")], True),
        ([(date(2026, 9, 5), "purchase"), (date(2026, 9, 6), "purchase")], False),
        ([(date(2026, 9, 5), "purchase"), (date(2026, 8, 5), "refund")], False),
        ([(date(2026, 9, 5), "purchase"), (date(2026, 8, 5), "repayment")], False),
        ([(date(2026, 9, 5), "purchase"), (date(2025, 12, 1), "purchase")], True),  # 12th month
        ([(date(2026, 9, 5), "purchase"), (date(2025, 11, 30), "purchase")], False),  # 13th
    ],
)
def test_a_regular_merchant_has_purchases_in_three_months_of_twelve(
    db_session: Session, earlier: list[tuple[date, str]], listed: bool
) -> None:
    _seed_merchants(
        db_session,
        [
            (date(2025, 11, 1), 100, "purchase", "OTHER"),  # the data starts early enough
            (date(2026, 11, 5), 700, "purchase", "ALPHA"),
            *[(day, 100, kind, "ALPHA") for day, kind in earlier],
        ],
    )

    assert _changed(db_session, month="2026-11") == (["ALPHA"] if listed else [], [])


def test_a_hidden_purchase_does_not_make_a_merchant_regular(db_session: Session) -> None:
    _seed_merchants(
        db_session, [*_monthly("ALPHA", range(9, 11)), *_monthly("ALPHA", range(11, 12), 700)]
    )
    first = db_session.scalars(select(Transaction.id).order_by(Transaction.id)).first()
    assert first is not None
    assert _changed(db_session, month="2026-11") == (["ALPHA"], [])

    hidden.hide(db_session, [first])  # September

    assert _changed(db_session, month="2026-11") == ([], [])


@pytest.mark.parametrize(
    "asked",
    [{"week": "2026-11-02"}, {"date_from": "2026-11-01", "date_to": "2026-11-07"}],
)
def test_purchases_later_in_the_end_month_count(db_session: Session, asked: dict[str, str]) -> None:
    _seed_merchants(
        db_session,
        [
            (date(2026, 8, 5), 100, "purchase", "ALPHA"),
            (date(2026, 11, 2), 700, "purchase", "BRAVO"),
            (date(2026, 9, 5), 100, "purchase", "BRAVO"),
            (date(2026, 8, 5), 100, "purchase", "BRAVO"),
            (date(2026, 11, 25), 100, "purchase", "ALPHA"),  # after the week and the range
            (date(2026, 10, 27), 400, "purchase", "ALPHA"),  # in the week and range before
        ],
    )

    assert _changed(db_session, **asked) == (["BRAVO"], ["ALPHA"])


def test_only_regular_merchants_take_the_five_places(db_session: Session) -> None:
    risers = [
        row
        for number in range(1, 7)
        for row in [
            *_monthly(f"SHOP {number}", range(8, 10)),
            (date(2026, 11, 5), 100 * number, "purchase", f"SHOP {number}"),
        ]
    ]
    _seed_merchants(
        db_session,
        [
            *risers,
            (date(2026, 10, 5), 90000, "purchase", "ONE OFF BEFORE"),
            (date(2026, 11, 5), 90000, "purchase", "ONE OFF NOW"),
        ],
    )

    assert _changed(db_session, month="2026-11") == (
        [f"SHOP {number}" for number in range(6, 1, -1)],
        [],
    )


def test_other_categories_make_a_merchant_regular_but_add_no_amount(db_session: Session) -> None:
    ids = _seed(
        db_session,
        [
            (date(2026, 9, 5), 100, "purchase", "Groceries"),
            (date(2026, 10, 5), 100, "purchase", "Groceries"),
            (date(2026, 11, 5), 700, "purchase", "Shopping"),
            (date(2026, 11, 6), 9000, "purchase", "Groceries"),
        ],
    )

    found = reporting.spending_report(
        db_session, month="2026-11", category_id=ids["Shopping"]
    ).movers

    assert found is not None
    [shop] = found.risen
    assert (shop.name, shop.before_minor, shop.now_minor) == ("Example Shop", 0, 700)
    assert found.fallen == []


def test_an_empty_timeframe_after_only_one_off_spending_still_has_the_panel(
    db_session: Session,
) -> None:
    _seed_merchants(
        db_session,
        [(date(2026, 10, 5), 500, "purchase", "ALPHA"), (date(2027, 1, 5), 500, "purchase", "B")],
    )

    assert _changed(db_session, month="2026-11") == ([], [])
    assert reporting.spending_report(db_session, month="2026-12").movers is None


def test_biggest_purchases_are_ten_by_amount_then_date_then_id(db_session: Session) -> None:
    _seed_merchants(
        db_session,
        [
            (date(2026, 11, 2), 500, "purchase", "EARLIER"),
            (date(2026, 11, 3), 500, "purchase", "LATER FIRST"),
            (date(2026, 11, 3), 500, "purchase", "LATER SECOND"),
            (date(2026, 11, 4), 90000, "refund", "REFUNDED"),
            (date(2026, 11, 4), 90000, "repayment", "REPAID"),
            *[(date(2026, 11, 1), 100 + n, "purchase", "SMALL") for n in range(9)],
        ],
    )
    for number, transaction in enumerate(
        db_session.scalars(select(Transaction).order_by(Transaction.id))
    ):
        transaction.original_description = f"ROW {number}"
    db_session.commit()

    biggest = reporting.spending_report(db_session, month="2026-11").biggest

    assert [p.description for p in biggest[:4]] == ["ROW 2", "ROW 1", "ROW 0", "ROW 13"]
    assert len(biggest) == 10
    assert biggest[-1].amount_minor == 102
