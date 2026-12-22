# ADR-010: Proxmox LXC installer

Date: 2026-12-22

## Status

Accepted (RUN-2026-12-22-PROJECT-ARCHREV). Amended by T038 (assumptions checked against the maintainer-supplied copies).

## Context

PRD `factory/prds/003-proxmox.md` adds a second way to deploy: two Bash scripts in the style of `community-scripts/ProxmoxVE` that create a Debian 13 LXC container and run Spend Tracker in it without Docker, with an update that falls back to the previous version. The factory has no Proxmox server, and the agents' sandbox has no Docker.

The PRD asks for the community repository to be read before this design. It was not: the Architecture Review sandbox allows no GitHub host, and the factory never allows agents a command that fetches it. Everything here about its shared functions comes from memory and may be wrong or out of date.

## Decision

### Read upstream first

Agents cannot download from the community repository. The maintainer supplies copies of its current files in `data/upstream/` (git-ignored, never committed): the contribution guide, the `ct` and `install` templates, `misc/build.func`, `misc/install.func`, the other function files those two load, and one Python app's pair of scripts.

The first installer task reads them before writing any script and checks every item under "Upstream assumptions". Where upstream differs, upstream wins on convention (PRD): the task records a decision and adds an amendment to this ADR. If the copies are not there, it stops and reports that; it does not write the scripts from memory or try another way to fetch them.

### Files

- `ct/spend-tracker.sh` (host; also holds `update_script`) and `install/spend-tracker-install.sh` (container). No third shipped script: all installer logic is in these two, so they can move upstream as they are.
- The PRD's file names are kept even if upstream would derive `spendtracker` from the app name, because the install command is the user-facing contract. The display name is `Spend Tracker`; the hostname is `spend-tracker`.
- Upstream helpers are used for everything they cover (menu, messages, `setup_uv`, release check and tarball download). Neither script adds statistics of its own.
- Author and source header fields hold only `robearlam/spend-tracker` or a link to it.

### The one repository-specific block (ct script)

One block between `# BEGIN spend-tracker repository override` and `# END spend-tracker repository override`, such that deleting it is the only change needed for the pull request. It wraps `build_container` so that:

1. during that call only, a shell function `curl` replaces the URL ending in the community `install/<name>-install.sh` with this repository's `install/spend-tracker-install.sh` and passes every other argument through to `command curl`; then it is unset;
2. afterwards, the container's `/usr/bin/update` is rewritten to run this repository's `ct/spend-tracker.sh`.

If upstream offers a setting that redirects only the install script, use it in place of item 1. A setting that also moves where the shared functions come from is not acceptable.

### Installed layout

| What | Where |
|---|---|
| Program, virtual environment, uv-managed Python | `/opt/spend-tracker` (root-owned, read-only to the service; `.venv`, `.python`) |
| Database and secret key | `/var/lib/spend-tracker`, owned by the `spend-tracker` user, mode 0750 |
| Optional settings | `/etc/spend-tracker.env`, `root:spend-tracker`, mode 0640, shell syntax; created once with commented examples, never overwritten |
| Command | `/usr/bin/spend-tracker`, a wrapper written by the install script |
| Unit | `spend-tracker.service`: `User=spend-tracker`, `Restart=always`, enabled, `ExecStart=/usr/bin/spend-tracker serve --host 0.0.0.0 --port 7736` |

The wrapper is the only reader of the settings file, so the service and the command always get the same settings: it sources the file with auto-export, then sets `SPEND_TRACKER_DATA_DIR=/var/lib/spend-tracker` (after sourcing, so the file cannot move the data), changes to that folder, and runs `/opt/spend-tracker/.venv/bin/spend-tracker "$@"`, through `runuser -u spend-tracker --` when called as root and directly otherwise. The port is passed explicitly, so an older release with another default still listens on 7736.

### Build (install and update)

As in the Dockerfile, from the latest release's source tarball: `uv sync --locked`, `uv run python scripts/build_assets.py`, `uv sync --locked --no-dev --no-editable`, with `UV_PYTHON_INSTALL_DIR=/opt/spend-tracker/.python`, `UV_PYTHON_PREFERENCE=only-managed`, Python 3.12, `UV_COMPILE_BYTECODE=1`, and `SETUPTOOLS_SCM_PRETEND_VERSION` set to the release tag without `v`. `node_modules` and the uv cache are removed afterwards. The result must be readable by the service user.

### Update and fallback

1. No newer release: say so; touch nothing, do not stop the service.
2. If `/opt/spend-tracker.previous` exists, an earlier update was interrupted: restore it before doing anything else.
3. Stop the service. Replace the previous backup with a copy of `spend-tracker.db` and whichever of `-wal`, `-shm` and `-journal` exist, in `/var/lib/spend-tracker`, keeping ownership. Save the helper's installed-version file.
4. Move `/opt/spend-tracker` to `/opt/spend-tracker.previous` and build the new release at `/opt/spend-tracker`. The old tree is never run from the moved path: a virtual environment holds absolute paths, and moving it back makes them valid again.
5. Start the service and poll `http://127.0.0.1:7736/healthz` for up to 60 seconds.
6. Success: rename `.previous` out of the way, then delete it. The database backup stays.
7. Failure at any point after step 3: stop the service, put back the program tree, the version file and the database files (removing any side files the new version made), start the service, check `/healthz`, print `Update to vX failed: vY has been restored and is running` (or that it could not be restarted), and exit non-zero.

The restore runs from an `EXIT`/`INT`/`TERM` trap armed after the service stops and disarmed only on success, chained with any trap upstream sets. It must not rely on testing the build function's status in `if` or `||`, which turns `errexit` off inside it.

### Testing

- `shellcheck` (dev dependency `shellcheck-py`) on both scripts in `lint`. Any disable directive names its codes and says why.
- Unit tests read the scripts and README: port, paths, the override block, the README command, and that install and update run the same build commands.
- Container tests in `tests/acceptance/`, marked `installer`, skipped unless `SPEND_TRACKER_INSTALLER_TESTS=1`; CI runs them as a step of the `docker` job. A privileged `debian:13` container with systemd runs the real scripts with the real upstream functions, loaded as `build_container` loads them, with statistics turned off.
- The shipped scripts contain no test hooks. The source under test is substituted at the network edge: a `curl` shim on `PATH` inside the container sends requests naming `robearlam/spend-tracker` (release lookup and tarball) to a local server holding an archive of the commit under test, and passes all other requests through. Broken-build and fails-to-start releases are variants of that archive; the second must migrate the database before failing.

## Upstream assumptions (checked by T038)

Items 1 and 4 differ from upstream as supplied (see the amendment); the others are confirmed.

1. `ct` scripts load `misc/build.func` with `curl`, set `APP` and `var_*` defaults, call `header_info`, `variables`, `color`, `catch_errors`, then `start`, `build_container`, `description`.
2. `build_container` fetches `install/${var_install}.sh` with `curl` in the host shell, and runs it in the container with the shared functions in `FUNCTIONS_FILE_PATH`.
3. Running the `ct` script inside the container makes `start` call `update_script`; there is a way to run it without prompts.
4. `customize` writes `/usr/bin/update` pointing at the community `ct` script.
5. `check_for_gh_release` and `fetch_and_deploy_gh_release` use the latest published release, its tarball, and a version file in root's home folder.
6. `setup_uv` can install uv without fixing where Python goes.
7. `catch_errors` turns on `errexit` with an `ERR` trap that exits, and a failed install ends before the closing URL.

## Consequences

- Upstream is loaded at run time and runs as root on the host, so a change there can break the installer with no change here.
- The `curl` wrapper depends only on the install script's URL. If upstream stops fetching it that way, the install fails with a 404 rather than installing something else.
- Host menu and container creation are never tested by the factory or CI. The installer is reported as not confirmed on Proxmox until the maintainer tests it.
- The container tests need the network and can fail through upstream changes. The `docker` job is not the required check.
- The app, its dependencies and its database schema are unchanged, apart from the default port (ADR-007 amendment).

## Alternatives Considered

- **Copy the shared functions into this repository:** forbidden by the PRD.
- **A setting in the shipped scripts that points at a local archive:** test-only code that would go upstream and could redirect a root install. Rejected for the `curl` shim.
- **A third helper script for update and rollback:** easier to test, but the pull request would no longer be two scripts.
- **Versioned program folders with a `current` symlink:** cleaner switching, but departs from the community layout of `/opt/<app>`.
- **A local HTTPS stand-in for GitHub with a test certificate:** would also intercept uv's Python download from GitHub.

## Amendment: upstream as supplied (T038)

1. Shared functions live in `community-scripts/core`. Where this ADR says `misc/build.func` and
   `misc/install.func`, read `core/build.func` and `lxc/install.func`. The `ct` script loads them
   with upstream's two-line bootstrap (local checkout, else `curl`).
2. The `ct` script sets `NSAPP="spend-tracker"` and `var_install="${NSAPP}-install"` right after
   `variables`, outside the override block. This keeps the file names, the hostname in default and
   advanced settings, and the update script name as `spend-tracker`.
3. "The one repository-specific block": items 1 and 2 are replaced. The shared scripts provide a
   setting, `COMMUNITY_SCRIPTS_URL`, which moves the scripts base only; the shared functions keep
   their own `COMMUNITY_SCRIPTS_CORE_URL`. The block sets it to this repository's raw `main` URL
   before `start`, and prints upstream's unofficial-source notice (`cs_confirm_source note`, no
   question). Upstream then fetches `install/spend-tracker-install.sh` from this repository and
   writes a `/usr/bin/update` that runs this repository's `ct/spend-tracker.sh`. No `curl` function
   and no rewrite of `/usr/bin/update`. The Consequences bullet about the `curl` wrapper now applies
   to this setting.
4. "Update and fallback": the installed version is `~/.spend-tracker` plus a
   `~/.spend-tracker.pending` marker. Step 3 saves both (noting which exist); step 7 restores both
   exactly, removing a marker the failed update created.
5. "Read upstream first" lists the `ct` and `install` script templates. They were not supplied
   (upstream publishes them on its website). The existing scripts `ct/babybuddy.sh` and
   `install/babybuddy-install.sh` were used as the reference instead. The maintainer should compare
   our two scripts against the website templates before submitting upstream.
