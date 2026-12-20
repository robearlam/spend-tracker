"""The installed package version, the only source being ``pyproject.toml``."""

from importlib.metadata import PackageNotFoundError, version


def get_version() -> str:
    try:
        return version("spend-tracker")
    except PackageNotFoundError:  # pragma: no cover - only when run without installing
        return "0.0.0"
