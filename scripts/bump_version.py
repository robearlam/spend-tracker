#!/usr/bin/env python3
"""Compute the next MAJOR.MINOR.PATCH version and rewrite it in pyproject.toml.

Usage: uv run python scripts/bump_version.py {major,minor,patch} [--file PATH]

Prints only the new version on stdout. On error, prints a message on stderr and exits 1.
Only the standard library is used. Only the `version = "..."` line under `[project]` changes.
"""

import argparse
import re
import sys
import tomllib
from pathlib import Path

PARTS = ("major", "minor", "patch")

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


def main(argv: list[str] | None = None) -> int:
    default_file = Path(__file__).resolve().parent.parent / "pyproject.toml"
    parser = argparse.ArgumentParser(description="Bump the project version.")
    parser.add_argument("part", choices=PARTS)
    parser.add_argument("--file", type=Path, default=default_file)
    args = parser.parse_args(argv)
    try:
        version = bump_pyproject(args.file, args.part)
    except (ValueError, OSError, tomllib.TOMLDecodeError) as error:
        print(f"bump_version: {error}", file=sys.stderr)
        return 1
    print(version)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
