"""Alembic environment: migrations run on a connection handed in by ``migrate.upgrade_head``."""

from alembic import context
from sqlalchemy import Connection, create_engine

from spend_tracker.db.models import Base

target_metadata = Base.metadata


def _run(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations() -> None:
    connection = context.config.attributes.get("connection")
    if connection is not None:
        _run(connection)
        return
    # Command-line use (`uv run alembic ...`): the URL comes from alembic.ini.
    url = context.config.get_main_option("sqlalchemy.url")
    if url is None:
        raise RuntimeError("Set sqlalchemy.url in alembic.ini or pass a connection")
    engine = create_engine(url)
    with engine.begin() as connection:
        _run(connection)


run_migrations()
