"""The account service against a real migrated SQLite database."""

import logging
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from sqlalchemy import Engine, select

from spend_tracker.db.engine import SessionFactory
from spend_tracker.db.models import Account, Category, LoginAttempt, UserSession
from spend_tracker.domain.categories import DEFAULT_CATEGORIES
from spend_tracker.domain.errors import (
    AccountExistsError,
    IncorrectPasswordError,
    InvalidAccountDetailsError,
    InvalidCredentialsError,
    LockedOutError,
    NoAccountError,
    PasswordMismatchError,
    PasswordTooLongError,
    PasswordTooShortError,
    SpendTrackerError,
)
from spend_tracker.domain.thresholds import MAX_PASSWORD_LENGTH
from spend_tracker.services import auth, sessions
from spend_tracker.services.session import Session
from tests.fakes.clock import FakeClock

PASSWORD = "correct-horse-1234"  # noqa: S105
SHORT = "short"
OTHER = "a-different-password-1"


def _create(session: Session, **overrides: object) -> auth.AccountSummary:
    details: dict[str, object] = {
        "username": "owner",
        "password": PASSWORD,
        "confirm_password": PASSWORD,
        "currency": "AUD",
        "date_format": "DD/MM/YYYY",
        "date_format_set_by_user": False,
    }
    details.update(overrides)
    return auth.create_account(session, **details)  # type: ignore[arg-type]  # test helper


def test_no_account_and_no_categories_before(db_session: Session) -> None:
    assert not auth.account_exists(db_session)
    assert db_session.scalars(select(Category)).all() == []


def test_the_password_is_stored_as_an_argon2id_hash(db_session: Session) -> None:
    _create(db_session)
    account = db_session.scalars(select(Account)).one()
    assert account.password_hash.startswith("$argon2id$")
    assert PASSWORD not in account.password_hash
    assert PasswordHasher().verify(account.password_hash, PASSWORD)


def test_the_summary_and_account_row(db_session: Session) -> None:
    summary = _create(db_session, username="  owner  ", currency="USD", date_format="MM/DD/YYYY")
    assert (summary.username, summary.currency, summary.date_format) == (
        "owner",
        "USD",
        "MM/DD/YYYY",
    )
    account = db_session.scalars(select(Account)).one()
    assert account.username == "owner"
    assert auth.account_exists(db_session)


def test_the_thirteen_default_categories_are_created_in_order(db_session: Session) -> None:
    _create(db_session)
    categories = db_session.scalars(select(Category).order_by(Category.sort_order)).all()
    assert [c.name for c in categories] == [d.name for d in DEFAULT_CATEGORIES]
    assert [c.colour_index for c in categories] == list(range(1, 14))
    assert [c.sort_order for c in categories] == list(range(1, 14))
    assert [c.name for c in categories if c.is_other] == ["Other"]


@pytest.mark.parametrize(
    ("overrides", "field", "message"),
    [
        ({"password": "short", "confirm_password": "short"}, "password", None),
        ({"confirm_password": "a-different-password-1"}, "confirm_password", None),
        ({"username": "   "}, "username", "Username is required"),
        ({"username": "x" * 65}, "username", "Username must be 64 characters or fewer"),
        ({"currency": "XXX"}, "currency", "Choose a currency"),
        ({"date_format": "YY/MM/DD"}, "date_format", "Choose a date format"),
    ],
)
def test_invalid_details_create_nothing(
    db_session: Session, overrides: dict[str, object], field: str, message: str | None
) -> None:
    with pytest.raises(InvalidAccountDetailsError) as caught:
        _create(db_session, **overrides)
    assert field in caught.value.field_errors
    if message:
        assert caught.value.field_errors[field] == message
    assert not auth.account_exists(db_session)
    assert db_session.scalars(select(Category)).all() == []


def test_exact_wording_of_password_errors(db_session: Session) -> None:
    with pytest.raises(InvalidAccountDetailsError) as short:
        _create(db_session, password=SHORT, confirm_password=SHORT)
    errors = short.value.field_errors
    assert errors["password"] == "Password must be at least 12 characters"  # noqa: S105
    with pytest.raises(InvalidAccountDetailsError) as mismatch:
        _create(db_session, confirm_password=OTHER)
    errors = mismatch.value.field_errors
    assert errors["confirm_password"] == "Passwords don't match"  # noqa: S105


def test_a_twelve_character_password_is_enough(db_session: Session) -> None:
    _create(db_session, password="x" * 12, confirm_password="x" * 12)
    assert auth.account_exists(db_session)


def test_all_field_errors_are_collected(db_session: Session) -> None:
    with pytest.raises(InvalidAccountDetailsError) as caught:
        _create(db_session, username="", password=SHORT, currency="XXX", date_format="")
    assert set(caught.value.field_errors) == {"username", "password", "currency", "date_format"}


def test_only_one_account_can_exist(db_session: Session) -> None:
    _create(db_session)
    with pytest.raises(AccountExistsError):
        _create(db_session, username="someone-else")
    assert len(db_session.scalars(select(Account)).all()) == 1
    assert len(db_session.scalars(select(Category)).all()) == 13


@pytest.mark.parametrize(
    ("currency", "date_format", "flag", "expected"),
    [
        ("USD", "MM/DD/YYYY", False, False),
        ("USD", "DD/MM/YYYY", False, True),
        ("USD", "MM/DD/YYYY", True, True),
        ("AUD", "DD/MM/YYYY", False, False),
    ],
)
def test_date_format_set_by_user(
    db_session: Session, currency: str, date_format: str, flag: bool, expected: bool
) -> None:
    _create(db_session, currency=currency, date_format=date_format, date_format_set_by_user=flag)
    account = db_session.scalars(select(Account)).one()
    assert account.date_format_set_by_user is expected


# -- login and lockout -------------------------------------------------------------------------


def _fail(session: Session, clock: FakeClock, times: int = 1, username: str = "owner") -> None:
    for _ in range(times):
        with pytest.raises(InvalidCredentialsError):
            auth.login(session, clock, username, "not-the-password-1")


def _attempts(session: Session) -> int:
    return len(session.scalars(select(LoginAttempt)).all())


def test_a_correct_login_starts_a_session(db_session: Session, fake_clock: FakeClock) -> None:
    _create(db_session)
    started = auth.login(db_session, fake_clock, "owner", PASSWORD)
    info = sessions.resolve(db_session, fake_clock, started.token)
    assert info is not None
    assert info.username == "owner"


def test_the_username_is_stripped_but_otherwise_exact(
    db_session: Session, fake_clock: FakeClock
) -> None:
    _create(db_session)
    assert auth.login(db_session, fake_clock, "  owner ", PASSWORD)
    _fail(db_session, fake_clock, username="Owner")


@pytest.mark.parametrize("username", ["owner", "nobody"])
def test_wrong_password_and_unknown_user_are_the_same_error(
    db_session: Session, fake_clock: FakeClock, username: str
) -> None:
    _create(db_session)
    with pytest.raises(InvalidCredentialsError) as caught:
        auth.login(db_session, fake_clock, username, "not-the-password-1")
    assert caught.value.message == "Invalid username or password"
    assert _attempts(db_session) == 1


def test_an_over_long_password_is_refused_before_any_hashing_and_counts_as_a_failure(
    db_session: Session, fake_clock: FakeClock, monkeypatch: pytest.MonkeyPatch
) -> None:
    _create(db_session)

    def never(_hash: str, _password: str) -> bool:
        raise AssertionError("an over-long password must not reach argon2")

    monkeypatch.setattr(auth, "_password_matches", never)
    for username in ("owner", "nobody"):  # a known and an unknown user, the same refusal
        with pytest.raises(PasswordTooLongError) as caught:
            auth.login(db_session, fake_clock, username, "x" * (MAX_PASSWORD_LENGTH + 1))
        assert caught.value.message == "Password must be at most 128 characters"
    assert _attempts(db_session) == 2


def test_an_over_long_password_counts_toward_the_lockout(
    db_session: Session, fake_clock: FakeClock
) -> None:
    _create(db_session)
    for _ in range(5):
        with pytest.raises(PasswordTooLongError):
            auth.login(db_session, fake_clock, "owner", "x" * (MAX_PASSWORD_LENGTH + 1))
    with pytest.raises(LockedOutError):
        auth.login(db_session, fake_clock, "owner", PASSWORD)


def test_an_over_long_password_logs_no_username_or_password(
    db_session: Session, fake_clock: FakeClock, caplog: pytest.LogCaptureFixture
) -> None:
    _create(db_session)
    long = "distinctive-" + "x" * MAX_PASSWORD_LENGTH
    with caplog.at_level(logging.DEBUG), pytest.raises(PasswordTooLongError):
        auth.login(db_session, fake_clock, "distinctive-name", long)
    assert "Failed login attempt" in caplog.text
    assert "distinctive-" not in caplog.text


def test_a_password_of_the_longest_allowed_length_is_checked_as_usual(
    db_session: Session, fake_clock: FakeClock
) -> None:
    _create(db_session)
    with pytest.raises(InvalidCredentialsError):
        auth.login(db_session, fake_clock, "owner", "x" * MAX_PASSWORD_LENGTH)


def test_four_failures_then_a_success_is_allowed(
    db_session: Session, fake_clock: FakeClock
) -> None:
    _create(db_session)
    _fail(db_session, fake_clock, 4)
    assert auth.login(db_session, fake_clock, "owner", PASSWORD)


def test_five_failures_lock_even_the_right_password(
    db_session: Session, fake_clock: FakeClock
) -> None:
    _create(db_session)
    _fail(db_session, fake_clock, 5)
    with pytest.raises(LockedOutError) as caught:
        auth.login(db_session, fake_clock, "owner", PASSWORD)
    assert caught.value.message == "Too many failed attempts. Try again in 15 minutes."
    assert db_session.scalars(select(UserSession)).all() == []


def test_a_locked_attempt_is_not_recorded_and_does_not_extend_the_lock(
    db_session: Session, fake_clock: FakeClock
) -> None:
    _create(db_session)
    _fail(db_session, fake_clock, 5)
    for _ in range(3):
        fake_clock.advance(timedelta(minutes=4))
        with pytest.raises(LockedOutError):
            auth.login(db_session, fake_clock, "owner", PASSWORD)
    assert _attempts(db_session) == 5
    fake_clock.advance(timedelta(minutes=3, seconds=1))  # 15 min 1 s after the fifth failure
    assert auth.login(db_session, fake_clock, "owner", PASSWORD)


def test_login_unlocks_after_fifteen_minutes(db_session: Session, fake_clock: FakeClock) -> None:
    _create(db_session)
    _fail(db_session, fake_clock, 5)
    fake_clock.advance(timedelta(minutes=14, seconds=59))
    with pytest.raises(LockedOutError):
        auth.login(db_session, fake_clock, "owner", PASSWORD)
    fake_clock.advance(timedelta(seconds=2))
    assert auth.login(db_session, fake_clock, "owner", PASSWORD)


def test_failures_older_than_the_window_do_not_count(
    db_session: Session, fake_clock: FakeClock
) -> None:
    _create(db_session)
    for _ in range(4):
        _fail(db_session, fake_clock)
        fake_clock.advance(timedelta(minutes=4))
    _fail(db_session, fake_clock)  # the first failure is 16 minutes old: only four count
    assert auth.login(db_session, fake_clock, "owner", PASSWORD)


def test_the_lock_counts_failures_whatever_username_was_typed(
    db_session: Session, fake_clock: FakeClock
) -> None:
    _create(db_session)
    for name in ("a", "b", "c", "d", "e"):
        _fail(db_session, fake_clock, username=name)
    with pytest.raises(LockedOutError):
        auth.login(db_session, fake_clock, "owner", PASSWORD)


def test_a_success_does_not_clear_earlier_failures(
    db_session: Session, fake_clock: FakeClock
) -> None:
    _create(db_session)
    _fail(db_session, fake_clock, 3)
    auth.login(db_session, fake_clock, "owner", PASSWORD)
    _fail(db_session, fake_clock, 2)
    with pytest.raises(LockedOutError):
        auth.login(db_session, fake_clock, "owner", PASSWORD)


def test_concurrent_wrong_logins_check_at_most_five_passwords(
    db_session: Session, fake_clock: FakeClock
) -> None:
    _create(db_session)
    engine = db_session.get_bind()
    assert isinstance(engine, Engine)
    factory = SessionFactory(engine)
    barrier = threading.Barrier(12)

    def attempt() -> str:
        with factory() as session:
            barrier.wait()
            try:
                auth.login(session, fake_clock, "owner", "not-the-password-1")
            except InvalidCredentialsError:
                return "checked"
            except LockedOutError:
                return "locked"
            return "logged in"

    with ThreadPoolExecutor(max_workers=12) as pool:
        outcomes = [f.result() for f in [pool.submit(attempt) for _ in range(12)]]
    assert outcomes.count("checked") == 5
    assert outcomes.count("locked") == 7
    assert _attempts(db_session) == 5


def test_old_attempts_are_pruned(db_session: Session, fake_clock: FakeClock) -> None:
    _create(db_session)
    _fail(db_session, fake_clock, 2)
    fake_clock.advance(timedelta(minutes=31))
    auth.login(db_session, fake_clock, "owner", PASSWORD)
    assert _attempts(db_session) == 0


def test_an_old_hash_is_upgraded_on_login(db_session: Session, fake_clock: FakeClock) -> None:
    _create(db_session)
    weak = PasswordHasher(time_cost=1, memory_cost=8, parallelism=1).hash(PASSWORD)
    account = db_session.scalars(select(Account)).one()
    account.password_hash = weak
    db_session.commit()
    auth.login(db_session, fake_clock, "owner", PASSWORD)
    upgraded = db_session.scalars(select(Account)).one().password_hash
    assert upgraded != weak
    assert PasswordHasher().verify(upgraded, PASSWORD)


def test_a_failed_login_logs_a_count_only_line(
    db_session: Session, fake_clock: FakeClock, caplog: pytest.LogCaptureFixture
) -> None:
    _create(db_session)
    with caplog.at_level(logging.DEBUG):
        _fail(db_session, fake_clock, 5, username="distinctive-name")
        with pytest.raises(LockedOutError):
            auth.login(db_session, fake_clock, "distinctive-name", "distinctive-password")
    assert "Failed login attempt" in caplog.text
    assert "distinctive-name" not in caplog.text
    assert "distinctive-password" not in caplog.text
    assert "not-the-password-1" not in caplog.text


def test_the_log_has_no_username_or_password(
    db_session: Session, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.DEBUG):
        _create(db_session, username="distinctive-name")
    assert "distinctive-name" not in caplog.text
    assert PASSWORD not in caplog.text


# -- change and reset password -----------------------------------------------------------------

NEW = "brand-new-password-1"


def _hash(session: Session) -> str:
    return session.scalars(select(Account)).one().password_hash


def _two_sessions(session: Session, clock: FakeClock, username: str = "owner") -> tuple[int, int]:
    first = auth.login(session, clock, username, PASSWORD)
    second = auth.login(session, clock, username, PASSWORD)
    ids = {row.id: row.token_hash for row in session.scalars(select(UserSession))}
    keep = next(i for i, h in ids.items() if h == sessions.hash_token(first.token))
    other = next(i for i, h in ids.items() if h == sessions.hash_token(second.token))
    return keep, other


@pytest.mark.parametrize(
    ("current", "new", "confirm", "error", "message"),
    [
        ("wrong-current-pw-1", NEW, NEW, IncorrectPasswordError, "Current password is incorrect"),
        (PASSWORD, SHORT, SHORT, PasswordTooShortError, "Password must be at least 12 characters"),
        (PASSWORD, NEW, OTHER, PasswordMismatchError, "Passwords don't match"),
        # the current password is checked first, then the length, then the match
        (
            "wrong-current-pw-1",
            SHORT,
            OTHER,
            IncorrectPasswordError,
            "Current password is incorrect",
        ),
        (PASSWORD, SHORT, OTHER, PasswordTooShortError, "Password must be at least 12 characters"),
    ],
)
def test_a_refused_password_change_changes_nothing(
    db_session: Session,
    fake_clock: FakeClock,
    current: str,
    new: str,
    confirm: str,
    error: type[SpendTrackerError],
    message: str,
) -> None:
    _create(db_session)
    keep, _ = _two_sessions(db_session, fake_clock)
    before = _hash(db_session)
    with pytest.raises(error) as caught:
        auth.change_password(db_session, keep, current, new, confirm)
    assert caught.value.message == message
    assert _hash(db_session) == before
    assert len(db_session.scalars(select(UserSession)).all()) == 2


def test_a_wrong_current_password_is_not_a_login_attempt(
    db_session: Session, fake_clock: FakeClock
) -> None:
    _create(db_session)
    keep, _ = _two_sessions(db_session, fake_clock)
    for _ in range(6):
        with pytest.raises(IncorrectPasswordError):
            auth.change_password(db_session, keep, "wrong-current-pw-1", NEW, NEW)
    assert _attempts(db_session) == 0
    assert auth.login(db_session, fake_clock, "owner", PASSWORD)


def test_change_password_sets_the_new_hash_and_keeps_only_the_given_session(
    db_session: Session, fake_clock: FakeClock
) -> None:
    _create(db_session)
    keep, _ = _two_sessions(db_session, fake_clock)
    auth.change_password(db_session, keep, PASSWORD, NEW, NEW)
    hasher = PasswordHasher()
    assert hasher.verify(_hash(db_session), NEW)
    with pytest.raises(VerifyMismatchError):
        hasher.verify(_hash(db_session), PASSWORD)
    assert [row.id for row in db_session.scalars(select(UserSession))] == [keep]


def test_password_changes_log_no_values(
    db_session: Session, fake_clock: FakeClock, caplog: pytest.LogCaptureFixture
) -> None:
    _create(db_session, username="distinctive-name")
    keep, _ = _two_sessions(db_session, fake_clock, "distinctive-name")
    with caplog.at_level(logging.DEBUG):
        auth.change_password(db_session, keep, PASSWORD, NEW, NEW)
        auth.reset_password(db_session, "another-new-password-2", "another-new-password-2")
    assert "Password changed" in caplog.text
    assert "Password reset" in caplog.text
    for secret in ("distinctive-name", PASSWORD, NEW, "another-new-password-2"):
        assert secret not in caplog.text


def test_reset_password_without_an_account(db_session: Session) -> None:
    with pytest.raises(NoAccountError) as caught:
        auth.reset_password(db_session, NEW, NEW)
    assert caught.value.message == "No account exists yet. Open the app in a browser to create one."
    assert auth.account_username(db_session) is None


@pytest.mark.parametrize(
    ("new", "confirm", "error"),
    [(SHORT, SHORT, PasswordTooShortError), (NEW, OTHER, PasswordMismatchError)],
)
def test_a_refused_reset_changes_nothing(
    db_session: Session, new: str, confirm: str, error: type[SpendTrackerError]
) -> None:
    _create(db_session)
    before = _hash(db_session)
    with pytest.raises(error):
        auth.reset_password(db_session, new, confirm)
    assert _hash(db_session) == before


def test_reset_password_clears_the_lockout_and_every_session(
    db_session: Session, fake_clock: FakeClock
) -> None:
    _create(db_session)
    _two_sessions(db_session, fake_clock)
    _fail(db_session, fake_clock, 5)
    with pytest.raises(LockedOutError):
        auth.login(db_session, fake_clock, "owner", PASSWORD)
    assert auth.account_username(db_session) == "owner"
    assert auth.reset_password(db_session, NEW, NEW) == "owner"
    assert PasswordHasher().verify(_hash(db_session), NEW)
    assert _attempts(db_session) == 0
    assert db_session.scalars(select(UserSession)).all() == []
    assert auth.login(db_session, fake_clock, "owner", NEW)


def test_validate_new_password_accepts_twelve_characters() -> None:
    auth.validate_new_password("x" * 12, "x" * 12)


def test_validate_new_password_accepts_128_characters() -> None:
    auth.validate_new_password("x" * 128, "x" * 128)


def test_validate_new_password_refuses_129_characters_with_the_exact_message() -> None:
    with pytest.raises(PasswordTooLongError) as caught:
        auth.validate_new_password("x" * 129, "x" * 129)
    assert caught.value.message == "Password must be at most 128 characters"


def test_the_length_is_checked_before_the_match() -> None:
    with pytest.raises(PasswordTooLongError):
        auth.validate_new_password("x" * 129, "y")
    with pytest.raises(PasswordTooShortError):
        auth.validate_new_password("x", "y")


def test_password_length_counts_characters_not_bytes() -> None:
    auth.validate_new_password("\U0001f600" * 12, "\U0001f600" * 12)
    with pytest.raises(PasswordTooShortError):
        auth.validate_new_password("\U0001f600" * 6, "\U0001f600" * 6)


def test_an_over_long_password_cannot_create_an_account_change_or_reset(
    db_session: Session, fake_clock: FakeClock
) -> None:
    too_long = "x" * 129
    with pytest.raises(InvalidAccountDetailsError) as caught:
        _create(db_session, password=too_long, confirm_password=too_long)
    assert caught.value.field_errors["password"] == "Password must be at most 128 characters"  # noqa: S105
    _create(db_session)
    keep, _ = _two_sessions(db_session, fake_clock)
    before = _hash(db_session)
    with pytest.raises(PasswordTooLongError):
        auth.change_password(db_session, keep, PASSWORD, too_long, too_long)
    with pytest.raises(PasswordTooLongError):
        auth.reset_password(db_session, too_long, too_long)
    assert _hash(db_session) == before


def test_logging_in_deletes_sessions_idle_past_the_limit_and_keeps_live_ones(
    db_session: Session, fake_clock: FakeClock
) -> None:
    _create(db_session)
    old = auth.login(db_session, fake_clock, "owner", PASSWORD)
    fake_clock.advance(timedelta(days=2))
    live = auth.login(db_session, fake_clock, "owner", PASSWORD)
    fake_clock.advance(timedelta(days=29))  # `old` is 31 days idle, `live` 29

    fresh = auth.login(db_session, fake_clock, "owner", PASSWORD)

    kept = {row.token_hash for row in db_session.scalars(select(UserSession))}
    assert kept == {sessions.hash_token(live.token), sessions.hash_token(fresh.token)}
    assert sessions.hash_token(old.token) not in kept
