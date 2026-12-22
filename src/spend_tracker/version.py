"""The installed package version. It is set from the git tags when the package is built."""

from importlib.metadata import PackageNotFoundError, version


def get_version() -> str:
    try:
        return version("spend-tracker")
    except PackageNotFoundError:  # pragma: no cover - only when run without installing
        return "0.0.0"
