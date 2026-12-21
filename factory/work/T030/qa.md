# QA Review — T030: Running version shown, and upgrades keep data

Task: T030
Run: RUN-2026-12-21-T030-QA

## Verdict

Pass With Minor Issues

I reproduced `factory/validate all`. All 5 stages passed: lint, typecheck, build, test (2156 passed, 3 Docker tests skipped) and screens (19 passed). Nothing under `src/` changed. I found no blocking issue.

## Acceptance Criteria Review

- AT-080 and AT-081 enabled by deleting the decorators only: met. The diff of `tests/acceptance/test_f10_releases.py` removes the two `@pytest.mark.skip` lines and the now-unused `import pytest`. Docstrings and assertions are untouched. Both tests pass. `factory/backlog/acceptance.toml` flips both to `enabled = true`.
- `PENDING_VERSION` left in place unless ruff flags it: met. Ruff does not flag it. See Issue 1.
- One version source, and every place agrees: met. No `src/` change, and the existing integration tests for Settings, the auth page and the CLI stay green in the full run.
- Unit tests for `get_version` (metadata version, `0.0.0` on `PackageNotFoundError`): met in `tests/unit/test_version.py`. The monkeypatch is on the function's own module-level name in a unit test, which the standard allows.
- pyproject version equals installed metadata: met in `tests/integration/test_version_metadata.py`. The failure message points at `uv sync`.
- Integration test for an upgrade from 0004: met in `tests/integration/test_upgrade.py`. It migrates to 0004, inserts a category, an import batch and a transaction, and asserts `budget` is absent. It then starts the app through the shared `app_factory` fixture and asserts the row survives (5420), `alembic_version` equals head and `budget` exists. No released revision was edited. The test uses the shared fixture and defines no stand-in of an internal interface.
- No new route or template text, and 390 px rendering: met. The diff has no `src/` or template changes, and the screens run passed.
- `factory/validate all` passes: met, reproduced.

## Correctness Pass Findings

1. `PENDING_VERSION` unused (`tests/acceptance/test_f10_releases.py:18`): confirmed, but only a nit. The plan said to remove it only if ruff flags it, and editing that file beyond the decorators is discouraged. Non-blocking, Low.
2. Metadata test depends on the install being in sync (`tests/integration/test_version_metadata.py:12`): confirmed as intended behaviour. The plan lists this as the deliberate guard against a stale install after a bump, and the message names the fix. Not a defect. Rejected as an issue.
3. AT-081 only restarts a DB already at head (`tests/acceptance/test_f10_releases.py:94`): confirmed. The plan's Risks section records this, and the genuine upgrade proof is `tests/integration/test_upgrade.py`. The assertions are frozen, so nothing is to be done. Rejected as an issue.
4. Upgrade seed SQL coupled to the 0004 schema (`tests/integration/test_upgrade.py:32`): partly confirmed. The seed only runs against revision 0004, and later migrations do not change what it inserts into. It follows the pattern in `test_migrations.py`. Non-blocking, Low, and acceptable as is.

## Issues

1. Low, non-blocking: `PENDING_VERSION` is dead code in `tests/acceptance/test_f10_releases.py`. It blocks nothing because it has no behavioural effect, and ruff passes.
2. Low, non-blocking: the 0004 seed SQL in `test_upgrade.py` is tied to the old schema by design. A cosmetic note only.

No spec questions arose, so I added no decision-log entries.

## Test Coverage Review

- AT-080 would fail if the footer or the Settings page dropped the version. AT-081 is a weak proof of upgrade, which the plan acknowledges.
- `test_upgrade.py` would fail if a later migration lost transactions or added a required column without a default. It asserts the row, the head revision and a post-0004 table.
- The unit tests cover both branches of `get_version`. The metadata test covers drift between pyproject and the install.
- The earlier acceptance tests in `test_f10_releases.py` are unchanged except for the two decorators and the import removal, so no active assertion was weakened.
- Not run: Docker tests, which need `SPEND_TRACKER_DOCKER_TESTS=1` and are not in this task's criteria.

## Follow-ups

Candidate cleanup task: remove the unused `PENDING_VERSION` constant from `tests/acceptance/test_f10_releases.py` once the project's rule on touching frozen acceptance files allows it.
