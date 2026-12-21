# Task Plan — T028: Version bump script

Task: T028
Run: RUN-2026-12-21-T028-PLAN
Date: 2026-12-21

## Goal

Add `scripts/bump_version.py`, a standard-library-only script that computes the next
`MAJOR.MINOR.PATCH` version and rewrites the single `version = "..."` line under `[project]` in
`pyproject.toml`. The release workflow (T029) will call it and capture the new version from stdout.
Nothing user-visible in the app changes.

## Acceptance Criteria

- `bump(version, part)` returns `1.2.0 -> 1.3.0` (minor), `1.3.0 -> 1.3.1` (patch), `1.3.0 -> 2.0.0`
  (major). Minor resets patch to 0; major resets minor and patch. Parts compare as integers, so
  `1.2.10 -> 1.2.11` and `1.9.9` minor gives `1.10.0`.
- A version that is not exactly three non-negative integers separated by dots (`1.2`, `1.2.3.4`,
  `1.2.x`, `v1.2.3`, `1.2.3-rc1`, `-1.2.3`, empty, whitespace) raises `ValueError` with a plain
  message. An unknown part (`foo`, `Minor`, empty) raises `ValueError` naming the allowed parts.
- `bump_pyproject(path, part)` changes only the `version = "..."` line inside the `[project]`
  table, leaves every other byte unchanged (comments, other tables with a `version` key, line
  endings, trailing newline), and returns the new version. A file with no `[project]` version
  raises `ValueError`. A missing file is reported by the command line, not by a traceback.
- Command line `uv run python scripts/bump_version.py <part> [--file PATH]`: default file is
  `pyproject.toml` at the repository root, prints only the new version on stdout, exits 0. On
  any error it prints a message on stderr, prints nothing on stdout, and exits 1. A bad part
  (argparse choices) exits 2, argparse's usage-error code.
- Running it on a temp copy of `pyproject.toml` prints the new version and changes exactly one
  line.
- The script imports only the standard library, contains no personal data, and never touches
  `uv.lock`.
- AT-073 to AT-076 (`test_f10_minor_bump`, `test_f10_patch_bump`, `test_f10_major_bump`,
  `test_f10_bump_rewrites_the_version_in_pyproject`) are enabled by deleting their `skip`
  decorators only. `PENDING_BUMP` becomes unused and is deleted along with them only if lint
  (ruff F841 does not apply to module constants, so likely nothing is required) demands it. Prefer
  leaving the constant alone, since the task says the assertions and inputs are not edited.
- `factory/validate all` passes. The real `pyproject.toml` stays at `0.1.0`.

## Design

CLI surface only.

```
uv run python scripts/bump_version.py {major,minor,patch} [--file PATH]
```

- stdout: the new version followed by a newline (for example `0.2.0`), nothing else.
- stderr: `bump_version: <message>` on error. Exit codes 0, 1 (bad version, no `[project]
  version`, unreadable file) and 2 (usage error).
- Module API, fully typed:
  - `PARTS = ("major", "minor", "patch")`
  - `bump(version: str, part: str) -> str`
  - `bump_pyproject(path: Path, part: str) -> str`
  - `main(argv: list[str] | None = None) -> int`
- Shape of the script: shebang, module docstring, `main() -> int`, and
  `if __name__ == "__main__": raise SystemExit(main())`, per the scripts standard.

## Approach

- Parse with `re.fullmatch(r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)", version)` using ASCII
  digits (`re.ASCII`) so Unicode digits are rejected. Leading zeros are rejected, which keeps the
  result canonical. Convert to ints and build the result by part.
- `bump_pyproject` reads text with `Path.read_text(encoding="utf-8", newline="")`, so line endings
  are preserved. It scans line by line with `splitlines(keepends=True)`, tracking the current table
  from lines matching `^\s*\[([^\]]+)\]\s*(#.*)?$` (array-of-tables `[[x]]` also ends the
  `[project]` table). Inside the `[project]` table, the first line matching
  `^(\s*version\s*=\s*)"([^"]*)"(.*)$` is rewritten by substitution that keeps the prefix, the
  suffix (such as a trailing comment) and the line ending. Comment lines never match because the
  pattern is anchored on `version`. No match raises `ValueError("no version found under [project]
  in <name>")`. Write back with `write_text(..., newline="")` only after the new text is built, so
  a failure never leaves a half-written file. The read-modify-write is not atomic, which is fine
  for a CI script.
- A line-based rewrite rather than a TOML library keeps every other byte intact. `tomllib` is
  stdlib but cannot round-trip, so it is used only to confirm the result: after rewriting, the
  new text is parsed with `tomllib.loads` and `project.version` is checked to equal the new
  version before writing. This guards against a clever line shape that the regex misread.
- Single-quoted TOML strings (`version = '1.2.0'`) are not supported. The refusal message says so;
  the project always uses double quotes.
- `main`: `argparse` with positional `part` (choices from `PARTS`) and `--file` (default
  `Path(__file__).resolve().parent.parent / "pyproject.toml"`). Catch `ValueError` and `OSError`
  only (never bare `Exception`). Print the version with `print` (allowed in scripts; the "no print"
  rule is for `src/`).
- Import check: `tests/__init__.py` exists, so pytest's default prepend mode puts the repository
  root on `sys.path`. `import scripts.bump_version` should therefore resolve `scripts` as a
  namespace package with no `__init__.py`. Verify first with the enabled acceptance tests. Add
  `scripts/__init__.py` only if the import fails under pytest, or mypy reports duplicate-module
  trouble with `explicit_package_bases`. The script itself imports nothing from `spend_tracker`.
- Files: new `scripts/bump_version.py`, new `tests/unit/test_bump_version.py`, edit
  `tests/acceptance/test_f10_releases.py` (delete four decorators), and possibly new
  `scripts/__init__.py`.

## Slices

1. Write `tests/unit/test_bump_version.py` first (red), importing with
   `importlib.import_module("scripts.bump_version")`, matching the acceptance test, so both entry
   styles are covered.
2. Implement `bump()` and make the table-driven bump and invalid-input tests pass.
3. Implement `bump_pyproject()` and its byte-preservation tests.
4. Implement `main()` with argparse and the CLI tests, running through `main([...])` with
   `capsys`, plus one subprocess run (`sys.executable scripts/bump_version.py patch --file
   <tmp>`) to prove the script works standalone with no `spend_tracker` import.
5. Delete the four `skip` decorators for AT-073 to AT-076. Confirm the import works with no
   `scripts/__init__.py`; add one only if needed.
6. Run `factory/validate all` (ruff format, mypy strict over `scripts` and `tests`, bandit, hygiene)
   and fix findings. Check `git diff --stat` shows `pyproject.toml` untouched.

## Test Plan

| Criterion | Proof |
|---|---|
| Three bumps and resets | Unit `test_bump_*`, parametrised: `0.1.0`, `1.2.0`, `1.3.0`, `1.9.9`, `1.2.10 -> 1.2.11`, `9.9.9 -> 10.0.0` for each part. AT-073 to AT-075. |
| Invalid version or part raises `ValueError` | Unit, parametrised over the bad versions in the criteria and bad parts, using `pytest.raises(ValueError, match=...)`. |
| Only the version line changes | Unit with a file holding a header comment, a `# version = "9.9.9"` comment line, `[tool.x] version = "5.0.0"` before and after `[project]`, a trailing newline, and an inline comment. Assert the new text equals the old with exactly that one line replaced. Also a CRLF file, and a file with no trailing newline. AT-076 covers the plain case. |
| No `[project] version` refused | Unit: a file with only `[tool.x] version`, a file with `[project]` but no version, and an empty file each raise `ValueError`, and the file is unchanged. |
| Command line prints version, one line changed | Unit via `main([...])` and `capsys`: stdout is exactly `0.2.0\n`, stderr empty, return 0, one line differs from the original. Error cases return 1 with stderr set and stdout empty. Bad part exits 2 (`SystemExit`). Missing file returns 1. |
| Standalone run, stdlib only | Unit `subprocess.run([sys.executable, "-I", script, "patch", "--file", tmp])` asserting stdout. Plus a test that parses the script with `ast` and asserts every import is a standard-library module (`sys.stdlib_module_names`). |
| No personal data, `factory/validate all` | The hygiene check in `factory/validate lint`; mypy strict and ruff in `typecheck` and `lint`. |

## Risks

- `import scripts.bump_version` under pytest might fail or collide in mypy. Mitigation: verify in
  slice 5, and add `scripts/__init__.py` only if needed. The existing tests load scripts by path,
  but AT-073 to AT-076 are frozen and import by module name.
- The line-based table tracking could misread unusual TOML such as a multi-line string that holds
  something shaped like `[project]`. The `tomllib` post-check turns that into a refusal instead of
  a wrong write. The project's own file is simple.
- The script must never be run on the real `pyproject.toml` in this task (task note). Tests use
  `tmp_path` only.
- The subprocess test depends on the interpreter running `scripts/bump_version.py` by path. `-I`
  isolated mode keeps it deterministic, and no network or working-directory assumption is made.

## Decisions

- Reject leading zeros and non-ASCII digits in versions (`01.2.3`) — keeps the output canonical and
  matches semantic-version rules; the real file never has them.
- Verify the rewrite with `tomllib` before writing, while still editing by line — guarantees
  byte preservation and also catches a misread; `tomllib` is stdlib so the stdlib-only rule holds.
- Preserve line endings by reading and writing with `newline=""` — "every other byte unchanged"
  includes CRLF files.
- Usage errors (bad part) exit 2 through argparse, runtime errors exit 1 — matches the CLI
  convention in the design standard (0, 1, 2) while the task only names exit 1 for errors.
- Do not add `scripts/__init__.py` unless the import fails — the task says to add it only if
  needed, and a namespace package works with the repository root on `sys.path`.
- Leave the `PENDING_BUMP` constant in the acceptance module — the task allows deleting the
  decorators only; an unused module constant does not fail ruff.
