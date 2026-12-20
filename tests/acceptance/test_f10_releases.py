"""PRD Feature 10: versioning and GitHub releases.

Publishing is never exercised here: the bump logic is tested directly and the release workflow
is checked structurally (ADR-003, ADR-007).
"""

import importlib
from pathlib import Path

import pytest

from spend_tracker.version import get_version
from tests.support.builders import Builders
from tests.support.site import Site

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github" / "workflows" / "release.yml"
PENDING_BUMP = "pending: F10 version bump script"
PENDING_WORKFLOW = "pending: F10 release workflow"
PENDING_VERSION = "pending: F10 version shown in the app"


def _bump(version: str, part: str) -> str:
    module = importlib.import_module("scripts.bump_version")
    return str(module.bump(version, part))


def _workflow_text() -> str:
    return WORKFLOW.read_text(encoding="utf-8")


@pytest.mark.skip(reason=PENDING_BUMP)
def test_f10_minor_bump() -> None:
    """PRD F10: version 1.2.0, bump `minor` -> 1.3.0."""
    assert _bump("1.2.0", "minor") == "1.3.0"


@pytest.mark.skip(reason=PENDING_BUMP)
def test_f10_patch_bump() -> None:
    """PRD F10: from 1.3.0, `patch` -> 1.3.1."""
    assert _bump("1.3.0", "patch") == "1.3.1"


@pytest.mark.skip(reason=PENDING_BUMP)
def test_f10_major_bump() -> None:
    """PRD F10: from 1.3.0, `major` -> 2.0.0."""
    assert _bump("1.3.0", "major") == "2.0.0"


@pytest.mark.skip(reason=PENDING_BUMP)
def test_f10_bump_rewrites_the_version_in_pyproject(tmp_path: Path) -> None:
    """PRD F10: `pyproject.toml` has version = "1.2.0"; `minor` -> it says 1.3.0."""
    pyproject = tmp_path / "pyproject.toml"
    pyproject.write_text('[project]\nname = "example"\nversion = "1.2.0"\n', encoding="utf-8")
    module = importlib.import_module("scripts.bump_version")
    assert module.bump_pyproject(pyproject, "minor") == "1.3.0"
    assert 'version = "1.3.0"' in pyproject.read_text(encoding="utf-8")


@pytest.mark.skip(reason=PENDING_WORKFLOW)
def test_f10_pushing_to_main_does_not_release() -> None:
    """PRD F10: pushing commits to main without running the workflow -> no release."""
    text = _workflow_text()
    assert "workflow_dispatch:" in text
    for trigger in ("push:", "pull_request:", "schedule:", "release:"):
        assert trigger not in text.split("jobs:")[0], trigger
    for part in ("major", "minor", "patch"):
        assert part in text.split("jobs:")[0]


@pytest.mark.skip(reason=PENDING_WORKFLOW)
def test_f10_failing_tests_stop_the_release() -> None:
    """PRD F10: run the Release workflow while a test fails -> no bump, tag, release or image."""
    text = _workflow_text()
    assert "factory/validate" in text or "pytest" in text  # a test job runs the suite
    assert "needs: test" in text  # the release job waits for it
    assert text.index("needs: test") < text.index("git tag")


@pytest.mark.skip(reason=PENDING_WORKFLOW)
def test_f10_release_workflow_tags_publishes_and_creates_the_release() -> None:
    """PRD F10: a release -> commit to main, tag, GHCR image X.Y.Z and latest, GitHub Release."""
    text = _workflow_text()
    assert "contents: write" in text
    assert "packages: write" in text
    assert "git push" in text
    assert "git tag" in text
    assert "linux/amd64" in text
    assert "ghcr.io/robearlam/spend-tracker" in text
    assert ":latest" in text
    assert "gh release create" in text
    assert "--generate-notes" in text


@pytest.mark.skip(reason=PENDING_VERSION)
def test_f10_footer_and_settings_show_the_running_version(site: Site) -> None:
    """PRD F10: app running version X -> footer shows `Spend Tracker vX`; Settings shows it too."""
    site.start()
    version = get_version()
    assert f"Spend Tracker v{version}" in site.visible_text("/dashboard")
    assert f"v{version}" in site.visible_text("/settings")


@pytest.mark.skip(reason=PENDING_VERSION)
def test_f10_upgrading_keeps_all_transactions(site: Site, builders: Builders) -> None:
    """PRD F10: upgrade (new start-up on the same data) -> migrations run, transactions present."""
    site.start()
    builders.import_rows([("2026-11-03", "EXAMPLE SHOP NORTHTOWN", "54.20")])
    upgraded = site.restart()
    assert [row.amount for row in upgraded.transactions("2026-11")] == ["$54.20"]
