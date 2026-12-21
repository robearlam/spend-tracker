# Build Record — T030: Running version shown, and upgrades keep data

Task: T030
Run: RUN-2026-12-21-T030-BUILD

## Summary

Enabled AT-080 and AT-081 by deleting their skip decorators. Both passed with no app change.
Added tests guarding `get_version`, the pyproject/metadata match, and an upgrade from a real
older schema (revision 0004) with a transaction row. That test passed too, so no migration
adds a required column without a default and no new Alembic revision was needed. No file under
`src/` changed. The `PENDING_VERSION` constant is left in place (ruff does not flag it); only
the now-unused `import pytest` was removed from the acceptance file, with no assertion changes.

## Files Changed

- `tests/acceptance/test_f10_releases.py`: removed two skip decorators and the unused `pytest` import.
- `factory/backlog/acceptance.toml`: AT-080 and AT-081 set to `enabled = true`.
- `tests/unit/test_version.py` (new): metadata version, and the `0.0.0` fallback.
- `tests/integration/test_version_metadata.py` (new): pyproject version equals installed metadata.
- `tests/integration/test_upgrade.py` (new): database at 0004 with a transaction is upgraded to head by app start-up; the row survives, `alembic_version` equals head, `budget` table exists.

## Validation Evidence

- `factory/validate all`: first run failed lint (F401 unused `pytest` import in the acceptance file); fixed.
- `factory/validate all` (second run): PASS 5/5.
  - lint: PASS (4 import contracts kept, hygiene clean)
  - typecheck: PASS (231 source files)
  - build: PASS
  - test: PASS, 2156 passed, 3 skipped (Docker tests, need `SPEND_TRACKER_DOCKER_TESTS=1`)
  - screens: PASS, 19 passed (settings and phone pages render)

## Acceptance Tests Enabled

- AT-080 `test_f10_footer_and_settings_show_the_running_version`
- AT-081 `test_f10_upgrading_keeps_all_transactions`

Both set `enabled = true` in `factory/backlog/acceptance.toml`.

## Assumptions and Follow-ups

- The `# pragma: no cover` on the `get_version` fallback is left as is; the new unit test covers it anyway.
- `PENDING_VERSION` is now an unused constant in the acceptance file; it can be removed in a later cleanup, since removing it was not required.

## Standards Additions

None.
