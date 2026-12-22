"""The version comes from git tags: pyproject.toml declares it dynamic and never states it."""

import importlib.metadata
import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_pyproject_leaves_the_version_to_the_git_tags() -> None:
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert "version" not in pyproject["project"]
    assert pyproject["project"]["dynamic"] == ["version"]
    assert pyproject["tool"]["hatch"]["version"]["source"] == "vcs"


def test_built_assets_are_named_for_packaging() -> None:
    """They are git-ignored, so the wheel only contains them because they are listed."""
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    artifacts = pyproject["tool"]["hatch"]["build"]["targets"]["wheel"]["artifacts"]
    assert "src/spend_tracker/web/static/css/" in artifacts
    assert "src/spend_tracker/web/static/vendor/" in artifacts


def test_installed_metadata_has_a_version() -> None:
    assert re.match(r"\d+\.\d+", importlib.metadata.version("spend-tracker"))
