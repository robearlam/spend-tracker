"""The equivalence test of ADR-011: rows hidden in one database and deleted in another give the
same result from every visible-only read.

Each hidden row is there to make a particular query matter; its comment says which. A new
visible-only read of ``transaction`` is added to ``_snapshot``.
"""

from collections.abc import Iterator
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from spend_tracker.app import create_app
from spend_tracker.config import Settings
from spend_tracker.db.models import Category, Flag, ImportBatch, Transaction
from spend_tracker.db.repositories import insights as insight_queries
from spend_tracker.db.repositories import reports as report_queries
from spend_tracker.domain.thresholds import REGULAR_MERCHANT_MONTHS
from spend_tracker.services import (
    budgets,
    bulk,
    export,
    hidden,
    imports,
    insights,
    reporting,
    reports,
    review,
    settings,
    transactions,
)
from spend_tracker.services.session import Session
from tests.fakes.clock import FakeClock
from tests.support.builders import Builders, Row
from tests.support.site import Site

MONTHS = ["2025-09", *[f"2026-{month:02d}" for month in range(1, 13)]]

# (row, hidden)
Seed = tuple[Row, bool]


def _monthly(months: range, day: int, description: str, amount: str) -> list[Seed]:
    return [((f"2026-{month:02d}-{day:02d}", description, amount), False) for month in months]


SEEDS: list[list[Seed]] = [
    [
        # The earliest row: only with it does February 2026 have three months of history.
        (("2025-09-02", "EXAMPLE FERRY", "12.00"), True),
        *_monthly(range(1, 12), 3, "WOOLWORTHS 1234 SYDNEY", "50.00"),
        # Large purchases that raise the category's median.
        *[((f"2026-05-{day}", "WOOLWORTHS 1234 SYDNEY", "900.00"), True) for day in range(11, 25)],
        # A merchant's earlier first payment.
        (("2026-03-14", "EXAMPLE FURNITURE", "300.00"), True),
        # A recurring series whose latest charge changed price.
        *_monthly(range(7, 11), 8, "NETFLIX.COM", "16.99"),
        (("2026-11-08", "NETFLIX.COM", "22.99"), True),
        # The only selected-month charge of an otherwise recurring merchant.
        *_monthly(range(8, 11), 9, "SPOTIFY", "13.99"),
        (("2026-11-09", "SPOTIFY", "13.99"), True),
        # A recurring merchant's first charge: without it the subscription is new.
        (("2026-05-12", "EXAMPLE GYM", "30.00"), True),
        *_monthly(range(9, 12), 12, "EXAMPLE GYM", "30.00"),
    ],
    [
        # A month whose only row is hidden, and the latest one.
        (("2026-12-01", "EXAMPLE KIOSK", "7.00"), True),
        *[((f"2026-11-{day:02d}", "EXAMPLE COFFEE CART", "6.00"), False) for day in range(10, 17)],
        # With the seven above, frequent small purchases; without them too few.
        (("2026-11-17", "EXAMPLE COFFEE CART", "6.00"), True),
        (("2026-11-18", "EXAMPLE COFFEE CART", "6.00"), True),
        # A fee line, a refund and a repayment.
        (("2026-10-15", "LATE FEE", "25.00"), True),
        (("2026-11-19", "EXAMPLE HARDWARE", "-40.00"), True),
        (("2026-11-20", "PAYMENT - THANK YOU", "-500.00"), True),
        # One member of a two-row review group, and a flagged uncategorised row on its own.
        (("2026-11-21", "EXAMPLE PROVIDORE", "18.00"), True),
        (("2026-11-22", "EXAMPLE PROVIDORE", "19.00"), False),
        (("2026-11-23", "EXAMPLE CURIOS", "33.00"), True),
        # A row in the budgeted category.
        (("2026-11-24", "WOOLWORTHS 1234 SYDNEY", "600.00"), True),
        # Two visible months: a regular merchant only if the hidden row counts.
        *_monthly(range(8, 10), 16, "EXAMPLE NEWSAGENT", "9.00"),
        (("2026-10-16", "EXAMPLE NEWSAGENT", "9.00"), True),
        (("2026-11-25", "EXAMPLE BOOKSHOP", "20.00"), False),  # stays last: ids must not be reused
    ],
]

FURTHER: list[Row] = [
    ("2026-02-10", "EXAMPLE PIANO TUNER", "400.00"),  # history only counting the earliest row
    ("2026-11-26", "EXAMPLE FURNITURE", "500.00"),  # new only without the earlier payment
    ("2026-12-09", "NETFLIX.COM", "22.99"),  # a price change only without November's charge
    ("2026-11-27", "WOOLWORTHS 1234 SYDNEY", "210.00"),  # unusual only without the large ones
]


@pytest.fixture
def other_client(tmp_path: Path, fake_clock: FakeClock) -> Iterator[TestClient]:
    app = create_app(Settings(data_dir=tmp_path / "other"), clock=fake_clock)
    with TestClient(app) as client:
        yield client


def _seed(site: Site, directory: Path) -> Builders:
    directory.mkdir()
    builders = Builders(site, directory)
    site.start()
    for seeds in SEEDS:
        builders.import_rows([row for row, _ in seeds])
    site.set_budget("Groceries", "700")
    [hardware] = [row for row in site.transactions() if row.description == "EXAMPLE HARDWARE"]
    site.edit_transaction(hardware, category="Shopping")
    return builders


def _sessions(site: Site) -> Session:
    factory = site.client.app.state.session_factory  # type: ignore[attr-defined]  # Starlette state
    session: Session = factory()
    return session


def _ids_to_hide(session: Session) -> list[int]:
    ids = []
    for seeds in SEEDS:
        for (day, description, _), is_hidden in seeds:
            if not is_hidden:
                continue
            [found] = [
                row.id
                for row in session.scalars(
                    select(Transaction).where(Transaction.original_description == description)
                )
                if row.date.isoformat() == day
            ]
            ids.append(found)
    return ids


def _headline(session: Session) -> dict[str, Any]:
    return {
        "dashboard": reports.monthly_dashboard(session, month=None, search="", category_id=None),
        "insights": insights.insights_for_month(session, "2026-11", suggest=True),
        "csv": "".join(export.transactions_csv(session)),
    }


def _snapshot(session: Session) -> dict[str, Any]:
    """Every visible-only read."""
    groceries = session.scalars(select(Category.id).where(Category.name == "Groceries")).one()
    found: dict[str, Any] = {}
    for month in [*MONTHS, "all"]:
        found[f"list {month}"] = transactions.list_transactions(
            session, month=month, search="", category_id=None, kind=None, page=1
        )
    for name, search, category_id, kind in (
        ("search", "example", None, None),
        ("category", "", groceries, None),
        ("type", "", None, "purchase"),
    ):
        found[name] = transactions.list_transactions(
            session, month="all", search=search, category_id=category_id, kind=kind, page=1
        )
    # Week, year and custom views: rows, totals and where the timeframe controls lead. The empty
    # December week and the range after the data depend on which dates are visible.
    for name, week, year, date_from, date_to in (
        ("week", "2026-11-16", None, None, None),
        ("latest week", "latest", None, None, None),
        ("year", None, "2026", None, None),
        ("first year", None, "2025", None, None),
        ("custom", None, None, "2026-11-01", "2026-11-21"),
        ("custom after the data", None, None, "2026-12-01", "2026-12-31"),
    ):
        found[name] = transactions.list_transactions(
            session,
            month=None,
            search="",
            category_id=None,
            kind=None,
            page=1,
            week=week,
            year=year,
            date_from=date_from,
            date_to=date_to,
        )
    # The Reporting page's totals, comparisons, chart, breakdown (spend and count by category or
    # merchant), top merchants and the first one's transactions, what changed, biggest purchases
    # and timeframe controls.
    for name, asked_month, week, year, date_from, date_to, category_id in (
        ("report december", "2026-12", None, None, None, None, None),
        ("report november", "2026-11", None, None, None, None, None),
        ("report week", None, "2026-11-16", None, None, None, None),
        ("report year", None, None, "2026", None, None, None),
        ("report all time", "all", None, None, None, None, None),
        ("report after the data", None, None, None, "2026-12-01", "2026-12-31", None),
        ("report category", "2026-11", None, None, None, None, groceries),
        ("report category all time", "all", None, None, None, None, groceries),
    ):
        found[name] = reporting.spending_report(
            session,
            category_id=category_id,
            month=asked_month,
            week=week,
            year=year,
            date_from=date_from,
            date_to=date_to,
            open_rank=1,
        )
    # The merchants behind a category increase: the seed need not produce one, so read it directly.
    found["category merchants"] = sorted(
        insight_queries.category_merchant_spend_by_month(
            session,
            date(2025, 1, 1),
            date(2027, 1, 1),
            session.scalars(select(Category.id)).all(),
        )
    )
    found["regular merchants"] = sorted(
        report_queries.regular_merchants(
            session, date(2025, 1, 1), date(2026, 12, 31), REGULAR_MERCHANT_MONTHS
        )
    )
    found["newest editable"] = transactions.newest_editable_id(session)
    chosen: str | None
    for chosen in [*MONTHS, None]:
        found[f"dashboard {chosen}"] = reports.monthly_dashboard(
            session, month=chosen, search="", category_id=None
        )
        found[f"insights {chosen}"] = insights.insights_for_month(session, chosen, suggest=True)
        found[f"top {chosen}"] = insights.top_recommendations(session, chosen)
    for month in MONTHS:
        found[f"suggest {month}"] = budgets.suggest_budgets(session, month)
    found["review"] = review.review_items(session, "AUD", 1)
    position = review.LoadPosition(date(2026, 11, 22), 10**9)
    found["review after"] = review.review_items(session, "AUD", 2, after=position)
    found["review snapshot"] = review.page_snapshot(session)
    found["unreviewed"] = review.unreviewed_count(session)
    found["settings"] = settings.get_settings(session)
    for batch_id in session.scalars(select(ImportBatch.id).order_by(ImportBatch.id)):
        found[f"summary {batch_id}"] = imports.get_import_summary(session, batch_id)
        found[f"flags {batch_id}"] = review.batch_flag_summary(session, batch_id)
    found["csv"] = "".join(export.transactions_csv(session))
    return found


def _new_batch_flags(session: Session) -> list[tuple[int, str, dict[str, int | str]]]:
    newest = session.scalars(select(ImportBatch.id).order_by(ImportBatch.id.desc())).first()
    rows = session.execute(
        select(Flag.transaction_id, Flag.code, Flag.params)
        .join(Transaction, Transaction.id == Flag.transaction_id)
        .where(Transaction.import_batch_id == newest)
        .order_by(Flag.transaction_id, Flag.code)
    )
    return [(row[0], row[1], row[2]) for row in rows]


def _assert_same(first: dict[str, Any], second: dict[str, Any]) -> None:
    assert first.keys() == second.keys()
    for key in first:
        assert first[key] == second[key], key


def test_hidden_rows_read_like_deleted_rows(
    site: Site,
    other_client: TestClient,
    app_factory: Any,
    fake_clock: FakeClock,
    tmp_path: Path,
) -> None:
    other = Site(other_client, app_factory, fake_clock, tmp_path / "other")
    builders = _seed(site, tmp_path / "seed-hidden")
    other_builders = _seed(other, tmp_path / "seed-deleted")

    with _sessions(site) as session:
        ids = _ids_to_hide(session)
        untouched = _headline(session)
        hidden.hide(session, ids)
    with _sessions(other) as session:
        assert _ids_to_hide(session) == ids
        for transaction_id in ids:
            transactions.delete_transaction(session, transaction_id)

    with _sessions(site) as first, _sessions(other) as second:
        headline = _headline(first)
        for key in untouched:
            assert headline[key] != untouched[key], key
        snapshot = _snapshot(first)
        # Otherwise the breakdown would be compared empty against empty.
        for name in ("report november", "report category"):
            assert snapshot[name].breakdown.rows, name
        november = snapshot["report november"]
        assert november.top_merchants
        assert november.biggest
        assert november.opened.rows
        assert november.movers.risen or november.movers.fallen
        assert snapshot["regular merchants"]
        _assert_same(snapshot, _snapshot(second))

    builders.import_rows(FURTHER)
    other_builders.import_rows(FURTHER)

    with _sessions(site) as first, _sessions(other) as second:
        flagged = _new_batch_flags(first)
        assert flagged == _new_batch_flags(second)
        codes = {code for _, code, _ in flagged}
        # Otherwise the further statement proves nothing about the checks.
        assert {"new_merchant", "price_change", "unusual_amount"} <= codes
        _assert_same(_snapshot(first), _snapshot(second))

    # Selecting all matching covers what is visible: the same rows in both databases.
    with _sessions(site) as first, _sessions(other) as second:
        assert _bulk_assign(first) == _bulk_assign(second)
        _assert_same(_headline(first), _headline(second))
        _assert_same(_snapshot(first), _snapshot(second))


def _bulk_assign(session: Session) -> bulk.BulkResult | None:
    """Put everything listed under All time into Shopping."""
    shopping = session.scalars(select(Category.id).where(Category.name == "Shopping")).one()
    listed = transactions.list_transactions(
        session, month="all", search="", category_id=None, kind=None, page=1
    )
    selection = bulk.BulkSelection(
        ids=(),
        all_matching=True,
        date_from="",
        date_to="",
        search="",
        category="",
        kind="",
        total=str(listed.pagination.total),
    )
    return bulk.assign_category(session, selection, str(shopping))
