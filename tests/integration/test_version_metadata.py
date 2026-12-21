"""The installed package metadata matches the version in pyproject.toml."""

import importlib.metadata
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_pyproject_version_matches_the_installed_metadata() -> None:
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    installed = importlib.metadata.version("spend-tracker")
    assert pyproject["project"]["version"] == installed, (
        "installed metadata is stale after a version bump; run `uv sync`"
    )
