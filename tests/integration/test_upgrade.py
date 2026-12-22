"""Starting a newer version on an older data directory migrates it and keeps the data."""

from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import Engine, inspect, text

from spend_tracker.config import Settings
from spend_tracker.db.engine import make_engine
from spend_tracker.db.migrate import MIGRATIONS_DIR
from tests.conftest import AppFactory

OLD_REVISION = "0004"


def _config() -> Config:
    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS_DIR))
    return config


def _upgrade_to(engine: Engine, revision: str) -> None:
    config = _config()
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, revision)


def _insert_one_transaction(engine: Engine) -> None:
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO category (id, name, name_key, colour_index, sort_order, is_other)"
                " VALUES (1, 'Other', 'other', 1, 1, 1)"
            )
        )
        connection.execute(
            text(
                "INSERT INTO import_batch (id, created_at, file_names, imported_count,"
                " duplicate_count) VALUES (1, '2026-11-01 00:00:00', '[]', 1, 0)"
            )
        )
        connection.execute(
            text(
                'INSERT INTO "transaction" (id, original_date, original_amount_minor,'
                " original_description, original_type, date, amount_minor, type, merchant,"
                " category_id, edited, categorised_by, reviewed, import_batch_id)"
                " SELECT 1, '2026-11-01', 5420, 'X', 'purchase', '2026-11-01', 5420, 'purchase',"
                " 'X', 1, 0, 'none', 0, 1"
            )
        )


def test_transactions_stored_before_hiding_existed_are_not_hidden(
    tmp_path: Path, app_factory: AppFactory
) -> None:
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    engine = make_engine(Settings(data_dir=data_dir).database_path)
    _upgrade_to(engine, "0010")
    _insert_one_transaction(engine)
    engine.dispose()

    app_factory()

    engine = make_engine(Settings(data_dir=data_dir).database_path)
    with engine.connect() as connection:
        hidden = connection.execute(text('SELECT hidden FROM "transaction"')).scalars().all()
    assert hidden == [0]
    engine.dispose()


def test_an_older_database_is_upgraded_and_keeps_its_transactions(
    tmp_path: Path, app_factory: AppFactory
) -> None:
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    engine = make_engine(Settings(data_dir=data_dir).database_path)
    _upgrade_to(engine, OLD_REVISION)
    _insert_one_transaction(engine)
    assert "budget" not in inspect(engine).get_table_names()
    engine.dispose()

    app_factory()  # start-up runs the migrations

    engine = make_engine(Settings(data_dir=data_dir).database_path)
    with engine.connect() as connection:
        rows = connection.execute(text('SELECT amount_minor FROM "transaction"')).all()
        version = connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
    head = ScriptDirectory.from_config(_config()).get_current_head()
    assert [row[0] for row in rows] == [5420]
    assert version == head
    assert "budget" in inspect(engine).get_table_names()
    engine.dispose()
