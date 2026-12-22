# Increment Plan — Increment 3

Date: 2026-12-22

## Overview <!-- required -->

One new milestone, M5 "Install on Proxmox", in two epics and three tasks. T037 moves the port to 7736 and removes the private-repository notes; it is independent and goes first. T038 adds the two installer scripts and the install container tests; T039 adds updating with fallback and the README section. The design is ADR-010 and the amended ADR-007. No migration.

**Needed from the maintainer before T038:** current copies of the community repository's files listed in ADR-010, in `data/upstream/` (git-ignored) where the task runs. Without them T038 stops, and T039 waits for it.

The factory has neither Docker nor Proxmox: the installer container tests (AT-096 to AT-100, AT-102 to AT-106) and Docker tests run only in CI, and a real Proxmox install is the maintainer's test.

## Acceptance Test Changes <!-- required -->

- **New:** AT-090 to AT-095 (M5, T037) in `tests/acceptance/test_f09_port.py`; AT-096 to AT-101 (M5, T038) in `test_f11_proxmox_install.py`; AT-102 to AT-106 (M5, T039) in `test_f11_proxmox_update.py`; AT-107 and AT-108 (M5, T039) in `test_f11_proxmox_readme.py`.
- **Superseded:** None.

Test support: `tests/support/server.py` and `markdown.py` are new; `docker.py` can now use the compose file's default port and read health and published ports; `installer.py` is the installer driver, whose container methods T038 and T039 implement. `conftest.py` skips `installer` tests unless `SPEND_TRACKER_INSTALLER_TESTS=1`, and the marker is registered in `pyproject.toml`.

## Tasks <!-- required -->

- T037: port 7736 and private-repository notes (S).
- T038: one-command Proxmox install (L).
- T039: update with fallback, and the README section (L), after T038.

Nothing is carried over.
