"""The console script."""

import pytest

from spend_tracker.cli import main
from spend_tracker.version import get_version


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
