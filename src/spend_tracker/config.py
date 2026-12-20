"""Settings, read from ``SPEND_TRACKER_*`` environment variables."""

import os
import secrets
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

    The file is created with mode 0600. The value is never logged.
    """
    if settings.secret_key is not None and settings.secret_key.get_secret_value():
        return settings.secret_key.get_secret_value()
    path = settings.data_dir / SECRET_KEY_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, _SECRET_KEY_MODE)
    except FileExistsError:
        return path.read_text(encoding="utf-8").strip()
    key = secrets.token_urlsafe(48)
    with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
        handle.write(key)
    return key
