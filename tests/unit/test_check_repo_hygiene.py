import importlib
from pathlib import Path

import pytest

hygiene = importlib.import_module("scripts.check_repo_hygiene")

WARNING_START = "Warning: .hygiene-denylist not found"


@pytest.mark.parametrize(
    ("env", "denylist_exists", "warns"),
    [
        ({"CI": "true"}, False, True),
        ({"CI": "1"}, False, True),
        ({"CI": "true"}, True, False),
        ({}, False, False),
        ({}, True, False),
        ({"CI": ""}, False, False),
    ],
)
def test_the_warning_appears_only_in_ci_without_a_denylist(
    env: dict[str, str], denylist_exists: bool, warns: bool
) -> None:
    warning = hygiene.denylist_warning(env, denylist_exists)
    if warns:
        assert warning is not None
        assert warning.startswith(WARNING_START)
    else:
        assert warning is None


def _no_files_no_denylist(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(hygiene, "DENYLIST", tmp_path / ".hygiene-denylist")
    monkeypatch.setattr(hygiene, "tracked_files", list)


def test_a_missing_denylist_in_ci_warns_on_stderr_and_still_passes(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _no_files_no_denylist(monkeypatch, tmp_path)
    monkeypatch.setenv("CI", "1")

    assert hygiene.main() == 0

    captured = capsys.readouterr()
    assert WARNING_START in captured.err
    assert WARNING_START not in captured.out
    assert "Repository hygiene: clean" in captured.out


def test_a_missing_denylist_locally_prints_no_warning(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _no_files_no_denylist(monkeypatch, tmp_path)
    monkeypatch.delenv("CI", raising=False)

    assert hygiene.main() == 0

    assert capsys.readouterr().err == ""


def test_a_listed_term_is_still_flagged() -> None:
    assert hygiene.problems_in("a line with Example-Term in it", ["example-term"]) == [
        "denylisted term"
    ]
    assert hygiene.problems_in("a clean line", ["example-term"]) == []
