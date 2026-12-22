# ADR-007: Docker deployment, CI, releases and repository hygiene

## Status

Accepted (RUN-2026-12-20-PROJECT-ARCH)

## Context

The PRD requires a Docker image and `docker-compose.yml` (port 8000, `SPEND_TRACKER_PORT`, named volume, non-root), CI on GitHub Actions with `pip-audit` and `bandit`, semantic versioning with the version in `pyproject.toml`, and a manually triggered Release workflow that tests, bumps, tags, pushes `ghcr.io/robearlam/spend-tracker:X.Y.Z` and `:latest` for `linux/amd64`, and creates a GitHub Release. Nothing may identify a person except `robearlam/spend-tracker`. The factory writes the workflows but never runs a release.

## Decision

**Docker image** (`Dockerfile`, multi-stage, `linux/amd64`):

1. `builder` from `python:3.12-slim` with uv copied from `ghcr.io/astral-sh/uv` (pinned tag): `uv sync --locked --no-dev --no-editable` into `/app/.venv`; a separate step with the dev group runs `scripts/build_assets.py` so the compiled CSS and vendored JS are inside the installed package.
2. `runtime` from `python:3.12-slim`: copies `/app/.venv` only, creates user `app` (UID 10001), `VOLUME /data`, `ENV SPEND_TRACKER_DATA_DIR=/data`, `EXPOSE 8000`, `USER app`, `HEALTHCHECK` on `/healthz`, `CMD ["spend-tracker", "serve", "--host", "0.0.0.0", "--port", "8000"]`. `spend-tracker` is on PATH, so `docker compose exec app spend-tracker reset-password` works.

**Compose** (`docker-compose.yml`): service `app` with both `image: ghcr.io/robearlam/spend-tracker:${SPEND_TRACKER_VERSION:-latest}` and `build: .` (so `docker compose up -d --build` works without a registry login), `ports: "${SPEND_TRACKER_PORT:-8000}:8000"`, named volume `spend-tracker-data:/data`, `restart: unless-stopped`, optional `SPEND_TRACKER_SECRET_KEY` and `SPEND_TRACKER_SECURE_COOKIES`. `.env.example` documents the variables.

**Version:** `[project] version` in `pyproject.toml` is the only source, starting at `0.1.0`; the app reads `importlib.metadata.version("spend-tracker")`. `CHANGELOG.md` (Keep a Changelog) and `RELEASING.md` (when to bump MAJOR/MINOR/PATCH) are kept.

**CI** (`.github/workflows/ci.yml`, on push and pull request):

- `checks` job: `astral-sh/setup-uv` (pinned), `uv sync --locked`, `uv run playwright install --with-deps chromium`, `factory/validate lint typecheck build test`, then `uv export --locked --no-hashes --format requirements-txt` piped into `uv run pip-audit --strict -r /dev/stdin` (fails on known vulnerabilities).
- `docker` job: build the image, then `SPEND_TRACKER_DOCKER_TESTS=1 uv run pytest -m docker tests/acceptance` (compose up, create-account page on port 8000, data survives down/up, `id -u` is not 0).

**Release** (`.github/workflows/release.yml`): `on: workflow_dispatch` only, input `bump` (choice: major, minor, patch); `permissions: contents: write, packages: write`; jobs `test` (same as CI checks) then `release` (`needs: test`): `scripts/bump_version.py <part>` rewrites `pyproject.toml` and updates `uv.lock`, commits `Release vX.Y.Z` to `main` as `github-actions[bot]`, tags `vX.Y.Z`, pushes both, `docker/build-push-action` for `linux/amd64` with both tags, `gh release create vX.Y.Z --generate-notes`. Action versions pinned to major tags; no third-party secrets.

**Repository hygiene:** `scripts/check_repo_hygiene.py` (in `lint`) scans tracked files outside `factory/` and `.factory/` for local home paths (`/Users/`, `/home/<name>/`), email addresses other than `noreply` forms, 13 to 19 digit card-like numbers, and any term in an optional, git-ignored `.hygiene-denylist` file (one term per line) that the maintainer keeps locally, so the forbidden names themselves are never committed. Other project files: `LICENSE` (MIT), `SECURITY.md` (GitHub private vulnerability reporting), `README.md` (no bank names; Layouts A to C with fictional data), `THIRD_PARTY_NOTICES.md`.

## Consequences

- `docker compose up -d` works from a clone with no registry access; `docker compose pull` works once images are public or after `docker login ghcr.io`.
- The release workflow cannot be run by the factory; its logic (bump, gating) is unit-tested and its structure is checked by a test.
- If `main` is protected, the maintainer must allow GitHub Actions to push the bump commit (README/RELEASING note).
- Docker checks are only verified in CI or by the maintainer, because the agents' sandbox has no Docker.

## Alternatives Considered

- **Single-stage image:** ships build tools and Node; larger attack surface. Rejected.
- **Version from git tags (setuptools-scm / hatch-vcs):** the PRD wants the version in `pyproject.toml`. Rejected.
- **release-please / semantic-release:** automatic releases on merge; the PRD wants manual-only releases. Rejected.
- **Image only (no `build:` in compose):** a private GHCR image would block first-time users. Rejected.
- **Committing a bank-name denylist:** the denylist itself would name banks. Rejected for a local, git-ignored file.

## Amendment (2026-12-22): the version comes from release tags

The first run of the Release workflow failed: it pushed a `Release vX.Y.Z` commit straight to `main`, and `main`'s protection (the required `validate` check, administrators included) refused it. The PRD's Feature 10 was changed by the maintainer the same day, and this amendment replaces the **Version** and **Release** paragraphs above and the consequence about allowing GitHub Actions to push.

**Version:** the newest release tag (`vX.Y.Z`) is the only source. `pyproject.toml` declares `dynamic = ["version"]`; the build backend is hatchling with hatch-vcs, which reads the tags. The compiled CSS and vendored JS are git-ignored, so they are listed under `[tool.hatch.build.targets.wheel] artifacts` to be packaged. The app still reads `importlib.metadata.version("spend-tracker")`. An image build has no git history, so the Dockerfile takes `ARG APP_VERSION` (default `0.0.0`) and sets `SETUPTOOLS_SCM_PRETEND_VERSION` from it in the builder stage.

**Release:** still `workflow_dispatch` only with the `bump` choice, plus a `dry_run` switch. Job `test` refuses any ref but `main` and runs the CI checks. Job `release` (`needs: test`) checks out the same commit with its tags, runs `scripts/bump_version.py <part>` (which now prints the highest release tag with that part raised, counting from `0.1.0` before the first release, and writes nothing), builds and pushes the image with `APP_VERSION`, then tags `vX.Y.Z`, pushes the tag only, and creates the GitHub Release. It never commits, so branch protection needs no exception.

**Kept:** `bump()` and `bump_pyproject()` in `scripts/bump_version.py` and the Feature 10 acceptance tests are unchanged. `bump_pyproject()` (reached with `--file`) is no longer used by a release.

**Alternatives considered:** a bypass for the workflow in the branch rules (classic protection has none for a required check, and it weakens the rule that everything on `main` passed `validate`); a release pull request (a second manual step for each release).

## Amendment (2026-12-22): port 7736, a public repository and a second way to deploy

From PRD `factory/prds/003-proxmox.md`.

**Port:** 7736 replaces 8000 wherever this ADR says 8000: `EXPOSE`, the health check, the image's `CMD`, the Compose mapping `127.0.0.1:${SPEND_TRACKER_PORT:-7736}:7736`, `.env.example`, the default of `spend-tracker serve --port`, and the README. `SPEND_TRACKER_PORT` and `--port` work as before. There is no fallback for 8000; `CHANGELOG.md` gets a line.

**Public repository:** the maintainer makes it public by hand. The notes about a private repository and `docker login ghcr.io` leave the README and `RELEASING.md`. This replaces the registry-login part of the first consequence.

**Proxmox:** ADR-010 adds an LXC install without Docker. It builds from a release's source tarball the way the Dockerfile does.

**CI:** the job names stay `validate` and `docker`; the installer's container tests are a step of `docker`.

**Consequence:** until a release includes this change, the published `latest` image listens on 8000, so `docker compose up -d` from a clone that pulls it does not answer on 7736. `docker compose up -d --build` does.
