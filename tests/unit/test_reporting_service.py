"""The Reporting page's service (ADR-014), against a real migrated SQLite database."""

from datetime import UTC, date, datetime

from sqlalchemy import select

from spend_tracker.db.models import Category, ImportBatch, Transaction
from spend_tracker.services import auth, reporting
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
