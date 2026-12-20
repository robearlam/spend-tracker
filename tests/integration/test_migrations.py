"""Migrations apply to an empty database and leave no difference from the models."""

from pathlib import Path

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext

from spend_tracker.db.engine import make_engine
from spend_tracker.db.migrate import upgrade_head
from spend_tracker.db.models import Base


def test_upgrade_head_matches_the_models(tmp_path: Path) -> None:
    engine = make_engine(tmp_path / "test.db")
    upgrade_head(engine)
    with engine.connect() as connection:
        context = MigrationContext.configure(connection)
        assert compare_metadata(context, Base.metadata) == []
    engine.dispose()


def test_upgrade_head_can_run_twice(tmp_path: Path) -> None:
    engine = make_engine(tmp_path / "test.db")
    upgrade_head(engine)
    upgrade_head(engine)
    engine.dispose()
