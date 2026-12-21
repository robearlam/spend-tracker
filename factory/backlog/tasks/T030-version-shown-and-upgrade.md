# T030 — Running version shown, and upgrades keep data
Epic: E9
Milestone: M3
Depends on: T014, T028
Size: S
Priority: 320
Acceptance tests: AT-080, AT-081

## Summary

The footer and Settings show the running version taken from `pyproject.toml`, and starting a new version on the same data runs migrations and keeps every transaction. Both already work in outline from M1; this task proves it and closes the gaps.

## Scope

In scope:
- Run AT-080 and AT-081 with their decorators removed (delete the `skip` lines only). If either fails, fix the app, never the test.
- The version is read once, from package metadata (`spend_tracker/version.py`). Check the three places it shows (the sidebar and phone footers in `frame.html`, the Settings card, `spend-tracker --version`) all agree, and that the login and create-account pages show it only if the design does.
- Unit tests for `get_version`: returns the metadata version; falls back to `0.0.0` when the package is not installed (monkeypatch `importlib.metadata.version` is allowed here: it is a unit test of that function, not an acceptance test).
- A test that the version in `pyproject.toml` and `importlib.metadata` match in the development environment (guards a stale install after the T028 bump).
- An integration test that starting the app on a data directory created at an older Alembic revision upgrades it to head and keeps rows (use the existing migration test helpers; do not edit a released revision).
- The footer and Settings version text keep working at 390 px (the `screens` run for `settings` and a phone page must still render).

Out of scope: checking GitHub for newer versions (PRD says later); showing a changelog in the app.

## Acceptance Criteria

- [ ] AT-080 and AT-081 are enabled with nothing else changed, and pass.
- [ ] `get_version` and the migration-upgrade integration test have tests as listed above.
- [ ] No new route and no new template text beyond what the PRD says.
- [ ] `factory/validate all` passes.

## Notes

- If AT-080 or AT-081 already passes without any app change, that is expected: say so in the build notes and still add the extra tests.
