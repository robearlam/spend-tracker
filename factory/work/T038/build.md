# Build Record — T038: Install Spend Tracker in a Proxmox LXC container with one command

Run: RUN-2026-12-22-T038-BUILD-REV3-2

## Summary

Fix pass for QA's blocking issue (issue 1): `Machine.sh` in `tests/support/installer.py` now runs
`bash -c`, not `bash -lc`. The install writes a login banner to a `profile.d` script, which a login
shell would add to the output of every later command.

What the driver runs was checked for a dependence on the login shell, by reading only:

- `uv`: upstream's `setup_uv` installs it to `/usr/local/bin`.
- The `curl` shim (`/usr/local/bin`) and `spend-tracker` (`/usr/bin`) are on the standard `PATH`
  that Docker gives `exec` for this image.
- The install script uses `$HOME`, which `docker exec` sets for root without a login shell.

No dependence was found. No assertion changed, and the shipped scripts are unchanged.

Earlier passes added the two installer scripts, the container test driver, unit tests, a CI step
and the ADR-010 amendment.

Two statements that belong to this task (criterion 10):

- **The installer is not yet confirmed on real Proxmox.** The factory has no Proxmox server, so
  the menu, container creation and the override taking effect on a host are untested.
- **The `ct` and `install` script templates were not supplied.** The existing upstream scripts
  `ct/babybuddy.sh` and `install/babybuddy-install.sh` were used as the reference instead. This was
  the orchestrator's decision (in `factory/decisions.md`), not maintainer approval. The maintainer
  should compare our two scripts against the website templates before submitting upstream.

**The container tests did not run.** Docker cannot be used here. AT-096 to AT-100 and the service
test are **not run**, not passing, so this fix is not proven in a container. CI's `docker` job is
their first run. That job is not the required check (ADR-010), so its result must be read before
merging.

## Files Changed

This pass:

- `tests/support/installer.py`: `Machine.sh` uses a non-login shell, with a comment saying why

## Validation Evidence

- `factory/validate all`: PASS 5/5. lint (includes `shellcheck` on both scripts), typecheck
  (249 files), build, test **2404 passed, 18 skipped**, screens **19 passed**.

## Acceptance Tests Enabled

No change in this pass.

| Test | Result here |
|---|---|
| AT-096 service runs without root | Not run (no Docker) |
| AT-097 release version, data apart | Not run (no Docker) |
| AT-098 data after a restart | Not run (no Docker) |
| AT-099 reset-password as root | Not run (no Docker) |
| AT-100 failed install prints no URL | Not run (no Docker) |
| AT-101 one marked override block | Passed |

## Assumptions and Follow-ups

- QA's non-blocking issues 2 to 6 were not changed in this pass.
- The test sets the same variables `build_container` exports; it can drift from upstream.
- Upstream behaviour was read from the supplied copies, which are a snapshot. The scripts load the
  live functions at run time.
- `COMMUNITY_SCRIPTS_URL` side effects, from a search of the copies (the plan asked for this):
  the header banner comes from the core repository, so it is unaffected. With statistics on,
  upstream's telemetry derives the repository name from this URL, so it would report
  `robearlam/spend-tracker`. An upstream add-on installed or updated in an environment that
  inherits the URL would look for its scripts in this repository and fail. Nothing in our install
  or update path breaks.
- Upstream's `update` helper asks the community website about the slug `spend-tracker`; an unknown
  slug updates normally.
- T039: fill in `update_script`; save and restore `~/.spend-tracker.pending` with the version
  file; implement `Machine.update` and the build-fails and start-fails releases.
- Upstream sends new scripts to its DevScripts repository, which matters for the later pull
  request.

## Standards Additions

- Installer paths: `/opt/spend-tracker`, `/var/lib/spend-tracker`, `/etc/spend-tracker.env`,
  `/usr/bin/spend-tracker`, unit `spend-tracker.service`.
- Test driver methods `Machine.wait_until_booted`, `wait_until_ready` and `kill_service` in
  `tests/support/installer.py`.
