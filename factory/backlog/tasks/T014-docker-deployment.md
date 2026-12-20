# T014 — Docker image, compose file and README
Epic: E5
Milestone: M1
Depends on: T002, T004
Size: M
Priority: 100
Acceptance tests: AT-051, AT-052, AT-053

## Summary

`docker compose up -d` starts the app on port 8000 with its data on a named volume, running as a non-root user, and the README tells any user how to run, back up and upgrade it.

## Scope

In scope (ADR-007):
- **Dockerfile** (multi-stage, `linux/amd64`): a builder with uv that installs the locked runtime dependencies and builds the CSS and vendored JS into the package; a slim runtime with only the virtualenv, user `app` (UID 10001), `VOLUME /data`, `SPEND_TRACKER_DATA_DIR=/data`, `EXPOSE 8000`, a `HEALTHCHECK` on `/healthz`, and `CMD ["spend-tracker", "serve", "--host", "0.0.0.0", "--port", "8000"]`. `spend-tracker` is on `PATH` so `docker compose exec app spend-tracker reset-password` works.
- **`docker-compose.yml`**: service `app` with both `image: ghcr.io/robearlam/spend-tracker:${SPEND_TRACKER_VERSION:-latest}` and `build: .`, `ports: "${SPEND_TRACKER_PORT:-8000}:8000"`, named volume `spend-tracker-data:/data`, `restart: unless-stopped`, optional `SPEND_TRACKER_SECRET_KEY` and `SPEND_TRACKER_SECURE_COOKIES`. `.env.example` documents the variables. `.dockerignore` keeps tests, factory files and local data out of the image.
- **CI**: the `validate` job keeps its name; a Docker step (or a second, non-required job) builds the image and runs `SPEND_TRACKER_DOCKER_TESTS=1 uv run pytest -m docker tests/acceptance`.
- **README, LICENSE (MIT), SECURITY.md, THIRD_PARTY_NOTICES.md**: README covers what the app is, the layouts it understands (A to C with fictional data from `scripts/make_sample_statements.py`), running with Docker, backing up (copy the volume, or the `.db` file with the app stopped), upgrading (`docker compose pull && docker compose up -d`), the forgotten-password command, and configuration variables. It names no bank or card issuer. `SECURITY.md` explains GitHub private vulnerability reporting. CHANGELOG and RELEASING come in M3.
- The Docker acceptance tests run only where Docker exists. In the factory sandbox they are reported as unverified, and CI is where they must pass.

Out of scope: the release workflow and publishing (M3), ARM images.

## Acceptance Criteria

- [ ] AT-051, AT-052 and AT-053 are enabled (skip decorator deleted, nothing else changed). They pass wherever `SPEND_TRACKER_DOCKER_TESTS=1` is set, and are skipped by `conftest.py` elsewhere; if Docker is unavailable to the agent, say so in the task report instead of claiming they ran.
- [ ] `docker compose config` is valid, the image runs as UID 10001 (`id -u` is not 0), and the app writes only under `/data`.
- [ ] The README has run, back up, upgrade and forgotten-password sections and names no bank, issuer or personal detail; `check_repo_hygiene.py` stays clean.
- [ ] Static tests (no Docker needed) check the Dockerfile has a non-root `USER`, a `HEALTHCHECK`, and the compose file has the port variable and the named volume.
- [ ] `factory/validate all` passes.

## Notes

- `tests/support/docker.py` creates the account by posting `username`, `password`, `confirm_password`, `currency`, `date_format` and `csrf_token` to `/setup`; these are the field names T001 uses.
- The container's first start generates `/data/secret_key`; AT-052 relies on it persisting in the volume.
