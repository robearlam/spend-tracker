"""PRD 003: the README's "Run on Proxmox" section."""

import re
from pathlib import Path

import pytest

from tests.support.markdown import section

ROOT = Path(__file__).resolve().parents[2]
PENDING = "pending: F11 Proxmox README"
COMMAND = (
    'bash -c "$(curl -fsSL '
    'https://raw.githubusercontent.com/robearlam/spend-tracker/main/ct/spend-tracker.sh)"'
)


def _proxmox() -> str:
    return section((ROOT / "README.md").read_text(encoding="utf-8"), "Run on Proxmox")


@pytest.mark.skip(reason=PENDING)
def test_f11_readme_gives_the_install_command() -> None:
    """PRD 003: the section contains exactly the one install command."""
    assert COMMAND in [line.strip() for line in _proxmox().splitlines()]


@pytest.mark.skip(reason=PENDING)
def test_f11_readme_explains_how_to_run_it() -> None:
    """PRD 003: size, data folder, port, update, backup, password, HTTPS and statistics."""
    text = _proxmox()
    lowered = text.lower()
    install = (ROOT / "install" / "spend-tracker-install.sh").read_text(encoding="utf-8")
    for shared in ("/var/lib/spend-tracker", "7736"):
        assert shared in text, shared
        assert shared in install, shared
    assert re.search(r"(^|`)update($|`)", text, re.MULTILINE)
    assert "spend-tracker reset-password" in text
    for size in ("Debian 13", "2048", "6 GB"):
        assert size in text, size
    assert re.search(r"back(s|ed|ing)? ?up", lowered)
    assert "create" in lowered
    assert "account" in lowered
    assert "https" in lowered
    assert "statistics" in lowered
