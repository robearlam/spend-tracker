# Architecture Review — Increment 3

Date: 2026-12-22

## Summary <!-- required -->

The application architecture holds: same stack, layers, data model, UI and dependencies, with no migration. The only application change is the default port, 8000 to 7736. One new decision covers the Proxmox installer (ADR-010), and ADR-007 is amended for the port, the public repository and the second way to deploy.

**The community repository was not read.** The PRD asks for that before design, but this phase's sandbox allows no GitHub host, and the factory never allows agents a command that fetches it. ADR-010's statements about the shared functions come from memory and are listed there as unverified.

**Needed from the maintainer before the first installer task:** current copies of the community files listed in ADR-010 ("Read upstream first"), placed in `data/upstream/` where that task works. Without them the task stops.

Notes for Decomposition:

- Make reading those copies and checking ADR-010's assumptions the start of the first installer task, ahead of the scripts.
- The same task adds `shellcheck-py` (`uv add --dev shellcheck-py`) no later than it creates `ct/`, and creates both scripts together: `lint` checks both once `ct/` exists.
- Register the `installer` pytest marker in `pyproject.toml` with the first test that uses it (`--strict-markers`).
- The port change is independent of the installer and can go first. It updates the unit tests named in the intake, including the `docker login ghcr.io` assertion when the README note goes.
- Container tests cannot run in the factory's sandbox (no Docker); they are confirmed only in CI.

## ADR Changes <!-- required -->

- New: `factory/adr/ADR-010-proxmox-lxc-installer.md`.
- Amended: `factory/adr/ADR-007-deployment-ci-and-releases.md` (port 7736, public repository, Proxmox, CI step).
- Superseded: None.

## Contract Impact <!-- required -->

- `tests/acceptance/test_f09_docker.py` — `compose_project`: design keeps it working — the helper sets `SPEND_TRACKER_PORT` to a free port and runs `up -d --build`, so it maps to a locally built image listening on 7736; neither the helper nor the tests change. The ":8000" in one docstring is text only.
- `tests/acceptance/test_f01_login.py` — `reset-password`: design keeps it working — the CLI subcommand and the help page text are unchanged; the container's `spend-tracker` command is a separate shell wrapper around it.

No active acceptance test uses `serve`, `--port`, `SPEND_TRACKER_PORT` or `healthz`, and none defines a stand-in for them.

## Stack Changes <!-- required -->

`factory/stack.toml`:

- `lint`: also runs `shellcheck` on both installer scripts, only once `ct/` exists, so the check passes until then. The dependency is added by the task that adds the scripts.
- `permissions`: `uv run shellcheck`.
- `sandbox.domains`: unchanged. The PRD's Environment section asks for read access to `github.com` and `raw.githubusercontent.com`; agents get neither, as the factory allows no fetch command and no local check downloads from them. CI has its own network access.
- Environment and self-test: unchanged. No shellcheck self-test entry, because it would pass without shellcheck running until the scripts exist.

`AGENTS.md`: layout gains `ct/` and `install/`; `lint` description mentions shellcheck.

Unconfirmed: that `shellcheck-py` installs from a PyPI wheel here. If it only builds from source it will need `github.com`, and the task should stop and report that.

## Standards Changes <!-- required -->

- `design-standard.md`: `serve` default port 7736.
- `coding-standard.md`: a section on the installer shell scripts.
- `testing-standard.md`: a section on installer tests.
