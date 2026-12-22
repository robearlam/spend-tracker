# T039 — Update a Proxmox install with fallback, and document running on Proxmox
Epic: E13
Milestone: M5
Depends on: T038
Size: L
Priority: 410
Acceptance tests: AT-102, AT-103, AT-104, AT-105, AT-106, AT-107, AT-108

## Summary

Running the ct script inside the container, or `update`, moves the app to the latest release and puts the previous version and database back if that fails. The README explains running on Proxmox (PRD 003, New Features 3 and 4). Design: ADR-010, "Update and fallback".

## Scope

In scope:
- `update_script` in `ct/spend-tracker.sh`, following ADR-010's steps: nothing to do on the latest release; restore an interrupted update first; stop, back up the database and its side files (latest backup only), move the program aside, build, start, poll `/healthz` for 60 seconds; restore on any failure with `Update to vX failed: vY has been restored and is running`.
- The test driver: `update` in `tests/support/installer.py`, and `Fault.BUILD_FAILS` and `Fault.START_FAILS` in `publish` (the latter migrates the database, creating `PROBE_TABLE`, before failing).
- README: a "Run on Proxmox" section next to "Run with Docker", with the install command, default container size, data location, updating, backup with Proxmox's container backup, password reset, creating the account straight away, HTTPS reverse proxy beyond the home network, and the note on the community scripts' install statistics. Also say that the command works only once the repository is public and has a release.
- `CHANGELOG.md` line for the Proxmox installer.

Out of scope: moving data between Docker and Proxmox; keeping more than one backup; HTTPS setup.

## Acceptance Criteria

- [ ] AT-102 to AT-108 are enabled (skip decorator deleted only). AT-107 and AT-108 pass locally; AT-102 to AT-106 pass in CI, and are reported as not run where Docker is not available.
- [ ] The restore runs from a trap armed after the service stops and disarmed only on success, keeps ownership with the service user, and removes side files the new version made.
- [ ] An update keeps `/etc/spend-tracker.env`.
- [ ] No README subheading starts with "Back up" or "Upgrading" (existing tests take the first match).
- [ ] `factory/validate all` passes.

## Notes

- Read the copies in `data/upstream/` before changing either script (ADR-010).
