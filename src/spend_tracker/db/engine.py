"""Engine and session factory for the SQLite database file."""

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from sqlite3 import Connection as SQLiteConnection
from typing import Any

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import ConnectionPoolEntry

from spend_tracker.domain.categorisation import normalise_text


def _sql_key(value: str | None) -> str:
    """The comparison key as SQL sees it: the same function the Python matcher uses."""
    return "" if value is None else normalise_text(value)


def _set_pragmas(dbapi_connection: Any, _record: ConnectionPoolEntry) -> None:
    if not isinstance(dbapi_connection, SQLiteConnection):  # pragma: no cover
        return
    dbapi_connection.create_function("st_key", 1, _sql_key, deterministic=True)
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA busy_timeout=5000")
    cursor.close()


def make_engine(database_path: Path) -> Engine:
    database_path.parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(f"sqlite:///{database_path}")
    event.listen(engine, "connect", _set_pragmas)
    return engine


class SessionFactory:
    """Opens request-scoped units of work against one engine."""

    def __init__(self, engine: Engine) -> None:
        self.engine = engine
        self._factory = sessionmaker(engine, expire_on_commit=False)

    @contextmanager
    def __call__(self) -> Iterator[Session]:
        with self._factory() as session:
            yield session
