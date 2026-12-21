"""Settings, read from ``SPEND_TRACKER_*`` environment variables."""

import os
import secrets
import tempfile
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

SECRET_KEY_FILE = "secret_key"  # noqa: S105  # the file's name, not a secret
_SECRET_KEY_MODE = 0o600


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="SPEND_TRACKER_", extra="ignore")

    data_dir: Path = Path("data")
    secret_key: SecretStr | None = None
    secure_cookies: bool = False

    @property
    def database_path(self) -> Path:
        return self.data_dir / "spend-tracker.db"


def load_secret_key(settings: Settings) -> str:
    """The app secret: the environment's value, else the data directory's file (made on first use).

    The file is written to a temporary file in the data directory (mode 0600) and then put in
    place atomically, so a reader never sees a half-written key and an existing key is never
    overwritten. An empty file is replaced. The value is never logged.
    """
    if settings.secret_key is not None and settings.secret_key.get_secret_value():
        return settings.secret_key.get_secret_value()
    path = settings.data_dir / SECRET_KEY_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    existing = _read_key(path)
    if existing:
        return existing
    key = secrets.token_urlsafe(48)
    descriptor, temp_name = tempfile.mkstemp(dir=path.parent, prefix=f".{SECRET_KEY_FILE}.")
    temp = Path(temp_name)
    try:
        os.chmod(temp, _SECRET_KEY_MODE)
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(key)
            handle.flush()
            os.fsync(handle.fileno())
        return _place(temp, path, key)
    finally:
        temp.unlink(missing_ok=True)


def _read_key(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        return ""


def _place(temp: Path, path: Path, key: str) -> str:
    """Put the new key file in place; returns the key that ended up there.

    An existing file is read again just before it is replaced: a key another process wrote since
    the caller's first read wins. Only a blank file is replaced."""
    if path.exists():
        winner = _read_key(path)
        if winner:
            return winner
        os.replace(temp, path)
        return key
    try:
        os.link(temp, path)
    except FileExistsError:
        # Another process created the file first: its key wins unless it is blank.
        winner = _read_key(path)
        if winner:
            return winner
        os.replace(temp, path)
    except OSError:
        # The filesystem has no hard links (some Docker volumes): the target is missing, so a
        # rename cannot overwrite a key.
        os.replace(temp, path)
    return key
