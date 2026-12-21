"""The CSV export service against a real migrated SQLite database."""

import csv
import io
import logging
from datetime import UTC, date, datetime

import pytest
from sqlalchemy import select

from spend_tracker.db.models import Category, ImportBatch, Transaction
from spend_tracker.domain.export import CSV_HEADER
from spend_tracker.services import auth
from spend_tracker.services import export as export_service
from spend_tracker.services.session import Session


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


def _add(session: Session, batch: int, day: date, description: str, amount_minor: int) -> None:
    other = session.scalars(select(Category.id).where(Category.name == "Other")).one()
    session.add(
        Transaction(
            original_date=day,
            original_amount_minor=amount_minor,
            original_description=description,
            original_type="purchase",
            date=day,
            amount_minor=amount_minor,
            type="purchase",
            merchant="Example Shop",
            category_id=other,
            note=None,
            edited=False,
            categorised_by="none",
            reviewed=False,
            import_batch_id=batch,
        )
    )


def _rows(chunks: list[str]) -> list[list[str]]:
    return list(csv.reader(io.StringIO("".join(chunks).removeprefix("\ufeff"))))


def test_the_first_chunk_is_the_header_with_a_byte_order_mark(
    db_session: Session, batch_id: int
) -> None:
    chunks = list(export_service.transactions_csv(db_session))
    assert chunks[0].startswith("\ufeff")
    assert _rows(chunks) == [list(CSV_HEADER)]


def test_rows_are_ordered_by_date_then_id(db_session: Session, batch_id: int) -> None:
    _add(db_session, batch_id, date(2026, 11, 5), "EXAMPLE LATER", 100)
    _add(db_session, batch_id, date(2026, 11, 2), "EXAMPLE FIRST", 200)
    _add(db_session, batch_id, date(2026, 11, 2), "EXAMPLE SECOND", 300)
    db_session.commit()

    rows = _rows(list(export_service.transactions_csv(db_session)))

    assert [row[2] for row in rows[1:]] == ["EXAMPLE FIRST", "EXAMPLE SECOND", "EXAMPLE LATER"]


def test_more_than_one_chunk_yields_every_row_once(db_session: Session, batch_id: int) -> None:
    count = export_service.EXPORT_CHUNK_ROWS + 1
    for index in range(count):
        _add(db_session, batch_id, date(2026, 11, 1 + index % 28), f"EXAMPLE SHOP {index}", 100)
    db_session.commit()

    chunks = list(export_service.transactions_csv(db_session))

    assert len(chunks) == 3  # header, a full chunk, the last row
    rows = _rows(chunks)
    assert len(rows) == count + 1
    assert len({row[0] for row in rows[1:]}) == count


def test_export_logs_count_only(
    db_session: Session, batch_id: int, caplog: pytest.LogCaptureFixture
) -> None:
    _add(db_session, batch_id, date(2026, 11, 2), "EXAMPLE SECRET SHOP", 12345)
    db_session.commit()

    with caplog.at_level(logging.INFO):
        list(export_service.transactions_csv(db_session))

    messages = [record.getMessage() for record in caplog.records]
    assert "CSV export: 1 transactions" in messages
    joined = " ".join(messages)
    assert "SECRET" not in joined
    assert "123.45" not in joined
