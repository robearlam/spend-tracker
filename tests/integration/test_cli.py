"""The console script."""

import getpass

import pytest
from fastapi import FastAPI
from sqlalchemy import select

from spend_tracker.cli import main
from spend_tracker.db.models import LoginAttempt, UserSession
from spend_tracker.version import get_version
from tests.support.site import NEW_PASSWORD, PASSWORD, USERNAME, Site

RESET_DONE = "Password reset. All sessions have been logged out."
NO_ACCOUNT = "No account exists yet. Open the app in a browser to create one."


def test_version_flag_prints_the_package_version(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exit_info:
        main(["--version"])
    assert exit_info.value.code == 0
    assert capsys.readouterr().out.strip() == f"spend-tracker {get_version()}"


def test_migrate_creates_the_database(
    monkeypatch: pytest.MonkeyPatch, tmp_path_factory: pytest.TempPathFactory
) -> None:
    data_dir = tmp_path_factory.mktemp("cli-data")
    monkeypatch.setenv("SPEND_TRACKER_DATA_DIR", str(data_dir))
    assert main(["migrate"]) == 0
    assert (data_dir / "spend-tracker.db").exists()


# -- reset-password ----------------------------------------------------------------------------


class Prompts:
    """Answers the CLI's password prompts (the one allowed monkeypatch) and records the prompts."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch, *answers: str) -> None:
        self.answers = iter(answers)
        self.asked: list[str] = []
        monkeypatch.setattr(getpass, "getpass", self._ask)

    def _ask(self, prompt: str = "", stream: object = None) -> str:
        self.asked.append(prompt)
        return next(self.answers)


def _row_count(site: Site, model: type[UserSession] | type[LoginAttempt]) -> int:
    app = site.client.app
    assert isinstance(app, FastAPI)
    with app.state.session_factory() as session:
        return len(session.scalars(select(model)).all())


@pytest.fixture
def data_dir_env(site: Site, monkeypatch: pytest.MonkeyPatch) -> Site:
    monkeypatch.setenv("SPEND_TRACKER_DATA_DIR", str(site.data_dir))
    return site


def test_reset_password_sets_a_new_password(
    data_dir_env: Site, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    site = data_dir_env
    site.create_account()
    prompts = Prompts(monkeypatch, NEW_PASSWORD, NEW_PASSWORD)
    assert main(["reset-password"]) == 0
    captured = capsys.readouterr()
    assert RESET_DONE in captured.out
    assert prompts.asked == ["New password: ", "Confirm new password: "]
    assert "Invalid username or password" in site.text(site.login(USERNAME, PASSWORD))
    assert site.login(USERNAME, NEW_PASSWORD).headers["location"] == "/dashboard"


def test_reset_password_logs_every_session_out(
    data_dir_env: Site, monkeypatch: pytest.MonkeyPatch
) -> None:
    site = data_dir_env
    site.start()
    other = site.second_session()
    other.login()
    Prompts(monkeypatch, NEW_PASSWORD, NEW_PASSWORD)
    assert main(["reset-password"]) == 0
    assert site.get("/dashboard").headers["location"] == "/login"
    assert other.get("/dashboard").headers["location"] == "/login"
    assert _row_count(site, UserSession) == 0


def test_reset_password_clears_the_lockout(
    data_dir_env: Site, monkeypatch: pytest.MonkeyPatch
) -> None:
    site = data_dir_env
    site.create_account()
    for _ in range(5):
        site.login(USERNAME, "not-the-password-1")
    assert "Too many failed attempts" in site.text(site.login(USERNAME, PASSWORD))
    Prompts(monkeypatch, NEW_PASSWORD, NEW_PASSWORD)
    assert main(["reset-password"]) == 0
    assert _row_count(site, LoginAttempt) == 0
    assert site.login(USERNAME, NEW_PASSWORD).headers["location"] == "/dashboard"


@pytest.mark.parametrize(
    ("first", "second", "message"),
    [
        ("short", "short", "Password must be at least 12 characters"),
        ("x" * 129, "x" * 129, "Password must be at most 128 characters"),
        (NEW_PASSWORD, "another-password-123", "Passwords don't match"),
    ],
)
def test_reset_password_refuses_unusable_passwords(
    data_dir_env: Site,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    first: str,
    second: str,
    message: str,
) -> None:
    site = data_dir_env
    site.create_account()
    Prompts(monkeypatch, first, second)
    assert main(["reset-password"]) == 1
    captured = capsys.readouterr()
    assert message in captured.err
    assert RESET_DONE not in captured.out
    assert site.login(USERNAME, PASSWORD).headers["location"] == "/dashboard"


def test_reset_password_without_an_account_does_not_prompt(
    data_dir_env: Site, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    prompts = Prompts(monkeypatch)  # no answers: a prompt would raise StopIteration
    assert main(["reset-password"]) == 1
    captured = capsys.readouterr()
    assert NO_ACCOUNT in captured.err
    assert prompts.asked == []


def test_reset_password_username_flag_prints_the_username_first(
    data_dir_env: Site, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    data_dir_env.create_account()
    Prompts(monkeypatch, NEW_PASSWORD, NEW_PASSWORD)
    assert main(["reset-password", "--username"]) == 0
    lines = [line for line in capsys.readouterr().out.splitlines() if line.strip()]
    assert lines[0] == f"Username: {USERNAME}"
    assert lines[-1] == RESET_DONE


def test_reset_password_without_the_flag_does_not_print_the_username(
    data_dir_env: Site, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    data_dir_env.create_account()
    Prompts(monkeypatch, NEW_PASSWORD, NEW_PASSWORD)
    assert main(["reset-password"]) == 0
    assert "Username:" not in capsys.readouterr().out


def test_reset_password_never_prints_the_passwords(
    data_dir_env: Site, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    data_dir_env.create_account()
    Prompts(monkeypatch, NEW_PASSWORD, NEW_PASSWORD)
    main(["reset-password"])
    Prompts(monkeypatch, "short", "different")
    main(["reset-password"])
    captured = capsys.readouterr()
    for secret in (NEW_PASSWORD, PASSWORD, "different"):
        assert secret not in captured.out + captured.err


def test_reset_password_rejects_unknown_arguments() -> None:
    with pytest.raises(SystemExit) as exit_info:
        main(["reset-password", "--nope"])
    assert exit_info.value.code == 2
