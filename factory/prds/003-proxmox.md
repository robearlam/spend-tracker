# Change PRD — Spend Tracker: Proxmox LXC installer

## Goal

Let anyone with a Proxmox VE server install Spend Tracker by pasting one command into the Proxmox shell. The script creates an LXC container, installs Spend Tracker in it, and finishes by printing the URL where the app can be reached. The experience follows the Proxmox community scripts (`https://github.com/community-scripts/ProxmoxVE`): the same opening questions, the same look and the same shared base scripts, so the installer can later be submitted to that repository as a pull request with little rework. The `robearlam/spend-tracker` repository becomes public as part of this change, because the installer downloads from it; the maintainer does that by hand.

## Changes to Existing Features

### Feature 9 and Feature 10 documentation: the README and RELEASING.md

**Today:** the README covers Docker only, and says "While the repository is private the image is private too, so run `docker login ghcr.io` before pulling". `RELEASING.md` has a matching "Private repositories" section.

**New:** the README has a "Run on Proxmox" section (New Features, 4), and the notes about the repository being private are removed from both files. Everything else in them stays.

Example: a reader following "Upgrading" sees `docker compose pull && docker compose up -d` with no mention of `docker login`.

**Acceptance tests affected:** none. AT-051 to AT-053 (Docker) and AT-073 to AT-081 (releases) must keep passing unedited, as must the README checks in `tests/unit/test_docker_files.py`, apart from the port (next section).

### Feature 9 (Docker deployment) and local runs: the default port

**Today:** the app is reached on port 8000, both with `docker compose up -d` (host port, configurable with `SPEND_TRACKER_PORT`) and with `spend-tracker serve` (configurable with `--port`). Many other applications use 8000.

**New:** port **7736** replaces 8000 everywhere: the port the app listens on inside the Docker image, Docker's host port, `spend-tracker serve`, and the Proxmox container. `SPEND_TRACKER_PORT` and `--port` still override the host port and the local port, as today.

These change together: the `Dockerfile` (`EXPOSE`, the health check and the start command), `docker-compose.yml` (the mapping becomes `127.0.0.1:${SPEND_TRACKER_PORT:-7736}:7736`), `.env.example`, the default in `src/spend_tracker/cli.py`, the README, and the `serve` command's description in the factory's design standard. Past factory records (the original PRD, earlier tasks, decisions and reports) are left as they were written.

Examples:
- Fresh Docker host, `docker compose up -d` → the create-account page is at `http://127.0.0.1:7736`; nothing listens on host port 8000.
- `SPEND_TRACKER_PORT=9000 docker compose up -d` → the app is at `http://127.0.0.1:9000`.
- The image's health check passes with the app listening on 7736 inside the container.
- `uv run spend-tracker serve` → the app is at `http://127.0.0.1:7736`; with `--port 9000`, at `http://127.0.0.1:9000`.
- No use of port 8000 remains in the `Dockerfile`, `docker-compose.yml`, `.env.example`, the README, `src/`, `ct/` or `install/`.

**Acceptance tests affected:** none need new assertions. AT-051 to AT-053 choose their own free port through `SPEND_TRACKER_PORT` and must keep passing unedited; the words "reachable on :8000" in AT-051's description are superseded by this section.

**Other tests affected:** in `tests/unit/test_docker_files.py`, `test_dockerfile_has_healthcheck_volume_port_and_cmd`, `test_compose_publishes_only_on_loopback` and `test_readme_uses_loopback_address` are updated to the new port.

Nothing else about the app, the Docker image or the Release workflow changes.

## New Features

### 1. One-command install from the Proxmox shell

The user pastes this into the Proxmox VE host's shell, as root:

```
bash -c "$(curl -fsSL https://raw.githubusercontent.com/robearlam/spend-tracker/main/ct/spend-tracker.sh)"
```

**Structure.** Two scripts, with the file names, layout and conventions of the community repository:
- `ct/spend-tracker.sh` runs on the Proxmox host: sets the defaults, asks the questions, creates the container, and holds the update function (Feature 3).
- `install/spend-tracker-install.sh` runs inside the new container and installs the app.

**Shared scripts.** Both use the community repository's own shared functions, loaded from that repository at run time; they are not copied into this one. The questions, defaults screen, progress messages, storage selection and container creation all come from there.

- The shared container-building function is expected to download the install script from the community repository, where Spend Tracker's does not exist yet. (assumed) While the installer lives in this repository, `ct/spend-tracker.sh` makes that one step use `install/spend-tracker-install.sh` from `robearlam/spend-tracker`, using a setting the shared scripts provide if there is one, and otherwise the smallest possible override. This is kept in one clearly marked block, so that deleting the block is the only change needed for the pull request.
- Before designing this, the factory reads the current community repository (its contribution guide, its templates, the shared functions, and one existing Python app's pair of scripts) and follows what it finds there. If that differs from this PRD on a matter of convention, the community repository wins, and the difference is recorded as a decision.

**Questions.** The standard community menu: default settings, or advanced settings (container ID, hostname, disk, CPU, memory, network bridge, static IP or DHCP, gateway, DNS, VLAN, SSH and so on). No extra Spend Tracker questions are asked: the account, currency and date format are set in the browser on first visit, as today.

**Install statistics.** The shared scripts' own install statistics, and any prompt they show about them, are kept as they are. This is an exception to the original PRD's "no telemetry" rule for the installer only: the app itself still sends nothing, and the installer adds no statistics of its own. The README mentions it.

**Default container:** unprivileged, Debian 13, 2 CPU cores, 2048 MB memory, 6 GB disk, hostname `spend-tracker`, DHCP, amd64 only.

**Finish.** The last lines printed in the Proxmox shell give the URL, with the container's real IP address, in the community scripts' standard closing format.

**How you'd know it works:**
- On a Proxmox host, paste the command and choose default settings → a new unprivileged Debian container named `spend-tracker` is running, and the output ends with a message like:
  ```
  Completed successfully!
  Spend Tracker setup has been successfully initialized!
  Access it using the following URL:
  http://192.168.1.50:7736
  ```
- Open that URL from another machine on the network → the create-account page.
- Choose advanced settings with static IP `192.168.1.60/24` and gateway `192.168.1.1` → the printed URL is `http://192.168.1.60:7736`.
- Cancel at the first menu → no container is created.
- The install step fails (for example, no internet access in the container) → the script stops with the shared scripts' error message, and never prints a URL.

### 2. Spend Tracker installed in the container

The app is installed and run directly in the container. Docker is not installed or used:

- It installs the **latest GitHub release** of `robearlam/spend-tracker` from its source tarball, never the tip of `main`.
- It builds the same way as the `Dockerfile`: Python 3.12 supplied by `uv`, dependencies from `uv.lock`, and the CSS and JavaScript built with `scripts/build_assets.py`. The installed app reports the release's version; the tarball has no git history, so the version is passed in, as the `Dockerfile` does.
- It runs as a systemd service, `spend-tracker`, under a dedicated non-root user, listening on `0.0.0.0:7736`. It starts on boot and restarts if it crashes.
- Program files are in `/opt/spend-tracker`. The database and session secret are in `/var/lib/spend-tracker`, so replacing the program never touches the data.
- Settings such as `SPEND_TRACKER_SECURE_COOKIES` go in an environment file, `/etc/spend-tracker.env`, which updates keep.
- `spend-tracker` is on root's PATH in the container and always runs as the service user with the service's settings, so the command already shown on the "Forgot your password?" page works as written.

The first visit goes through the existing create-account page, exactly as when running the app locally: no setup code and no account details asked for by the installer. The app is served over plain HTTP on the local network, so whoever opens it first creates the account. The README says to create the account straight away, and to put an HTTPS reverse proxy in front of it for anything beyond the home network.

**How you'd know it works:**
- The latest release is `v1.3.0` → the sidebar footer shows `Spend Tracker v1.3.0`, not `v0.0.0`.
- In the container, `systemctl is-active spend-tracker` → `active`; the service's process does not run as root.
- Restart the container → the app comes back at the same URL with its data.
- In the container, run `spend-tracker reset-password` and enter `new-password-123` twice → logging in with it works, all transactions are still there, and the app can still write to its database.

### 3. Updating

As with other community scripts, running the same script **inside the container** (or the `update` command the shared scripts install) updates the app to the latest release.

- Already on the latest release → it says so and changes nothing.
- A newer release exists → stop the service, copy the database to a backup beside it, install the new release, start the service. Database migrations run on start-up, as today.
- (assumed) Only the most recent backup is kept.
- **Fallback:** the previous version is kept until the new one is confirmed working. If the new release fails to download, build or start (its `/healthz` page doesn't answer within 60 seconds (assumed)), the script puts back the previous version and the database copy taken before the update, starts the service, and exits with an error saying which version is running.
- (assumed) While the installer lives in this repository, `update` runs this repository's script, not the community repository's.

**How you'd know it works:**
- Container on `v1.2.0` with transactions, `v1.3.0` published, run `update` → the footer shows `v1.3.0` and every transaction is still present.
- Run `update` again → a message that `v1.3.0` is already the latest; the service is not restarted.
- The new release's build fails → the app is running on `v1.2.0` with its data, and the script exits with an error.
- `v1.3.0` installs and migrates the database but its service then fails to start → `v1.2.0` and the pre-update database are put back, the app answers on the same URL with every transaction present, and the script exits with an error such as `Update to v1.3.0 failed: v1.2.0 has been restored and is running`.

### 4. Proxmox instructions in the README

A "Run on Proxmox" section, next to "Run with Docker", with: the install command, the default container size, where the data lives, how to update, how to back up (Proxmox's own container backup), how to reset a password, the advice on creating the account first and using HTTPS, and a note that the community scripts may offer to send install statistics to their own project.

**How you'd know it works:**
- Example: the "Run on Proxmox" section contains exactly `bash -c "$(curl -fsSL https://raw.githubusercontent.com/robearlam/spend-tracker/main/ct/spend-tracker.sh)"`.
- Example: the section names the data folder `/var/lib/spend-tracker`, port `7736`, and the commands `update` and `spend-tracker reset-password`; the folder and port match those in `install/spend-tracker-install.sh`.
- Example: the README and `RELEASING.md` no longer contain `docker login ghcr.io`.

## Compatibility

The only breaking change allowed is the port. The maintainer is the only user so far, so nothing is kept for installs on port 8000: no fallback and no upgrade instructions, just a line in `CHANGELOG.md`. The new image needs the new `docker-compose.yml`. No data migration is needed. Moving data from a Docker install to a Proxmox one is not covered.

## Stack Changes

- Bash scripts, following the community repository's conventions.
- (assumed) `shellcheck` (through the `shellcheck-py` dev dependency) runs on both scripts as part of `factory/validate lint`.
- At run time, on the user's Proxmox host only: the community repository's shared scripts, downloaded from GitHub.
- No new dependencies in the app itself.

## Out of Scope

- Opening the pull request against the community repository. This change only makes the scripts ready for it.
- ARM containers; virtual machines; Proxmox clusters beyond what the shared scripts already handle.
- Setting up HTTPS or a reverse proxy.
- Moving data between a Docker install and a Proxmox one.
- Changing the repository's visibility: done by the maintainer (see Environment).
- Cleaning the git history or the factory's working files.
- Docker inside the container.

## Environment

- **Going public (maintainer, by hand).** The maintainer has reviewed the repository's state and will make it public. The factory never changes the repository's visibility, never rewrites git history, and adds no clean-up task for either.
- The install command only works once the repository is public and has at least one GitHub release.
- **Testing.** The factory has no Proxmox server. (assumed) CI runs `shellcheck`, and runs the install and update steps in a clean Debian 13 container with systemd, using a source archive of the commit under test in place of the downloaded release. Once the change is built, the maintainer makes the repository public, publishes a release that includes it, and tests a real install on their own Proxmox server. The factory reports the installer as not yet confirmed on real Proxmox, and does not wait for that test to finish the increment.
- The factory and CI need read access to `github.com` and `raw.githubusercontent.com`. No accounts or secrets are needed.
