"""Settings, read from ``SPEND_TRACKER_*`` environment variables."""

from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="SPEND_TRACKER_", extra="ignore")

    data_dir: Path = Path("data")
    secret_key: SecretStr | None = None
    secure_cookies: bool = False

    @property
    def database_path(self) -> Path:
        return self.data_dir / "spend-tracker.db"
