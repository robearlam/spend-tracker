# Task Plan — T039: Update a Proxmox install with fallback, and document running on Proxmox

Task: T039
Run: RUN-2026-12-22-T039-PLAN
Date: 2026-12-22

## Goal

Running `update` (or the ct script) inside the container moves Spend Tracker to the latest release, and puts the previous program and database back if that fails. The README explains how to run the app on Proxmox.

## Acceptance Criteria

1. On the latest release, `update` says so (naming the installed version), exits 0, does not stop or restart the service and creates no backup.
2. With a newer release, `update` exits 0, the footer shows the new version, all transactions are present, `/etc/spend-tracker.env` is unchanged, and `/var/lib/spend-tracker` holds the live database and one backup.
3. After two successive updates there is still only one backup.
4. A release that fails to download, build or answer `/healthz` within 60 seconds leaves the previous version running with the pre-update database, side files made by the new version removed, and file ownership unchanged. Exit is non-zero and the output contains `Update to vX failed: vY has been restored and is running` (or `... could not be restarted ...`).
5. A later good release installs after a rollback.
6. If `/opt/spend-tracker.previous` exists when `update` starts, it is restored before anything else is checked.
7. The restore runs from a trap armed after the service stops and disarmed only on success. The build is never called inside `if`, `||` or `&&`.
8. The README has a `## Run on Proxmox` section with the content listed under Design. No heading in it starts with "Back up" or "Upgrading".
9. `CHANGELOG.md` has a line for the Proxmox installer.
10. `factory/validate all` passes.

Acceptance tests turned on (delete the `skip` decorator only, plus the then-unused `PENDING` constant if ruff asks):

| AT | Test |
|---|---|
| AT-102 to AT-106 | the five tests in `tests/acceptance/test_f11_proxmox_update.py` (marked `installer`; run in CI, report as not run without Docker) |
| AT-107, AT-108 | the two tests in `tests/acceptance/test_f11_proxmox_readme.py` (must pass locally) |

## Design

### CLI surface: `update_script` in `ct/spend-tracker.sh`

Only the ct script changes among the shipped scripts. `install/spend-tracker-install.sh` is not edited. Everything from `# BEGIN spend-tracker repository override` to the end of the file stays as it is.

Order inside `update_script`:

1. `header_info`.
2. If `/opt/spend-tracker.previous` exists: warn that an earlier update was interrupted and run the restore. If the restore fails, `msg_error` and `exit 1`. This comes before the installation check, because the program folder may be missing.
3. `check_container_storage`, `check_container_resources`, then the existing "No installation found" check.
4. `rm -rf /opt/spend-tracker.old` (leftover from an earlier success).
5. `if check_for_gh_release "spend-tracker" "robearlam/spend-tracker"; then ... fi`, then `exit`. The not-newer path does nothing else; the shared function already prints `No update available: spend-tracker (1.2.0)`.
6. Inside the `if`:
   - `setup_uv`, `umask 022` (before the stop, so a failure here touches nothing).
   - Note `old` from `$HOME/.spend-tracker` and `new="${CHECK_UPDATE_RELEASE#v}"` for messages.
   - `systemctl stop spend-tracker`, then immediately `trap _st_restore_on_exit EXIT`.
   - Back up the database and save the version files.
   - `mv /opt/spend-tracker /opt/spend-tracker.previous`.
   - `fetch_and_deploy_gh_release "spend-tracker" "robearlam/spend-tracker" "tarball"`.
   - Build (plain call or inline statements).
   - `systemctl start spend-tracker`; poll health; on timeout `msg_error` and `exit 1`.
   - `mv /opt/spend-tracker.previous /opt/spend-tracker.old`, then immediately `trap on_exit EXIT` (disarm), then `rm -rf /opt/spend-tracker.old`.
   - `msg_ok` naming the new version.

Paths:

| What | Path |
|---|---|
| Database | `/var/lib/spend-tracker/spend-tracker.db` and `-wal`, `-shm`, `-journal` |
| Backup | `spend-tracker.db.backup`, `.backup-wal`, `.backup-shm`, `.backup-journal` beside it, made with `cp -a` |
| Version files | `$HOME/.spend-tracker`, `$HOME/.spend-tracker.pending` |
| Saved version files | `$HOME/.spend-tracker.backup`, `$HOME/.spend-tracker.pending.backup` (remove both before saving, so absence means "did not exist") |

Backup: remove all four old backup names first, then copy whichever live files exist.

Build: the same commands and exports as the install script, in the same order: `cd /opt/spend-tracker`; `UV_PYTHON_INSTALL_DIR=/opt/spend-tracker/.python`, `UV_PYTHON_PREFERENCE=only-managed`, `UV_PYTHON=3.12`, `UV_COMPILE_BYTECODE=1`, `SETUPTOOLS_SCM_PRETEND_VERSION="$(<"$HOME/.spend-tracker")"`; the three `$STD uv` lines; `rm -rf node_modules`; `$STD uv cache clean`.

Health check: poll `curl -fs -o /dev/null --max-time 2 http://127.0.0.1:7736/healthz` once a second for up to 60 seconds (use `SECONDS`).

Restore function (returns non-zero on failure; every step has its own `|| return 1`, because it runs with `errexit` off):

1. `cd /`; `systemctl stop spend-tracker`.
2. Only if `/opt/spend-tracker.previous` exists:
   - If `spend-tracker.db.backup` exists, remove the four live names and `cp -a` each existing backup back to its live name.
   - Put each version file back from its saved copy, or remove it if there is no saved copy (this removes a `.pending` the failed update created).
   - Last: `rm -rf /opt/spend-tracker`, `mv /opt/spend-tracker.previous /opt/spend-tracker`.
3. `systemctl reset-failed spend-tracker` (ignore its status; a crash loop can hit systemd's start limit), `systemctl start spend-tracker`, health check.

If the failure happened before the program was moved, nothing was changed, so the restore only starts the service.

Trap function, to this shape:

```bash
_st_restore_on_exit() {
  local rc=$?
  trap '' INT TERM   # the restore is not interruptible
  set +Eeu
  trap - ERR EXIT
  # stop_spinner; run the restore; print one of the two messages with msg_error
  ((rc == 0)) && rc=1
  (exit "$rc")       # upstream's on_exit reads $?
  on_exit
}
```

Messages: `Update to v${new} failed: v${old} has been restored and is running`, or `Update to v${new} failed: v${old} could not be restarted` (add a hint to check `journalctl -u spend-tracker`).

Define the helpers (`_st_...`) in the ct script above `update_script`, outside the override block.

### README: `## Run on Proxmox`, immediately before `## Run with Docker`

Use `###` subheadings only where useful (for example "Updating", "Backups", "Password reset"). Content:

- The command, alone on its own line in a code block, exactly: `bash -c "$(curl -fsSL https://raw.githubusercontent.com/robearlam/spend-tracker/main/ct/spend-tracker.sh)"`. Run it in the Proxmox VE host's shell as root.
- It works only once the repository is public and has a release.
- Default container: unprivileged Debian 13, 2 CPU cores, 2048 MB memory, 6 GB disk, hostname `spend-tracker`, DHCP, amd64.
- Open `http://<container-address>:7736` and create your account straight away: whoever gets there first creates it.
- Data (database and secret) is in `/var/lib/spend-tracker`. Optional settings are in `/etc/spend-tracker.env`, which updates keep.
- Updating: run `update` in the container's console. The name must appear as `` `update` `` in backticks or alone on a line (the test requires it). Say what happens: database backup (only the latest is kept), and the previous version is restored if the new one fails.
- Backing up: use Proxmox's own container backup.
- Password: `spend-tracker reset-password` in the container.
- Beyond the home network, put an HTTPS reverse proxy in front, set `SPEND_TRACKER_SECURE_COOKIES=true` in `/etc/spend-tracker.env` and run `systemctl restart spend-tracker`.
- The community scripts may offer to send install statistics to their own project; Spend Tracker itself sends nothing.

Fictional data only, and no identifying string but `robearlam/spend-tracker`.

### CHANGELOG

Under `[Unreleased]` / `Added`: a one-command Proxmox installer (LXC container) with `update` and automatic fallback to the previous version.

## Approach

Follow ADR-010 "Update and fallback" with its amendment (the version file plus `.pending` marker), using the shared helpers for the release check and download, and upstream's `ct/babybuddy.sh` shape for `update_script`. All logic stays in the two shipped scripts.

Facts checked in `data/upstream/core` that the code must respect:

- `silent()` (behind `$STD`) turns `set -Eeuo pipefail` back on, so `nounset` is active after the first `$STD` call. Write the new code to be nounset-safe.
- With `errexit` on, a loop or function ending on a false `[[ ... ]] && cp` fails. Use `if` blocks.
- `error_handler` and the INT and TERM handlers all end in `exit`, so an EXIT trap sees every failure. `catch_errors` set `trap on_exit EXIT`; chain it and restore it on disarm.
- `on_exit` removes `~/.*.pending` and cleans up only on exit 0.
- `PHS_SILENT=1` makes `start` run `update_script` without prompts.
- Re-read the relevant functions in `data/upstream/` before editing the script (ADR-010).

Existing unit tests constrain the ct script: no code line may contain the word `read` followed by a space, `whiptail` or `prompt_` (this includes message strings); every `shellcheck disable` comment gives codes and a reason; the last line stays the closing URL.

Files affected: `ct/spend-tracker.sh`, `tests/support/installer.py`, `tests/unit/test_proxmox_scripts.py`, the two acceptance modules (decorators only), `README.md`, `CHANGELOG.md`. No CI change: the `docker` job already runs `pytest -m installer`. No app code, dependency or schema change.

### Test driver (`tests/support/installer.py`)

Contracts in the docstrings are fixed. Update the module docstring and section comments that say "pending".

- `publish`: drop the `NotImplementedError`. Publish a tarball for `None`, `BUILD_FAILS` and `START_FAILS`. For the two faults, edit the `git archive` output in Python (`tarfile`, in memory) and keep the same top-level prefix:
  - `BUILD_FAILS`: replace the content of `scripts/build_assets.py` with `raise SystemExit(1)`.
  - `START_FAILS`: add `src/spend_tracker/db/migrations/versions/9999_installer_probe.py` (`revision = "installer_probe"`, `down_revision` = the current head, worked out from the highest numbered file, `upgrade` creates `PROBE_TABLE` with an integer primary key). In `src/spend_tracker/app.py`, add a `raise RuntimeError(...)` on the line after `upgrade_head(engine)` in `lifespan`. Assert the replaced text occurs exactly once, so a later refactor fails loudly. `upgrade_head` commits before the raise.
- `update()`: write `ct/spend-tracker.sh` from the working tree to `/root/spend-tracker.sh`; write a `/usr/local/bin/df` shim that answers exactly `df / -P` with a two-line table showing 10% use and passes every other call to `/usr/bin/df`; run `env PHS_SILENT=1 TERM=dumb DIAGNOSTICS=no bash /root/spend-tracker.sh </dev/null` through `self.sh` with `INSTALL_TIMEOUT_SECONDS`. On exit 0 call `wait_until_ready()`. The existing `curl` shim already covers the release lookup and tarball.

## Slices

1. Unit tests for the update script (see Test Plan), then `update_script` and its helpers in `ct/spend-tracker.sh`. Run `factory/validate lint` (shellcheck).
2. Driver: `publish` faults and `update`. Enable the five update tests. Run `typecheck` and `test`.
3. README section and CHANGELOG line; enable the two README tests.
4. `factory/validate all`. State in the build record that the installer is not confirmed on real Proxmox and that the container tests were not run locally.

## Test Plan

| Criterion | Tests |
|---|---|
| 1 | AT-103 `test_f11_update_on_the_latest_release_changes_nothing` |
| 2 | AT-102 `test_f11_update_installs_the_newer_release_and_keeps_data` |
| 3 | AT-104 `test_f11_only_the_most_recent_backup_is_kept` |
| 4 | AT-105 `test_f11_failed_build_leaves_the_old_version_running`, AT-106 `test_f11_release_that_fails_to_start_is_rolled_back` |
| 5 | AT-106 (retry with v1.3.1) |
| 6, 7 | new unit tests below, and review |
| 8 | AT-107, AT-108, existing README checks in `tests/unit/test_docker_files.py` |
| 10 | `factory/validate all` |

New unit tests in `tests/unit/test_proxmox_scripts.py` (static, no container):

- The ct script's `$STD uv` lines and its `export UV_*` and `SETUPTOOLS_SCM_PRETEND_VERSION` lines equal the install script's.
- In `update_script`, the interrupted-update restore comes before `check_for_gh_release`; `systemctl stop` comes before `trap _st_restore_on_exit EXIT`, which comes before the `mv` to `.previous`; `trap on_exit EXIT` comes after the health check.
- The script contains the health URL, the 60-second limit and both failure messages.
- The ct script never mentions `/etc/spend-tracker.env`.
- The README section has no heading starting "Back up" or "Upgrading".

## Risks

- The update path is only exercised by container tests in CI; Build cannot run them (no Docker). CI's `docker` job is where failures will show, and it is not the required check, so its result must be looked at.
- A real Proxmox install has never been tried; the menu, `update` command and resource checks remain unconfirmed.
- If the machine loses power after the new version has started but before success is recorded, the new version runs on reboot; the next `update` restores the older database and drops anything added in between. This follows ADR-010 and the window is at most about a minute.
- The 6 GB disk holds two program trees during an update; above 80% use the shared storage check asks before continuing and refuses when unattended.
- Upstream shared functions load at run time and can change.

## Decisions

Each is also in the decision log.

- The restore trap is armed on EXIT only and chains upstream `on_exit`: upstream's INT and TERM handlers end in `exit`, so all three cases of ADR-010 are covered and its messages are kept.
- Backup and saved-version file names are as in the Design table: ADR-010 names none.
- The restore puts back data only when `.previous` exists and moves the program back last: the backup is complete by then, and an interrupted restore is repeated next time.
- The test driver shims `df`: the test container shares the CI runner's disk, which could trip the 80% check.
- Faulty releases are archive edits in the driver: shipped code carries no test hooks.
- Update leaves the unit, the wrapper and the settings file as installed: ADR-010's steps do not rewrite them.
- The README section goes before "Run with Docker": the two sit together without splitting the Docker-only sections.
