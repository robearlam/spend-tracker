"""The app secret: generated once into the data dir, reused, overridable by the environment."""

import os
import stat
from pathlib import Path

import pytest
from pydantic import SecretStr

from spend_tracker import config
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


def _files(directory: Path) -> list[str]:
    return sorted(path.name for path in directory.iterdir())


def test_no_temporary_file_is_left_behind(tmp_path: Path) -> None:
    load_secret_key(Settings(data_dir=tmp_path / "data"))
    assert _files(tmp_path / "data") == [SECRET_KEY_FILE]


@pytest.mark.parametrize("content", ["", "  \n\t "])
def test_an_empty_or_blank_key_file_is_regenerated(tmp_path: Path, content: str) -> None:
    data = tmp_path / "data"
    data.mkdir()
    path = data / SECRET_KEY_FILE
    path.write_text(content, encoding="utf-8")

    key = load_secret_key(Settings(data_dir=data))

    assert len(key) >= 32
    assert path.read_text(encoding="utf-8") == key
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert _files(data) == [SECRET_KEY_FILE]
    assert load_secret_key(Settings(data_dir=data)) == key


def test_an_existing_key_is_kept_byte_for_byte(tmp_path: Path) -> None:
    data = tmp_path / "data"
    data.mkdir()
    path = data / SECRET_KEY_FILE
    path.write_bytes(b"an-existing-key\n")

    key = load_secret_key(Settings(data_dir=data))

    assert key == "an-existing-key"
    assert path.read_bytes() == b"an-existing-key\n"
    assert _files(data) == [SECRET_KEY_FILE]


def test_a_stale_temporary_file_is_ignored(tmp_path: Path) -> None:
    data = tmp_path / "data"
    data.mkdir()
    stale = data / f".{SECRET_KEY_FILE}.crashed"
    stale.write_text("left-by-a-crash", encoding="utf-8")

    key = load_secret_key(Settings(data_dir=data))

    assert key != "left-by-a-crash"
    assert (data / SECRET_KEY_FILE).read_text(encoding="utf-8") == key
    assert stale.read_text(encoding="utf-8") == "left-by-a-crash"


def test_a_failed_write_leaves_no_key_and_no_temporary_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(_descriptor: int) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(os, "fsync", fail)
    data = tmp_path / "data"

    with pytest.raises(OSError, match="disk full"):
        load_secret_key(Settings(data_dir=data))

    assert _files(data) == []


def test_place_keeps_a_key_that_appeared_after_the_first_read(tmp_path: Path) -> None:
    path = tmp_path / SECRET_KEY_FILE
    path.write_text("the-winners-key\n", encoding="utf-8")
    temp = tmp_path / ".temp"
    temp.write_text("mine", encoding="utf-8")

    assert config._place(temp, path, "mine") == "the-winners-key"
    assert path.read_text(encoding="utf-8") == "the-winners-key\n"
    assert temp.exists()  # not consumed: the caller removes it


@pytest.mark.parametrize("content", ["", " \n"])
def test_place_replaces_a_blank_file(tmp_path: Path, content: str) -> None:
    path = tmp_path / SECRET_KEY_FILE
    path.write_text(content, encoding="utf-8")
    temp = tmp_path / ".temp"
    temp.write_text("mine", encoding="utf-8")

    assert config._place(temp, path, "mine") == "mine"
    assert path.read_text(encoding="utf-8") == "mine"


def test_a_key_written_between_the_first_read_and_the_replace_is_not_overwritten(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    data = tmp_path / "data"
    data.mkdir()
    path = data / SECRET_KEY_FILE
    path.write_text("", encoding="utf-8")  # blank when load_secret_key first looks
    real_read = config._read_key
    reads = 0

    def read_then_a_rival_writes(target: Path) -> str:
        nonlocal reads
        reads += 1
        found = real_read(target)
        if reads == 1:
            target.write_text("the-rivals-key", encoding="utf-8")
        return found

    monkeypatch.setattr(config, "_read_key", read_then_a_rival_writes)

    assert load_secret_key(Settings(data_dir=data)) == "the-rivals-key"
    assert path.read_text(encoding="utf-8") == "the-rivals-key"
    assert _files(data) == [SECRET_KEY_FILE]


def test_a_key_made_by_another_process_in_the_meantime_wins(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    data = tmp_path / "data"
    path = data / SECRET_KEY_FILE
    real_link = os.link

    def link_after_a_rival(source: Path, target: Path) -> None:
        path.write_text("the-rivals-key", encoding="utf-8")
        real_link(source, target)  # raises FileExistsError, as it would for a real rival

    monkeypatch.setattr(os, "link", link_after_a_rival)

    assert load_secret_key(Settings(data_dir=data)) == "the-rivals-key"
    assert path.read_text(encoding="utf-8") == "the-rivals-key"
    assert _files(data) == [SECRET_KEY_FILE]
