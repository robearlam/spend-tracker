"""Bulk transaction rows for integration tests that need many categories or many rows.

Acceptance tests never use this (they import real statements); route and performance tests may
insert ORM rows straight into the running app's database.
"""

from collections.abc import Iterable
from datetime import UTC, date, datetime

from sqlalchemy import insert, select

from spend_tracker.db.models import Category, ImportBatch, Transaction
from tests.support.site import Site

# (date, merchant, amount_minor, type, category name)
RowSpec = tuple[date, str, int, str, str]


def insert_rows(site: Site, rows: Iterable[RowSpec]) -> None:
    """Insert ``rows`` as one import batch into ``site``'s app (the account must exist)."""
    specs = list(rows)
    factory = site.client.app.state.session_factory  # type: ignore[attr-defined]  # Starlette state
    with factory() as session:
        categories = {
            name: category_id
            for category_id, name in session.execute(select(Category.id, Category.name))
        }
        batch = ImportBatch(
            created_at=datetime(2026, 12, 1, tzinfo=UTC),
            file_names=["rows.pdf"],
            imported_count=len(specs),
            duplicate_count=0,
        )
        session.add(batch)
        session.flush()
        session.execute(
            insert(Transaction),
            [
                {
                    "original_date": day,
                    "original_amount_minor": amount,
                    "original_description": merchant,
                    "original_type": kind,
                    "date": day,
                    "amount_minor": amount,
                    "type": kind,
                    "merchant": merchant,
                    "category_id": categories[category],
                    "note": None,
                    "edited": False,
                    "categorised_by": "none",
                    "reviewed": False,
                    "import_batch_id": batch.id,
                }
                for day, merchant, amount, kind, category in specs
            ],
        )
        session.commit()
