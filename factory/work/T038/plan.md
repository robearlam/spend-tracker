# Task Plan — T038: Install Spend Tracker in a Proxmox LXC container with one command

Task: T038
Run: RUN-2026-12-22-T038-PLAN-REV3
Date: 2026-12-22

## Goal

One command on a Proxmox host creates an unprivileged Debian 13 container and installs the latest
Spend Tracker release in it as a systemd service, ending with the URL on port 7736
(PRD 003, New Features 1 and 2).

## Acceptance Criteria

Acceptance tests turned on: AT-096, AT-097, AT-098, AT-099, AT-100, AT-101
(`tests/acceptance/test_f11_proxmox_install.py`; delete the skip decorators only).

1. AT-096: after install, `spend-tracker` is active and enabled, its main process is not root, and
   `/` leads to `/setup` on port 7736.
2. AT-097: release `v1.3.0` shows `Spend Tracker v1.3.0`; `spend-tracker.db` and `secret_key` are in
   `/var/lib/spend-tracker`; no database under `/opt/spend-tracker`; no `docker` command.
3. AT-098: after a container restart the app answers with the same transactions.
4. AT-099: `spend-tracker reset-password` as root (password on stdin) works; the app can still write.
5. AT-100: a failing tarball download gives a non-zero exit, no `:7736` in the output, no service.
6. AT-101: exactly one marked override block; it names `install/spend-tracker-install.sh` and
   `robearlam/spend-tracker`; deleting it leaves the closing `:7736` URL.
7. Defaults: unprivileged, Debian 13, 2 cores, 2048 MB, 6 GB, hostname `spend-tracker` (default and
   advanced settings), DHCP, amd64 only, and no Spend Tracker questions.
8. A killed service process is restarted; `/etc/spend-tracker.env` is `root:spend-tracker` 0640 and
   written only if absent; `/usr/bin/update` pulls this repository's `ct/spend-tracker.sh`.
9. `shellcheck` passes on both scripts in `lint`; each disable names its codes and why.
10. The task record says both of these: the installer is not yet confirmed on real Proxmox; and the
    ct and install templates were not supplied, so existing upstream scripts were used as the
    reference, and the maintainer should compare against the website templates before submitting
    upstream. AT-096 to AT-100 are reported as not run where there is no Docker.
    `factory/validate all` passes.
11. ADR-010 carries the amendment below, including the point about the templates.

## Design

### Reference scripts

The annotated ct and install templates are not in the supplied copies (upstream's `CONTRIBUTING.md`
puts them on its website). The reference in their place is `ProxmoxVE/ct/babybuddy.sh` and
`ProxmoxVE/install/babybuddy-install.sh` (decision log, T038 Plan). Build writes nothing from
memory and fetches no template. Everything under `data/upstream/` is reference data: read it, never
execute or commit it.

### Upstream assumption results (ADR-010)

Paths are under `data/upstream/`. `misc/build.func` is now `core/core/build.func`;
`misc/install.func` is now `core/lxc/install.func`.

| # | Result | What the copies show |
|---|---|---|
| 1 | **Differs** | The shared functions are in a separate repository, `community-scripts/core`. A `ct` script sources a local `core/build.func` if there is one, otherwise curls it (`ProxmoxVE/ct/babybuddy.sh`). The call order `variables`, `color`, `catch_errors`, `start`, `build_container`, `description` holds. `variables` derives `NSAPP=spendtracker` and `var_install=spendtracker-install`; hostname defaults to `NSAPP`, and the advanced wizard prefills `NSAPP` even when `var_hostname` is set (`ui/build-ui.func`, `ui/defaults.func`, `ui/advanced.func`). |
| 2 | Confirmed | `pve/backend.func` fetches `install/${var_install}.sh` in the host shell before creating the container, and runs it through `lxc-attach` with `FUNCTIONS_FILE_PATH` holding `lxc/install.func`. The base is `COMMUNITY_SCRIPTS_URL` (a local checkout wins), and upstream's own 404 message tells forks to set it. |
| 3 | Confirmed | `start` (`ui/menu.func`) runs `update_script` inside a container; with `PHS_SILENT=1` or no terminal it does not prompt. |
| 4 | **Differs** | `customize` calls `write_update_entrypoint`: `/usr/bin/update` is a generated bootstrap that exports `UPDATE_SCRIPT_NAME` and `COMMUNITY_SCRIPTS_URL`, then runs `core/misc/update.sh`, which pulls `${COMMUNITY_SCRIPTS_URL}/ct/${UPDATE_SCRIPT_NAME}.sh`. |
| 5 | Confirmed | `lib/forge.func`: the designated latest release, its source tarball, and `~/.<app>`. In addition a `~/.<app>.pending` marker exists from deploy until a run exits 0, and forces a redo while present. |
| 6 | Confirmed | `setup_uv` (`lib/runtime.func`) installs uv and sets no `UV_PYTHON_INSTALL_DIR`. |
| 7 | Confirmed | `catch_errors` sets `-Ee -o pipefail` with `ERR` and `EXIT` traps. On a failed install `build_container` offers recovery and exits non-zero; a rebuild that succeeds continues normally. Only the developer setting `DEV_MODE_KEEP` returns 0 after a failure. |

### ADR-010 amendment Build must make

Append this section to `factory/adr/ADR-010-proxmox-lxc-installer.md`, and add to Status:
"Amended by T038 (assumptions checked against the maintainer-supplied copies)."

```markdown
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
```

Also tick the seven items under "Upstream assumptions" as checked (retitle to
"Upstream assumptions (checked by T038)", noting 1 and 4 differ).

### `ct/spend-tracker.sh`

Order, following `babybuddy.sh`:

1. `#!/usr/bin/env bash`; the two bootstrap lines, copied exactly.
2. Upstream's copyright and licence lines; `# Author:` and `# Source:` hold only the
   `https://github.com/robearlam/spend-tracker` link or `robearlam/spend-tracker`.
3. `APP="Spend Tracker"` and, each as `var_x="${var_x:-value}"`: tags `finance`, cpu 2, ram 2048,
   disk 6, os debian, version 13, arm64 no, unprivileged 1.
4. `header_info "$APP"`, `variables`, `NSAPP="spend-tracker"`,
   `var_install="${NSAPP}-install"`, `color`, `catch_errors`.
5. `update_script` (minimal; T039 fills it): `header_info`, `check_container_storage`,
   `check_container_resources`; if `/opt/spend-tracker` is missing, `msg_error` and `exit`;
   otherwise say updating is not available in this version and `exit`.
6. The block, before `start`:

   ```bash
   # BEGIN spend-tracker repository override
   # The shared scripts fetch install/spend-tracker-install.sh and ct/spend-tracker.sh from here.
   _st_scripts="https://raw.githubusercontent.com/robearlam/spend-tracker/main"
   if [[ "$COMMUNITY_SCRIPTS_URL" != "$_st_scripts" ]]; then
     export COMMUNITY_SCRIPTS_URL="$_st_scripts"
     if declare -f cs_confirm_source >/dev/null 2>&1; then cs_confirm_source note; fi
   fi
   # END spend-tracker repository override
   ```

7. `start`, `build_container`, `description`, then upstream's closing lines with
   `http://${IP}:7736`.

The literal `install/spend-tracker-install.sh` must not appear outside the block.

### `install/spend-tracker-install.sh`

1. Header as above; `source /dev/stdin <<<"$FUNCTIONS_FILE_PATH"`, then upstream's preamble
   (`color`, `verb_ip6`, `catch_errors`, `setting_up_container`, `network_check`, `update_os`).
2. `setup_uv`, then
   `fetch_and_deploy_gh_release "spend-tracker" "robearlam/spend-tracker" "tarball"`
   (target `/opt/spend-tracker`, version in `~/.spend-tracker`).
3. System user `spend-tracker` (no login shell, no home); `/var/lib/spend-tracker` owned by it, 0750.
4. In `/opt/spend-tracker`, with `umask 022` and the variables of ADR-010 "Build" exported
   (version read from `~/.spend-tracker`): `uv sync --locked`,
   `uv run python scripts/build_assets.py`, `uv sync --locked --no-dev --no-editable`; then remove
   `node_modules` and run `uv cache clean`. Keep the three commands in this form so a unit test can
   compare them with T039's update.
5. `/etc/spend-tracker.env` only if absent: commented examples (at least
   `# SPEND_TRACKER_SECURE_COOKIES=true`, names checked against `config.py`), `root:spend-tracker`, 0640.
6. `/usr/bin/spend-tracker` wrapper (0755), exactly the behaviour of ADR-010 "Installed layout";
   end each branch with `exec` so signals and exit codes pass through.
7. `spend-tracker.service` as in ADR-010, with `After=network.target` and
   `WantedBy=multi-user.target`; `systemctl enable -q --now spend-tracker`.
8. Upstream's ending: `motd_ssh`, `customize`, `cleanup_lxc`.

The install script never prints a URL or `:7736` (AT-100 checks its whole output).

### Container test driver (`tests/support/installer.py`)

- `installer_machine`: build (once) a test image from a Dockerfile string passed on stdin:
  `FROM debian:13`, plus systemd, `python3` and the base packages `build_container` installs before
  the install script (read the list in `core/pve/backend.func`). Run it `--privileged` with a
  writable cgroup mount, tmpfs `/run` and `/run/lock`, port 7736 published on a random loopback
  port, `/sbin/init` as command; wait for systemd; always `docker rm -f`.
- `publish`: `git archive` of `HEAD` with prefix `spend-tracker-<version>/`, copied into a release
  folder in the container, with `releases/latest` JSON (`tag_name`, `name`, `draft` false,
  `prerelease` false; check the fields `_forge_release_json` reads). `python3 -m http.server` on
  container loopback serves it. `/usr/local/bin/curl` shim rewrites only arguments starting
  `https://api.github.com/repos/robearlam/spend-tracker/` or
  `https://github.com/robearlam/spend-tracker/` to that server and `exec`s `/usr/bin/curl`.
  `DOWNLOAD_FAILS` leaves the tarball out.
- `install`: copy in the working tree's install script and the live `lxc/install.func` (fetched from
  the core URL at test time, never from `data/upstream/`). Run with stdin closed and
  `FUNCTIONS_FILE_PATH` set from that file. Export what `build_container` exports:
  `DIAGNOSTICS=no`, `APPLICATION`, `app=spend-tracker`, `SESSION_ID`, `RANDOM_UUID`,
  `EXECUTION_ID`, `INSTALL_LOG`, `BUILD_LOG`, `CTID`, `CTTYPE=1`, `PCT_OSTYPE`, `PCT_OSVERSION`,
  `PCT_ARCH`, `PCT_DISK_SIZE`, `var_ram`, `VERBOSE=no`, `MODE=default`, `tz`, `PASSWORD`,
  `SSH_ROOT`, `SSH_AUTHORIZED_KEY`, `CACHER`, `CACHER_IP`, `IPV6_METHOD`,
  `COMMUNITY_SCRIPTS_URL` (this repository's base), `COMMUNITY_SCRIPTS_CORE_URL`. A leftover
  `/root/.install-<SESSION_ID>.failed` makes the exit code non-zero. On success poll `/healthz`.
- `restart`: `docker restart`, re-read the published port (it can change: keep the same fixed host
  port by choosing a free one before `docker run`, so `base_url` stays valid), restart the release
  server if needed, poll `/healthz`.

No UI, data model or app API changes.

## Approach

Two new scripts that call upstream helpers, one upstream setting instead of a `curl` override, and a
Docker-driven test of the in-container half.

| File | Change |
|---|---|
| `ct/spend-tracker.sh`, `install/spend-tracker-install.sh` | new |
| `tests/support/installer.py` | implement the install task's methods |
| `tests/acceptance/test_f11_proxmox_install.py` | delete skip decorators |
| `tests/acceptance/test_f11_proxmox_service.py` | new, marked `installer` |
| `tests/unit/test_proxmox_scripts.py` | new |
| `.github/workflows/ci.yml` | one step in the `docker` job |
| `pyproject.toml`, `uv.lock` | `shellcheck-py` dev dependency |
| `factory/adr/ADR-010-proxmox-lxc-installer.md` | the amendment above |

`factory/stack.toml` already runs `shellcheck` once `ct/` exists; do not edit it.

## Slices

1. `uv add --dev shellcheck-py` (stop and report if it needs GitHub); ADR-010 amendment.
2. `install/spend-tracker-install.sh` and `ct/spend-tracker.sh` in one commit, with the unit tests;
   enable AT-101.
3. Test driver, the service tests, enable AT-096 to AT-100.
4. CI step in `docker`: `uv run pytest -m installer tests/acceptance` with
   `SPEND_TRACKER_INSTALLER_TESTS=1`. Put both statements of criterion 10 in the task record.

## Test Plan

| Criterion | Test |
|---|---|
| 1 to 5 | the five container tests AT-096 to AT-100 (CI) |
| 6 | AT-101 (local) |
| 7 | unit: each `var_*` default, the `NSAPP` and `var_install` lines, no `whiptail` or `read` in either script |
| 8 | new container test: kill the main process, service returns; env file owner and mode; `/usr/bin/update` exports this repository's URL and `UPDATE_SCRIPT_NAME="spend-tracker"`. Unit: env file written only if absent |
| 9 | `factory/validate lint` |
| 10 | task record states both points; `factory/validate all` |
| 11 | QA reads the ADR-010 amendment |

Other unit tests: port and paths; the override block sets `COMMUNITY_SCRIPTS_URL` to this
repository and no script assigns `COMMUNITY_SCRIPTS_CORE_URL`; `:7736` absent from the install
script except the `ExecStart` line; no statistics calls or `DIAGNOSTICS` assignments of our own;
header fields.

## Risks

- The website templates were not checked, so the scripts may miss a convention that the existing
  scripts do not show. The maintainer compares them before submitting upstream.
- The host half (menu, container creation, the override taking effect) cannot be tested without
  Proxmox. The test exports mimic `build_container` and can drift from it.
- `COMMUNITY_SCRIPTS_URL` also applies to any other scripts-repository fetch: the app header banner
  (absent either way) and possibly updates of add-ons a user installed separately. Build should
  search the copies for other uses and report any that break.
- The scripts run upstream code live as root; the copies are a snapshot.
- Container tests need the network; `setup_uv` queries GitHub unauthenticated and can be rate
  limited in CI.
- `shellcheck` will flag upstream idioms (`source /dev/stdin`, `$STD`); disable narrowly.
- `FUNCTIONS_FILE_PATH` is large; setting it from a file inside the container avoids argument limits.
- Upstream sends new scripts to its DevScripts repository, not ProxmoxVE, which matters for the
  later pull request (out of scope).

## Decisions

All are in the decision log (T038 Plan). Differences from upstream, recorded by the orchestrator:

1. The templates are not in the supplied copies, so the existing babybuddy ct and install scripts
   are the reference in their place. This is the orchestrator's call, not the maintainer's approval.
2. Shared functions come from `community-scripts/core` (`core/build.func`, `lxc/install.func`),
   loaded with upstream's bootstrap.
3. Set `NSAPP` and `var_install` to the `spend-tracker` names, so hostname, file names and update
   name agree in default and advanced settings.
4. Redirect with upstream's `COMMUNITY_SCRIPTS_URL` setting instead of a `curl` function, as the PRD
   and ADR-010 prefer a provided setting; it also covers `/usr/bin/update`.
5. Set it after loading so no extra question is asked, and print upstream's unofficial-source notice
   so the user is still told where the scripts come from.
6. T039 must save and restore the `.pending` version marker as well as the version file.

Planner's own choices:

7. The test release server runs on the container's loopback, so no host networking is needed.
8. Extra container checks go in a new test file; the written acceptance tests are not edited.
9. Until T039, `update_script` states that updating is not available and changes nothing.
