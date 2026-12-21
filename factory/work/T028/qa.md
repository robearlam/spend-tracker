# QA Review — T028: Version bump script

Task: T028
Run: RUN-2026-12-21-T028-QA

## Verdict

Pass With Minor Issues

`factory/validate all` reproduced: lint, typecheck, build, test (2135 passed, 8 skipped) and screens (19 passed) all PASS. No blocking issues.

## Acceptance Criteria Review

- `bump` results and resets (1.2.0 to 1.3.0, 1.3.0 to 1.3.1, 1.3.0 to 2.0.0, 1.2.10 to 1.2.11, 1.9.9 minor to 1.10.0): met. `scripts/bump_version.py:23-35`; `test_bump` is parametrised over these cases.
- Bad version or bad part raises `ValueError`: met. The regex is ASCII-only and has no leading zeros. The message names the allowed parts. Covered by `test_bad_version_is_refused` and `test_bad_part_is_refused`.
- `bump_pyproject` changes only the `[project]` version line: met. `test_only_the_project_version_line_changes` has comments, a decoy version in other tables, and an inline comment. `test_crlf_and_missing_trailing_newline_are_preserved` covers CRLF and no trailing newline. A missing version raises `ValueError` and leaves the file unchanged, covered by `test_missing_project_version_is_refused`. A missing file is reported as a stderr message by `main`.
- CLI: met. stdout is only the version, errors go to stderr with exit 1, and a bad part exits 2 via argparse. Covered by `test_cli_prints_only_the_new_version`, `test_cli_reports_errors_on_stderr`, `test_cli_bad_part_is_a_usage_error`. `test_script_runs_standalone` runs the script as a subprocess.
- Stdlib only, no personal data, `uv.lock` untouched: met. `test_script_imports_only_the_standard_library` checks imports, the hygiene check passed, and the diff touches no `uv.lock` or `pyproject.toml`.
- AT-073 to AT-076 enabled by deleting the four `skip` decorators only: met. The diff of `tests/acceptance/test_f10_releases.py` shows four removed decorator lines and nothing else. `factory/backlog/acceptance.toml` is flipped to `enabled = true` for those four. No `.github/` changes.
- `factory/validate all` passes and the real `pyproject.toml` is unchanged: met.
- Design-standard CLI conventions (0, 1, 2) are followed. No UI is involved, so no mockup comparison applies.

## Correctness Pass Findings

1. Table-header regex also matches array-element lines such as `["a"]`: confirmed, non-blocking. A stray match turns `in_project` off, so a later version line is missed. The result is a refusal ("no double-quoted version found"), never a wrong write. Outside normal use, since the real file has no such lines.
2. Non-atomic `write_bytes`: confirmed, non-blocking. The plan accepted this for a CI script. The new text is fully built and checked before the write.
3. `splitlines` splits on a lone `\r` and the other separators, but the ending logic handles only `\r\n` and `\n`: confirmed, non-blocking. A lone-`\r` terminator on the version line would be dropped. Lone `\r` is not a valid TOML newline and the project file uses `\n`.
4. UTF-8 BOM on line 1: confirmed, non-blocking. `[project]` on line 1 is not recognised and the script refuses. It fails safe.
5. Only double-quoted `version = "..."` is accepted: confirmed as a deliberate limit, non-blocking. The plan says single-quoted is unsupported, and the error message says "double-quoted". The message does not mention the quoted-key and dotted-key forms.
6. `PENDING_BUMP` constant now unused: spec question, not a defect. AGENTS.md says the delivering task only deletes the decorator and never edits the frozen module otherwise, and ruff passes. Decision logged to leave it.

## Issues

No blocking issues.

- Low, non-blocking: table-header detection can be fooled by array-element lines such as `["a"]` (finding 1). It refuses safely.
- Low, non-blocking: a lone `\r` line ending is dropped, and a UTF-8 BOM defeats `[project]` detection on line 1 (findings 3 and 4). Both are outside normal use, and the `tomllib` post-check limits the damage.
- Low, non-blocking: the write is not atomic (finding 2). The plan accepted this.
- Low, non-blocking: the error message for unsupported version forms names only the double-quoted case (finding 5).
- Spec question, non-blocking: the unused `PENDING_BUMP` constant (finding 6). Resolved in the decision log.

## Test Coverage Review

- Every criterion has a test that fails without the change: parametrised bump and invalid-input tests, byte-preservation tests, CLI tests through `main` and `capsys`, a standalone subprocess test, and an AST check for stdlib-only imports.
- The acceptance tests AT-073 to AT-076 pass and are unmodified apart from the decorators.
- No new stand-ins of internal interfaces. The tests use `tmp_path` only and never touch the real `pyproject.toml`.
- Not covered: BOM, lone `\r`, array-element lines, and the single-quote form. All are the non-blocking edges above.

## Follow-ups

Candidate follow-up task (low priority): harden `bump_pyproject`.

- Track multi-line arrays and strings (or use `tomllib` to locate the line).
- Strip a BOM.
- Preserve any line ending.
- Write via a temp file and rename.
- Broaden the error message to cover single-quoted, quoted-key and dotted-key forms.
