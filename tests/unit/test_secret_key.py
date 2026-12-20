"""The app secret: generated once into the data dir, reused, overridable by the environment."""

import stat
from pathlib import Path

from pydantic import SecretStr

from spend_tracker.config import SECRET_KEY_FILE, Settings, load_secret_key


def test_a_key_is_generated_with_mode_0600(tmp_path: Path) -> None:
    settings = Settings(data_dir=tmp_path / "data")
    key = load_secret_key(settings)
    path = tmp_path / "data" / SECRET_KEY_FILE
    assert len(key) >= 32
    assert path.read_text(encoding="utf-8") == key
    assert stat.S_IMODE(path.stat().st_mode) == 0o600


def test_the_same_key_is_reused(tmp_path: Path) -> None:
    settings = Settings(data_dir=tmp_path / "data")
    assert load_secret_key(settings) == load_secret_key(settings)


def test_different_data_dirs_get_different_keys(tmp_path: Path) -> None:
    first = load_secret_key(Settings(data_dir=tmp_path / "one"))
    second = load_secret_key(Settings(data_dir=tmp_path / "two"))
    assert first != second


def test_the_environment_value_wins_and_no_file_is_made(tmp_path: Path) -> None:
    settings = Settings(data_dir=tmp_path / "data", secret_key=SecretStr("from-the-environment"))
    assert load_secret_key(settings) == "from-the-environment"
    assert not (tmp_path / "data" / SECRET_KEY_FILE).exists()
