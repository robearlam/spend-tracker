# Build Record — T028: Version bump script

Task: T028
Run: RUN-2026-12-21-T028-BUILD

## Summary

Added `scripts/bump_version.py` (standard library only) with `bump`, `bump_pyproject` and `main`,
as the plan describes. `bump_pyproject` rewrites only the `version = "..."` line under `[project]`,
keeps line endings, comments and other tables, and checks the result with `tomllib` before writing.
The command line prints only the new version; errors go to stderr with exit 1, and a bad part
exits 2 through argparse.

One deviation from the plan's approach: Python 3.12's `Path.read_text` has no `newline` argument,
so the file is read and written as bytes (`read_bytes().decode`, `write_bytes(encode)`). This gives
the same byte-for-byte preservation. No `scripts/__init__.py` was needed: `import scripts.bump_version`
works under pytest and mypy as a namespace package. The real `pyproject.toml` was not touched.

Assumptions and follow-ups: single-quoted TOML versions are unsupported and refused with a message.
The `PENDING_BUMP` constant is left in the acceptance module. Nothing was changed in CI.

## Files Changed

- `scripts/bump_version.py` (new)
- `tests/unit/test_bump_version.py` (new)
- `tests/acceptance/test_f10_releases.py` (deleted four `skip` decorators only)
- `factory/backlog/acceptance.toml` (`enabled = true` for AT-073 to AT-076)

## Validation Evidence

- `factory/validate all` first round: lint, typecheck and test failed (Python 3.12 `read_text` has no
  `newline`; a lint rule on a non-Latin digit literal in a test). Fixed.
- `factory/validate all` second round: typecheck PASS (227 files), build PASS, test PASS
  (2135 passed, 8 skipped), screens PASS (19 passed), lint FAIL on one formatting line in
  `tests/unit/test_bump_version.py`. Fixed.
- `factory/validate lint`: PASS (ruff, format, import contracts 4 kept, bandit, hygiene clean).

The fixed line is a formatting-only change, so the test, typecheck, build and screens results from
the second round still apply.

## Acceptance Tests Enabled

- AT-073 `test_f10_minor_bump`
- AT-074 `test_f10_patch_bump`
- AT-075 `test_f10_major_bump`
- AT-076 `test_f10_bump_rewrites_the_version_in_pyproject`

All four pass and are set to `enabled = true` in `factory/backlog/acceptance.toml`.

## Standards Additions

None.
