# Change Intake — Increment 3

PRD: factory/prds/003-proxmox.md
Date: 2026-12-22

## Summary <!-- required -->

Add a one-command installer for Proxmox VE that follows the community scripts' conventions and shared functions: `ct/spend-tracker.sh` on the host creates an unprivileged Debian 13 container, and `install/spend-tracker-install.sh` installs the latest GitHub release in it, without Docker, as a systemd service. The same script updates an installed app, with a database backup and a fallback to the previous version. The README gains a "Run on Proxmox" section. Two things about the existing product change: the default port moves from 8000 to 7736 everywhere, and the notes about the repository being private are removed. The maintainer makes the repository public by hand. The app itself gains no dependencies, and no data migration is needed.

## Behaviour Changes <!-- required -->

Every existing behaviour the PRD explicitly changes or removes, one row each:

| Change (quote the PRD) | Acceptance tests affected (AT-…) | What replaces them |
|---|---|---|
| "the README has a "Run on Proxmox" section (New Features, 4), and the notes about the repository being private are removed from both files. Everything else in them stays." | None | Nothing superseded. New tests cover the README and `RELEASING.md`. |
| "port **7736** replaces 8000 everywhere: the port the app listens on inside the Docker image, Docker's host port, `spend-tracker serve`, and the Proxmox container. `SPEND_TRACKER_PORT` and `--port` still override the host port and the local port, as today." | None | Nothing superseded. The Docker acceptance tests choose their own host port and stay unedited. New tests cover the new default. |

No acceptance test is superseded in this increment. The PRD says the words "reachable on :8000" in the description of one Docker test (in `tests/acceptance/test_f09_docker.py`) are out of date; that is docstring text only, and the file is not edited.

Unit tests to update, none of them acceptance tests, all in `tests/unit/test_docker_files.py`:

- `test_dockerfile_has_healthcheck_volume_port_and_cmd`, `test_compose_publishes_only_on_loopback` and `test_readme_uses_loopback_address`: the new port (named by the PRD).
- `test_readme_upgrading_covers_published_and_local_images`: its `docker login ghcr.io` assertion (not named by the PRD; see Conflicts 1).

## New Behaviour <!-- required -->

- **Install.** The pasted command runs `ct/spend-tracker.sh` as root on the Proxmox host. It uses the community repository's shared functions, loaded at run time, for the menu (default or advanced), storage selection, container creation, messages and closing URL. Defaults: unprivileged, Debian 13, 2 cores, 2048 MB, 6 GB, hostname `spend-tracker`, DHCP, amd64. A failed install stops with an error and prints no URL. The one step that fetches this repository's install script is a single marked block.
- **Installed app.** Latest release's source tarball; Python 3.12 through `uv`; dependencies from `uv.lock`; assets built with `scripts/build_assets.py`; the release version passed to the build. Systemd service `spend-tracker` under a dedicated non-root user on `0.0.0.0:7736`, starting on boot and restarting after a crash. Program in `/opt/spend-tracker`, data in `/var/lib/spend-tracker`, settings in `/etc/spend-tracker.env`. A `spend-tracker` command on root's PATH that runs as the service user with the service's settings.
- **Update.** `update`, or the ct script run inside the container: nothing to do on the latest release; otherwise stop, back up the database (only the latest backup kept), install, start, and check `/healthz` within 60 seconds. On any failure, restore the previous version and the database copy, start it and exit with an error naming the running version.
- **README.** "Run on Proxmox": the exact install command, container size, data location, updating, backup with Proxmox's container backup, password reset, create the account first and use HTTPS, and the note on install statistics.
- **Install statistics.** The shared scripts' own statistics and prompt are kept. This is the PRD's stated exception to "no telemetry", for the installer only. The app still sends nothing.
- **Needed to support it.** `shellcheck-py` as a dev dependency and `shellcheck` on both scripts in the `lint` check (`factory/stack.toml`); a CI run of install and update in a Debian 13 container with systemd, using an archive of the commit under test, which needs a way to point the scripts at that archive; `CHANGELOG.md` line for the port; the `serve` description in `factory/standards/design-standard.md`; `AGENTS.md` layout and commands; an ADR that amends ADR-007 (port, second deployment path).

## Contract Impact <!-- required -->

None.

Searched the active acceptance test files for `serve`, `--port`, `SPEND_TRACKER_PORT`, `healthz`, `EXPOSE`, `compose_project` and the port number. The only hits are `compose_project`, which does not change, and the out-of-date docstring noted under Behaviour Changes. The `reset-password` command and the help page text those tests check are unchanged.

## Conflicts <!-- required -->

1. **A unit test requires the note the PRD removes.** The PRD says the README checks in `tests/unit/test_docker_files.py` pass unedited apart from the port, but `test_readme_upgrading_covers_published_and_local_images` asserts `docker login ghcr.io` is in "Upgrading". Both cannot hold. Reading: the removal is stated explicitly, with its own examples, so that one assertion is removed or inverted. No acceptance test is involved.
2. **CI job names are fixed by a test.** `tests/unit/test_release_workflow.py::test_ci_job_names_are_unchanged` requires CI's jobs to be exactly `validate` and `docker`. The PRD asks for a new CI run of install and update but does not say this changes. Reading: keep the two jobs, and run the installer checks as steps inside them.
3. **The community script header names an author.** (From knowledge of that repository, not yet read in this run.) Its scripts carry an author line, while the project's rule allows no identifying string except `robearlam/spend-tracker`. The PRD says the community repository wins on convention, but does not say the privacy rule changes. Reading: keep the privacy rule; any author or source field holds only `robearlam/spend-tracker` or a link to it.
4. **"Builds the same way as the `Dockerfile`: Python 3.12 supplied by `uv`".** The `Dockerfile` takes Python from its base image and turns `uv` downloads off. Reading: the installer has `uv` provide Python 3.12, installed where the service user can read it; the `Dockerfile`'s method is unchanged.

## Assumptions <!-- required -->

- The PRD's `(assumed)` items are accepted as written.
- "Latest release" means GitHub's latest published release (not a draft or pre-release), and the version passed to the build is its tag without the `v`.
- The service and the `spend-tracker` command set the data directory to `/var/lib/spend-tracker` and the port is fixed at 7736. `SPEND_TRACKER_PORT` stays a Docker Compose setting; the app does not read it.
- "The command already shown on the 'Forgot your password?' page" is the page's existing "without Docker" command, `spend-tracker reset-password`. The page does not change.
- The community repository's current conventions and shared functions are read at Architecture, as the PRD asks; nothing about them has been verified here.
- The Proxmox section's subheadings must not reuse "Back up" or "Upgrading" as the start of a heading, because existing README tests take the first match.
- `factory/packs/` does not exist, so no pack needs apply.

## Risks <!-- required -->

- **Not tested on real Proxmox.** The factory has none; the installer is reported as not yet confirmed until the maintainer tests it. A container test does not cover the host script, the menu or container creation.
- **Sandbox access.** `factory/stack.toml` lists no `github.com` or `raw.githubusercontent.com` among its sandbox domains. Architecture may be unable to read the community repository unless that access is granted. The sandbox also has no Docker (ADR-007), so the container run is verified only in CI or by the maintainer.
- **Upstream drift.** The shared functions are loaded from the community repository's branch at run time, so an upstream change can break the installer with no change here. They run as root on the Proxmox host.
- **Override of the install-script download and of `update`.** If the shared functions offer no setting for these, the override depends on their internals.
- **Published image lags the compose file.** Until a release includes this change, a fresh clone's `docker compose up -d` may pull the `latest` image, which listens on 8000, while the new mapping points at 7736. The existing Docker tests build locally, so they will not catch it.
- **Older releases.** The installer and `main`'s scripts meet whatever release is latest. A tag `v0.2.0` exists; the service must pass the port explicitly, not rely on the release's default.
- **Rollback correctness.** The backup must be taken after the service stops, restoring must also deal with SQLite side files, and ownership must stay with the service user. The previous version has to remain runnable after being moved aside (a virtual environment holds absolute paths).
- **Plain HTTP on the network.** Unlike Docker's loopback default, the container listens on all interfaces, so whoever reaches it first creates the account. The PRD accepts this and asks the README to say so.
- **Order of release.** The install command works only once the repository is public and a release exists.
