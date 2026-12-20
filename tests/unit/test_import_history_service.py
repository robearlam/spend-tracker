"""Import history and delete-an-import against a real migrated SQLite database."""

import logging
from datetime import UTC, date, datetime

import pytest
from sqlalchemy import func, select

from spend_tracker.db.models import (
    Category,
    ImportBatch,
    LearnedRule,
    MerchantAlias,
    StatementLayout,
    Transaction,
)
from spend_tracker.domain.errors import ImportNotFoundError
from spend_tracker.services import auth, imports
from spend_tracker.services.session import Session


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


def _batch(
    session: Session,
    *,
    created: datetime,
    files: list[str],
    imported: int = 0,
    duplicates: int = 0,
    period: tuple[date, date] | None = None,
) -> int:
    batch = ImportBatch(
        created_at=created,
        file_names=files,
        period_start=period[0] if period else None,
        period_end=period[1] if period else None,
        imported_count=imported,
        duplicate_count=duplicates,
    )
    session.add(batch)
    session.commit()
    return batch.id


def _category_id(session: Session, name: str = "Other") -> int:
    return session.scalars(select(Category.id).where(Category.name == name)).one()


def _add_transactions(
    session: Session, batch_id: int, count: int, *, note: str | None = None
) -> None:
    other = _category_id(session)
    for index in range(count):
        day = date(2026, 11, 1 + index)
        session.add(
            Transaction(
                original_date=day,
                original_amount_minor=1000 + index,
                original_description=f"EXAMPLE SHOP {index}",
                original_type="purchase",
                date=day,
                amount_minor=1000 + index,
                type="purchase",
                merchant="Example Shop",
                category_id=other,
                note=note,
                edited=note is not None,
                categorised_by="none",
                reviewed=False,
                import_batch_id=batch_id,
            )
        )
    session.commit()


def _transaction_count(session: Session) -> int:
    return int(session.scalar(select(func.count(Transaction.id))) or 0)


def test_import_history_newest_first_with_batch_counts(db_session: Session) -> None:
    older = _batch(
        db_session,
        created=datetime(2026, 12, 1, 9, 0, tzinfo=UTC),
        files=["a.pdf"],
        imported=7,
        duplicates=0,
        period=(date(2026, 11, 1), date(2026, 11, 30)),
    )
    same_time_later_id = _batch(
        db_session,
        created=datetime(2026, 12, 5, 9, 0, tzinfo=UTC),
        files=["b.pdf", "c.pdf"],
        imported=3,
        duplicates=1,
    )
    newest = _batch(
        db_session, created=datetime(2026, 12, 5, 9, 0, tzinfo=UTC), files=["d.pdf"], imported=1
    )
    # The saved counts are shown even when the live transactions differ.
    _add_transactions(db_session, older, 2)

    history = imports.import_history(db_session)

    assert [item.batch_id for item in history] == [newest, same_time_later_id, older]
    last = history[2]
    assert last.file_names == ("a.pdf",)
    assert last.period == (date(2026, 11, 1), date(2026, 11, 30))
    assert (last.imported_count, last.duplicate_count) == (7, 0)
    assert history[1].file_names == ("b.pdf", "c.pdf")
    assert history[1].period is None
    assert history[1].duplicate_count == 1


def test_import_history_is_empty_without_imports(db_session: Session) -> None:
    assert imports.import_history(db_session) == []


def test_get_delete_import_prompt_counts_live_transactions(db_session: Session) -> None:
    batch = _batch(
        db_session, created=datetime(2026, 12, 1, tzinfo=UTC), files=["a.pdf"], imported=3
    )
    _add_transactions(db_session, batch, 2)

    prompt = imports.get_delete_import_prompt(db_session, batch)

    assert prompt.transaction_count == 2
    assert prompt.file_names == ("a.pdf",)
    assert prompt.created_at == datetime(2026, 12, 1, tzinfo=UTC)


def test_get_delete_import_prompt_unknown_raises(db_session: Session) -> None:
    with pytest.raises(ImportNotFoundError) as caught:
        imports.get_delete_import_prompt(db_session, 99)
    assert caught.value.message == "That import doesn't exist"


def test_delete_import_returns_count(db_session: Session) -> None:
    batch = _batch(db_session, created=datetime(2026, 12, 1, tzinfo=UTC), files=["a.pdf"])
    _add_transactions(db_session, batch, 4)

    assert imports.delete_import(db_session, batch) == 4
    assert imports.import_history(db_session) == []


def test_delete_import_removes_only_its_transactions(db_session: Session) -> None:
    doomed = _batch(db_session, created=datetime(2026, 12, 1, tzinfo=UTC), files=["a.pdf"])
    kept = _batch(db_session, created=datetime(2026, 12, 2, tzinfo=UTC), files=["b.pdf"])
    _add_transactions(db_session, doomed, 3)
    _add_transactions(db_session, kept, 2)

    imports.delete_import(db_session, doomed)

    assert _transaction_count(db_session) == 2
    remaining = db_session.scalars(select(Transaction.import_batch_id)).all()
    assert set(remaining) == {kept}
    assert [item.batch_id for item in imports.import_history(db_session)] == [kept]


def test_delete_import_keeps_rules_aliases_categories_layouts(db_session: Session) -> None:
    batch = _batch(db_session, created=datetime(2026, 12, 1, tzinfo=UTC), files=["a.pdf"])
    _add_transactions(db_session, batch, 2, note="a note")
    gifts = _category_id(db_session, "Gifts & Charity")
    db_session.add(
        LearnedRule(
            kind="merchant",
            value="EXAMPLE SHOP",
            category_id=gifts,
            created_at=datetime(2026, 12, 1, tzinfo=UTC),
        )
    )
    db_session.add(
        MerchantAlias(
            source_key="EXAMPLE SHOP",
            target_name="Example Store",
            created_at=datetime(2026, 12, 1, tzinfo=UTC),
        )
    )
    db_session.add(StatementLayout(signature="date|desc|amount", date_choice="later"))
    db_session.commit()
    categories_before = db_session.scalar(select(func.count(Category.id)))

    imports.delete_import(db_session, batch)

    assert _transaction_count(db_session) == 0
    assert db_session.scalar(select(func.count(LearnedRule.id))) == 1
    assert db_session.scalar(select(func.count(MerchantAlias.id))) == 1
    assert db_session.scalar(select(func.count(StatementLayout.id))) == 1
    assert db_session.scalar(select(func.count(Category.id))) == categories_before


def test_delete_import_unknown_raises(db_session: Session) -> None:
    with pytest.raises(ImportNotFoundError):
        imports.delete_import(db_session, 99)


def test_delete_import_logs_counts_only(
    db_session: Session, caplog: pytest.LogCaptureFixture
) -> None:
    batch = _batch(db_session, created=datetime(2026, 12, 1, tzinfo=UTC), files=["secret-name.pdf"])
    _add_transactions(db_session, batch, 2)

    with caplog.at_level(logging.INFO):
        imports.delete_import(db_session, batch)

    messages = [record.getMessage() for record in caplog.records]
    assert f"Import deleted: batch {batch}, 2 transactions" in messages
    joined = " ".join(messages)
    assert "secret-name" not in joined
    assert "EXAMPLE SHOP" not in joined
