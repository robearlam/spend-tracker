# T028 — Version bump script
Epic: E9
Milestone: M3
Depends on: T014
Size: S
Priority: 300
Acceptance tests: AT-073, AT-074, AT-075, AT-076

## Summary

`scripts/bump_version.py` computes the next semantic version and rewrites the one version line in `pyproject.toml`, so the release workflow (T029) has a tested script to call.

## Scope

In scope (ADR-007, PRD Feature 10):
- `bump(version, part)` returns the next `MAJOR.MINOR.PATCH` for `part` in `major`, `minor`, `patch` (`minor` resets patch to 0; `major` resets minor and patch). A version that is not three non-negative integers, or an unknown part, raises `ValueError` with a plain message.
- `bump_pyproject(path, part)` rewrites only the `version = "..."` line under `[project]`, leaves every other byte of the file unchanged, and returns the new version. It refuses a file with no `[project] version`.
- A command line, run as `uv run python scripts/bump_version.py <part>`: bumps `./pyproject.toml`, prints the new version on stdout (so the workflow can capture it), exits 1 with a message on stderr on error. Optional `--file` for another path.
- Per ADR-007 the workflow also refreshes `uv.lock`; the script does not. It prints the version only and T029 runs `uv lock` afterwards.
- Unit tests in `tests/unit/test_bump_version.py`: table-driven bumps (including `0.1.0`, `1.9.9` and double-digit parts such as `1.2.10` to `1.2.11`), invalid input, comment lines and a `version` key in another table left alone, trailing newline kept.
- Turn on AT-073 to AT-076 by deleting their `skip` decorators only. The tests import `scripts.bump_version`; `scripts/` has no `__init__.py`, so check the import works under pytest (repo root on `sys.path`) and under `uv run python scripts/bump_version.py` (the script must not import `spend_tracker`), and add `scripts/__init__.py` only if the import needs it.

Out of scope: the workflow itself (T029), editing `uv.lock`, changelog edits, pre-release or build-metadata versions.

## Acceptance Criteria

- [ ] AT-073 to AT-076 are enabled with nothing else changed in `tests/acceptance/test_f10_releases.py`.
- [ ] Unit tests cover the three bumps, invalid versions and parts, and the "only the project version line changes" rule.
- [ ] Running the script on a temp copy of `pyproject.toml` prints the new version and changes exactly one line.
- [ ] The script contains no personal data and imports only the standard library.
- [ ] `factory/validate all` passes.

## Notes

- Never run the script against the real `pyproject.toml` in this task: the repository's version stays `0.1.0` until the maintainer releases.
