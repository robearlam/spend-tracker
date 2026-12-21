#!/usr/bin/env python3
"""Fail if tracked files hold anything that could identify a person (ADR-007).

Scans files tracked by git, outside the factory-managed ``factory/``, ``.factory/`` and
``.claude/``, for local home paths, email addresses (other than ``noreply`` forms), card-like
numbers of 13 to 19 digits, and any term listed in an optional, git-ignored
``.hygiene-denylist`` (one term per line) that the maintainer keeps locally, so the forbidden
names are never committed.

Run with ``uv run python scripts/check_repo_hygiene.py``. Only file names, line numbers and
the kind of problem are printed, never the matching text.
"""

import os
import re
import subprocess
import sys
from collections.abc import Mapping
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIPPED_PREFIXES = ("factory/", ".factory/", ".claude/")  # all factory-managed
DENYLIST = ROOT / ".hygiene-denylist"

# Written so that this file does not match its own patterns.
HOME_PATH = re.compile(r"/Us" r"ers/|/ho" r"me/[A-Za-z0-9_.-]+/")
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+\.[A-Za-z0-9.-]+")
CARD_NUMBER = re.compile(r"(?<![\w.+/=-])\d{13,19}(?![\w.+/=-])")


def tracked_files() -> list[Path]:
    result = subprocess.run(
        ["git", "ls-files", "-z"],  # noqa: S607 - git is resolved from PATH on purpose
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    names = [name for name in result.stdout.split("\0") if name]
    return [ROOT / name for name in names if not name.startswith(SKIPPED_PREFIXES)]


def denylist_terms() -> list[str]:
    if not DENYLIST.exists():
        return []
    lines = DENYLIST.read_text(encoding="utf-8").splitlines()
    return [line.strip().lower() for line in lines if line.strip()]


def problems_in(line: str, terms: list[str]) -> list[str]:
    found: list[str] = []
    if HOME_PATH.search(line):
        found.append("local home path")
    if any("noreply" not in match.lower() for match in EMAIL.findall(line)):
        found.append("email address")
    if CARD_NUMBER.search(line):
        found.append("card-like number")
    lowered = line.lower()
    if any(term in lowered for term in terms):
        found.append("denylisted term")
    return found


def denylist_warning(env: Mapping[str, str], denylist_exists: bool) -> str | None:
    """A warning for CI runs that had no local denylist to check names against, else None."""
    if env.get("CI") and not denylist_exists:
        return "Warning: .hygiene-denylist not found; names are not checked against a denylist."
    return None


def main() -> int:
    warning = denylist_warning(os.environ, DENYLIST.exists())
    if warning:
        print(warning, file=sys.stderr)
    terms = denylist_terms()
    failures = 0
    for path in tracked_files():
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue  # binary file
        for number, line in enumerate(text.splitlines(), start=1):
            for problem in problems_in(line, terms):
                print(f"{path.relative_to(ROOT)}:{number}: {problem}")
                failures += 1
    if failures:
        print(f"Repository hygiene: {failures} problem(s)", file=sys.stderr)
        return 1
    print("Repository hygiene: clean")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
