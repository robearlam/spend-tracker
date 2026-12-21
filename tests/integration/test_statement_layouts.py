"""Stored statement layouts: a race-safe upsert and forgetting a layout."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import func, select

from spend_tracker.db.engine import SessionFactory, make_engine
from spend_tracker.db.migrate import upgrade_head
from spend_tracker.db.models import StatementLayout
from spend_tracker.db.repositories import layouts

SIGNATURE = "date description amount balance"


@pytest.fixture
def factory(tmp_path: Path) -> Iterator[SessionFactory]:
    engine = make_engine(tmp_path / "layouts" / "test.db")
    upgrade_head(engine)
    yield SessionFactory(engine)
    engine.dispose()


def _row_count(factory: SessionFactory) -> int:
    with factory() as session:
        return session.scalar(select(func.count()).select_from(StatementLayout)) or 0


def test_two_sessions_upserting_one_signature_leave_one_row(factory: SessionFactory) -> None:
    with factory() as first, factory() as second:
        # Both look before either writes, which is the race the old read-then-insert lost.
        assert layouts.find_by_signature(first, SIGNATURE) is None
        assert layouts.find_by_signature(second, SIGNATURE) is None
        layouts.upsert(first, SIGNATURE, "later", None)
        first.commit()
        layouts.upsert(second, SIGNATURE, None, False)
        second.commit()

    assert _row_count(factory) == 1
    with factory() as session:
        stored = layouts.find_by_signature(session, SIGNATURE)
        assert stored is not None
        assert (stored.date_choice, stored.has_balance_column) == ("later", False)


def test_a_field_passed_as_none_keeps_the_stored_value(factory: SessionFactory) -> None:
    with factory() as session:
        layouts.upsert(session, SIGNATURE, "earlier", True)
        session.commit()
        layouts.upsert(session, SIGNATURE, None, None)
        session.commit()
        stored = layouts.find_by_signature(session, SIGNATURE)
        assert stored is not None
        assert (stored.date_choice, stored.has_balance_column) == ("earlier", True)
        layouts.upsert(session, SIGNATURE, "later", None)
        session.commit()
        stored = layouts.find_by_signature(session, SIGNATURE)
        assert stored is not None
        assert (stored.date_choice, stored.has_balance_column) == ("later", True)


def test_delete_by_signature_removes_only_that_layout(factory: SessionFactory) -> None:
    with factory() as session:
        layouts.upsert(session, SIGNATURE, "later", None)
        layouts.upsert(session, "date description amount", None, False)
        session.commit()
        layouts.delete_by_signature(session, SIGNATURE)
        session.commit()
        assert layouts.find_by_signature(session, SIGNATURE) is None
        assert layouts.find_by_signature(session, "date description amount") is not None
        layouts.delete_by_signature(session, SIGNATURE)  # nothing stored: no error
        session.commit()
