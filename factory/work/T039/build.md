# Build Record — T039: Update a Proxmox install with fallback, and document running on Proxmox

Task: T039
Run: RUN-2026-12-22-T039-BUILD
Date: 2026-12-22
Commit: c4c063e

## Summary

- `update_script` in `ct/spend-tracker.sh` now updates to the latest release, following the plan's order: restore an interrupted update first, check for a newer release, stop the service, arm the restore trap, back up the database and version files, move the program aside, download, build, start and check `/healthz` for up to 60 seconds. Any failure after the stop restores the previous program, database and version files and then runs the shared `on_exit`.
- The test driver can publish releases that fail to build or fail to start (archive edits) and can run `update`.
- The README has a `## Run on Proxmox` section and the changelog has a line for the installer.
- `install/spend-tracker-install.sh`, app code, dependencies, schema and CI are unchanged.

**Not verified:**

- The installer is not confirmed on real Proxmox.
- The container tests (`-m installer`, including AT-102 to AT-106) were not run: there is no Docker here. They run in CI's `docker` job, which is not the required check, so its result must be looked at.
- The new driver code (`_with_fault`, `update`) and the script's restore path have therefore never been executed. Lint, shellcheck, mypy and the static unit tests are all that cover them. The upstream behaviour they rely on was checked by reading `data/upstream/`.

## Files Changed

- `ct/spend-tracker.sh`: `_st_wait_healthy`, `_st_restore`, `_st_restore_on_exit` and the new `update_script`, all outside the override block.
- `tests/support/installer.py`: faulty releases, `update()`, the `df` shim, docstring and section comments.
- `tests/unit/test_proxmox_scripts.py`: static checks from the Test Plan.
- `tests/acceptance/test_f11_proxmox_update.py`, `tests/acceptance/test_f11_proxmox_readme.py`: skip decorators and `PENDING` constants removed, plus the then-unused `import pytest` in the README module. No assertion changed.
- `factory/backlog/acceptance.toml`: AT-102 to AT-108 enabled.
- `README.md`, `CHANGELOG.md`.
- `factory/decisions.md`: decision log entries.

## Validation Evidence

| Command | Result |
|---|---|
| `factory/validate all` (first round) | FAIL, 4/5: ruff F401, unused `pytest` import in the README acceptance module. test: 2412 passed, 16 skipped |
| `factory/validate lint` (after the fix) | PASS (ruff, format, lint-imports 4 kept, bandit, hygiene, shellcheck) |
| `factory/validate all` (final) | PASS, 5/5: lint, typecheck (249 source files), build, test (2412 passed, 16 skipped), screens (19 passed) |

The skipped tests include the Proxmox update tests, reported as `needs Docker: set SPEND_TRACKER_INSTALLER_TESTS=1`.

An extra one-off check of the faulty-release archive helper with `uv run python -c` was denied by the session's permissions and was not run.

## Acceptance Tests Enabled

| AT | Test | Local result |
|---|---|---|
| AT-102 | `test_f11_update_installs_the_newer_release_and_keeps_data` | Not run (needs Docker) |
| AT-103 | `test_f11_update_on_the_latest_release_changes_nothing` | Not run (needs Docker) |
| AT-104 | `test_f11_only_the_most_recent_backup_is_kept` | Not run (needs Docker) |
| AT-105 | `test_f11_failed_build_leaves_the_old_version_running` | Not run (needs Docker) |
| AT-106 | `test_f11_release_that_fails_to_start_is_rolled_back` | Not run (needs Docker) |
| AT-107 | `test_f11_readme_gives_the_install_command` | Passed |
| AT-108 | `test_f11_readme_explains_how_to_run_it` | Passed |

## Assumptions and Follow-ups

- Check the CI `docker` job on the pull request for the installer tests.
- A release that cannot be downloaded has a driver fault (`DOWNLOAD_FAILS`) but no acceptance test; it takes the same restore path as a failed build.
- As the plan's Risks note, a power loss between the new version starting and success being recorded means the next `update` restores the older database.
