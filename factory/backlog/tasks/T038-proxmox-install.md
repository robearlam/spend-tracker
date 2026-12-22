# T038 — Install Spend Tracker in a Proxmox LXC container with one command
Epic: E13
Milestone: M5
Depends on: None
Size: L
Priority: 400
Acceptance tests: AT-096, AT-097, AT-098, AT-099, AT-100, AT-101

## Summary

`ct/spend-tracker.sh` creates an unprivileged Debian 13 container on a Proxmox host and `install/spend-tracker-install.sh` installs the latest GitHub release in it as a systemd service (PRD 003, New Features 1 and 2). Design: `factory/adr/ADR-010-proxmox-lxc-installer.md`.

## Scope

In scope:
- **First, before writing any script:** read the maintainer-supplied copies of the community repository's files in `data/upstream/` (listed in ADR-010, "Read upstream first") and check every item under "Upstream assumptions". Where upstream differs, upstream wins on convention: record a decision and amend ADR-010. **If the copies are not there, stop and report it.** Do not write the scripts from memory or fetch them another way.
- `uv add --dev shellcheck-py`, no later than the commit that creates `ct/`. If it only builds from source and needs GitHub, stop and report that.
- Both scripts, together: defaults (unprivileged, Debian 13, 2 cores, 2048 MB, 6 GB, hostname `spend-tracker`, DHCP, amd64), the standard community menu with no extra questions, the closing URL with port 7736, the marked override block, the installed layout and the build of ADR-010. Author and source header fields hold only `robearlam/spend-tracker` or a link to it.
- The container test driver: implement the install task's methods in `tests/support/installer.py` (`installer_machine`, `publish` for a working release and `Fault.DOWNLOAD_FAILS`, `install`, `restart`), with the `curl` shim and local release server.
- CI: a step in the existing `docker` job that runs `uv run pytest -m installer tests/acceptance` with `SPEND_TRACKER_INSTALLER_TESTS=1`. Job names stay `validate` and `docker`.
- Unit tests that read the scripts: defaults, port, paths, the override block (both its items in ADR-010), and no statistics of our own.

Out of scope: `update_script` beyond what the ct template needs to be valid, and rollback (T039); the README section (T039); HTTPS; ARM; Docker in the container; opening the pull request upstream; changing the repository's visibility.

## Acceptance Criteria

- [ ] AT-096 to AT-101 are enabled (skip decorator deleted only). AT-101 passes locally; AT-096 to AT-100 are container tests that pass in CI, and are reported as not run where Docker is not available.
- [ ] Every upstream assumption in ADR-010 is confirmed, or its difference is recorded as a decision and an ADR amendment.
- [ ] `shellcheck` passes on both scripts as part of `lint`; any disable directive names its codes and says why.
- [ ] The service runs as `spend-tracker`, listens on `0.0.0.0:7736`, is enabled and restarts after a crash; program in `/opt/spend-tracker`, data in `/var/lib/spend-tracker`; `/etc/spend-tracker.env` is created once and never overwritten; `spend-tracker` on root's PATH runs as the service user with the service's settings.
- [ ] The installer is stated in the task's record as not yet confirmed on real Proxmox.
- [ ] `factory/validate all` passes.

## Notes

- `data/` is git-ignored, so the upstream copies must be in `data/upstream/` of the checkout or worktree where this task runs.
- Neither Proxmox nor Docker is available to the factory: the host menu and container creation are untested until the maintainer tries them.
