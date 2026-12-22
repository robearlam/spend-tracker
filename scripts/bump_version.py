#!/usr/bin/env python3
"""Compute the next MAJOR.MINOR.PATCH version from the repository's release tags.

Usage: uv run python scripts/bump_version.py {major,minor,patch} [--file PATH]

The version lives in git tags (`vX.Y.Z`); no file in the repository states it. The next version
is the highest release tag with one part raised. Before the first release the version counts as
0.1.0, so the first release is 0.2.0, 0.1.1 or 1.0.0. A commit that already has a release tag
is refused. Nothing is written: the release workflow tags the commit itself.

With `--file PATH` the script instead raises the `version = "..."` line under `[project]` in
that file and changes nothing else in it.

Prints only the new version on stdout. On error, prints a message on stderr and exits 1.
Only the standard library is used.
"""

import argparse
import re
import subprocess
import sys
import tomllib
from pathlib import Path

PARTS = ("major", "minor", "patch")
ROOT = Path(__file__).resolve().parent.parent
# What the version counts as while no release tag exists.
FIRST_BASE = "0.1.0"

_RELEASE_TAG = re.compile(r"v((?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*))", re.ASCII)

_VERSION = re.compile(r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)", re.ASCII)
_TABLE = re.compile(r"^\s*(\[\[?)\s*([^\]]+?)\s*\]\]?\s*(#.*)?$")
_VERSION_LINE = re.compile(r'^(\s*version\s*=\s*)"([^"]*)"(.*)$', re.DOTALL)


def bump(version: str, part: str) -> str:
    """Return `version` with `part` incremented and the lower parts reset to zero."""
    if part not in PARTS:
        raise ValueError(f"unknown part {part!r}; use one of: {', '.join(PARTS)}")
    match = _VERSION.fullmatch(version)
    if match is None:
        raise ValueError(f"version {version!r} must be three whole numbers like 1.2.3")
    major, minor, patch = (int(g) for g in match.groups())
    if part == "major":
        return f"{major + 1}.0.0"
    if part == "minor":
        return f"{major}.{minor + 1}.0"
    return f"{major}.{minor}.{patch + 1}"


def bump_pyproject(path: Path, part: str) -> str:
    """Bump the `[project]` version in `path`, leaving every other byte alone."""
    text = path.read_bytes().decode("utf-8")
    lines = text.splitlines(keepends=True)
    in_project = False
    for index, line in enumerate(lines):
        table = _TABLE.match(line.rstrip("\r\n"))
        if table is not None:
            in_project = table.group(1) == "[" and table.group(2) == "project"
            continue
        if not in_project:
            continue
        found = _VERSION_LINE.match(line)
        if found is None:
            continue
        new_version = bump(found.group(2), part)
        ending = "\r\n" if line.endswith("\r\n") else "\n" if line.endswith("\n") else ""
        suffix = found.group(3).rstrip("\r\n")
        lines[index] = f'{found.group(1)}"{new_version}"{suffix}{ending}'
        new_text = "".join(lines)
        if tomllib.loads(new_text).get("project", {}).get("version") != new_version:
            raise ValueError(f"could not safely rewrite the version in {path.name}")
        path.write_bytes(new_text.encode("utf-8"))
        return new_version
    raise ValueError(f"no double-quoted version found under [project] in {path.name}")


def _git(root: Path, *args: str) -> str:
    try:
        result = subprocess.run(  # noqa: S603  # fixed git command, no shell
            ["git", *args],  # noqa: S607  # git is looked up on PATH on purpose
            cwd=root,
            capture_output=True,
            text=True,
            check=False,
        )
    except FileNotFoundError:
        raise ValueError("git is not installed") from None
    if result.returncode != 0:
        raise ValueError(result.stderr.strip() or f"git {args[0]} failed")
    return result.stdout


def _release_versions(tags: str) -> list[tuple[int, int, int]]:
    """The versions of the tags that are exactly `v` plus three dot-separated numbers."""
    versions = []
    for line in tags.splitlines():
        found = _RELEASE_TAG.fullmatch(line.strip())
        if found is not None:
            major, minor, patch = (int(number) for number in found.group(1).split("."))
            versions.append((major, minor, patch))
    return versions


def next_from_tags(root: Path, part: str) -> str:
    """Return the version the next release of the repository at `root` gets."""
    released_here = _release_versions(_git(root, "tag", "--points-at", "HEAD"))
    if released_here:
        current = "{}.{}.{}".format(*max(released_here))
        raise ValueError(f"this commit is already released as v{current}")
    versions = _release_versions(_git(root, "tag", "--list"))
    latest = "{}.{}.{}".format(*max(versions)) if versions else FIRST_BASE
    return bump(latest, part)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Print the version the next release gets.")
    parser.add_argument("part", choices=PARTS)
    parser.add_argument(
        "--file", type=Path, help="raise the [project] version in this file instead of reading tags"
    )
    args = parser.parse_args(argv)
    try:
        if args.file is not None:
            version = bump_pyproject(args.file, args.part)
        else:
            version = next_from_tags(ROOT, args.part)
    except (ValueError, OSError, tomllib.TOMLDecodeError) as error:
        print(f"bump_version: {error}", file=sys.stderr)
        return 1
    print(version)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
