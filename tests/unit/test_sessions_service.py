"""The session lifecycle against a real migrated SQLite database and the shared fake clock."""

from datetime import timedelta

import pytest
from sqlalchemy import select

from spend_tracker.db.models import Account, UserSession
from spend_tracker.services import sessions
from spend_tracker.services.session import Session
from tests.fakes.clock import FakeClock


@pytest.fixture
def account_id(db_session: Session) -> int:
    account = Account(username="owner", password_hash="x")  # noqa: S106
    db_session.add(account)
    db_session.commit()
    return account.id


def _row(db_session: Session) -> UserSession:
    return db_session.scalars(select(UserSession)).one()


def test_start_stores_only_the_hash_of_the_token(
    db_session: Session, fake_clock: FakeClock, account_id: int
) -> None:
    started = sessions.start(db_session, fake_clock, account_id)
    row = _row(db_session)
    assert row.token_hash == sessions.hash_token(started.token)
    assert row.token_hash != started.token
    assert started.token not in row.token_hash
    assert row.csrf_secret == started.csrf_secret
    assert (row.created_at, row.last_seen_at) == (fake_clock.now(), fake_clock.now())


def test_tokens_are_unique(db_session: Session, fake_clock: FakeClock, account_id: int) -> None:
    first = sessions.start(db_session, fake_clock, account_id)
    second = sessions.start(db_session, fake_clock, account_id)
    assert first.token != second.token
    assert first.csrf_secret != second.csrf_secret


def test_resolve_finds_the_session_and_its_username(
    db_session: Session, fake_clock: FakeClock, account_id: int
) -> None:
    started = sessions.start(db_session, fake_clock, account_id)
    info = sessions.resolve(db_session, fake_clock, started.token)
    assert info is not None
    assert info.username == "owner"
    assert info.csrf_secret == started.csrf_secret
    assert info.refreshed is False


def test_an_unknown_token_resolves_to_nothing(db_session: Session, fake_clock: FakeClock) -> None:
    assert sessions.resolve(db_session, fake_clock, "not-a-token") is None


@pytest.mark.parametrize(
    ("elapsed", "refreshed"),
    [
        (timedelta(seconds=59), False),
        (timedelta(seconds=60), True),
        (timedelta(seconds=61), True),
        (timedelta(days=3), True),
    ],
)
def test_last_seen_is_refreshed_at_most_once_a_minute(
    db_session: Session,
    fake_clock: FakeClock,
    account_id: int,
    elapsed: timedelta,
    refreshed: bool,
) -> None:
    started = sessions.start(db_session, fake_clock, account_id)
    first_seen = fake_clock.now()
    fake_clock.advance(elapsed)
    info = sessions.resolve(db_session, fake_clock, started.token)
    assert info is not None
    assert info.refreshed is refreshed
    expected = fake_clock.now() if refreshed else first_seen
    assert _row(db_session).last_seen_at == expected


def test_a_refresh_restarts_the_idle_period(
    db_session: Session, fake_clock: FakeClock, account_id: int
) -> None:
    started = sessions.start(db_session, fake_clock, account_id)
    for _ in range(3):
        fake_clock.advance(timedelta(days=20))
        assert sessions.resolve(db_session, fake_clock, started.token) is not None


@pytest.mark.parametrize(
    ("idle", "alive"),
    [
        (timedelta(days=29), True),
        (timedelta(days=30), True),
        (timedelta(days=30, seconds=1), False),
    ],
)
def test_a_session_idle_for_more_than_thirty_days_is_refused_and_deleted(
    db_session: Session, fake_clock: FakeClock, account_id: int, idle: timedelta, alive: bool
) -> None:
    started = sessions.start(db_session, fake_clock, account_id)
    fake_clock.advance(idle)
    assert (sessions.resolve(db_session, fake_clock, started.token) is not None) is alive
    assert (len(db_session.scalars(select(UserSession)).all()) == 1) is alive


def test_prune_expired_deletes_only_sessions_idle_past_the_limit(
    db_session: Session, fake_clock: FakeClock, account_id: int
) -> None:
    sessions.start(db_session, fake_clock, account_id)  # idle 31 days below
    fake_clock.advance(timedelta(days=2))
    kept = sessions.start(db_session, fake_clock, account_id)  # idle 29 days
    fake_clock.advance(timedelta(days=29))

    sessions.prune_expired(db_session, fake_clock)
    db_session.commit()

    rows = db_session.scalars(select(UserSession)).all()
    assert [row.token_hash for row in rows] == [sessions.hash_token(kept.token)]


def test_prune_expired_keeps_a_session_idle_for_exactly_the_limit(
    db_session: Session, fake_clock: FakeClock, account_id: int
) -> None:
    sessions.start(db_session, fake_clock, account_id)
    fake_clock.advance(timedelta(days=30))

    sessions.prune_expired(db_session, fake_clock)
    db_session.commit()

    assert len(db_session.scalars(select(UserSession)).all()) == 1


def test_end_deletes_only_that_session(
    db_session: Session, fake_clock: FakeClock, account_id: int
) -> None:
    first = sessions.start(db_session, fake_clock, account_id)
    second = sessions.start(db_session, fake_clock, account_id)
    info = sessions.resolve(db_session, fake_clock, first.token)
    assert info is not None
    sessions.end(db_session, info.id)
    assert sessions.resolve(db_session, fake_clock, first.token) is None
    assert sessions.resolve(db_session, fake_clock, second.token) is not None


def test_end_all_can_keep_one_session(
    db_session: Session, fake_clock: FakeClock, account_id: int
) -> None:
    kept = sessions.start(db_session, fake_clock, account_id)
    other = sessions.start(db_session, fake_clock, account_id)
    info = sessions.resolve(db_session, fake_clock, kept.token)
    assert info is not None
    sessions.end_all(db_session, except_id=info.id)
    assert sessions.resolve(db_session, fake_clock, kept.token) is not None
    assert sessions.resolve(db_session, fake_clock, other.token) is None


def test_end_all_without_an_exception_ends_every_session(
    db_session: Session, fake_clock: FakeClock, account_id: int
) -> None:
    started = [sessions.start(db_session, fake_clock, account_id) for _ in range(3)]
    sessions.end_all(db_session)
    assert db_session.scalars(select(UserSession)).all() == []
    assert all(sessions.resolve(db_session, fake_clock, s.token) is None for s in started)
