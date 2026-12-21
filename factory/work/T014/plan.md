# Task Plan — T014: Docker image, compose file and README

Task: T014
Run: RUN-2026-12-21-T014-PLAN
Date: 2026-12-21

## Goal

`docker compose up -d` on a fresh host starts Spend Tracker on port 8000 with its data on a named volume, running as the non-root user `app` (UID 10001). The README, LICENSE, SECURITY.md and THIRD_PARTY_NOTICES.md tell any user how to run, back up, upgrade and recover a forgotten password, and CI builds the image and runs the Docker acceptance tests.

## Acceptance Criteria

1. AT-051 (`test_f09_compose_up_shows_the_create_account_page`), AT-052 (`test_f09_data_survives_down_and_up`) and AT-053 (`test_f09_app_does_not_run_as_root`) in `tests/acceptance/test_f09_docker.py` are enabled by deleting the `@pytest.mark.skip(reason=PENDING)` lines (and the then-unused `PENDING` constant, which is not an assertion). No assertion, input or expected text changes. They pass where `SPEND_TRACKER_DOCKER_TESTS=1`, and are skipped by `tests/conftest.py` elsewhere. The agent sandbox has no Docker, so the task report must say they were not run locally; CI's `docker` job is where they must pass.
2. `docker compose config` is valid. The image's `USER` is `app` (UID 10001), and the app writes only under `/data` (database, `secret_key`).
3. `README.md` has sections for running with Docker, backing up, upgrading, forgotten password and configuration variables. It also covers what the app is, the layouts it reads (A to C, fictional data via `uv run python scripts/make_sample_statements.py <folder>`) and developing. It names no bank, card issuer or personal detail. `uv run python scripts/check_repo_hygiene.py` stays clean.
4. Static tests that need no Docker check that the Dockerfile has a non-root `USER`, a `HEALTHCHECK`, `VOLUME /data` and `EXPOSE 8000`. They also check that the compose file has the `SPEND_TRACKER_PORT` variable mapping and the named volume `spend-tracker-data:/data`.
5. `factory/validate all` passes.

PRD acceptance tests turned on: AT-051, AT-052, AT-053.

## Design

No UI, route or data model change. Two surfaces matter.

**Dockerfile** (repo root, multi-stage, `linux/amd64`):

- `builder`: `FROM python:3.12-slim`, with `COPY --from=ghcr.io/astral-sh/uv:<pinned tag> /uv /usr/local/bin/uv`.
  - Env: `UV_LINK_MODE=copy`, `UV_PYTHON_DOWNLOADS=never`, `UV_PROJECT_ENVIRONMENT=/app/.venv`.
  - Copy `pyproject.toml uv.lock README.md .python-version src frontend package.json package-lock.json scripts` into `/app`.
  - Step 1: `uv sync --locked` (dev group, for `nodejs-wheel`), then `uv run python scripts/build_assets.py`. This writes the compiled CSS and vendored JS into `src/spend_tracker/web/static/`.
  - Step 2: `uv sync --locked --no-dev --no-editable`. This removes the dev packages and installs the project as a wheel, now containing the built assets.
- `runtime`: `FROM python:3.12-slim`.
  - `useradd --uid 10001 --user-group --no-create-home app`, and `mkdir /data && chown app:app /data` before `VOLUME`, so a fresh named volume inherits ownership.
  - `COPY --from=builder /app/.venv /app/.venv`, `ENV PATH=/app/.venv/bin:$PATH SPEND_TRACKER_DATA_DIR=/data PYTHONUNBUFFERED=1`.
  - `VOLUME /data`, `EXPOSE 8000`, `USER app`, `WORKDIR /data`.
  - `HEALTHCHECK --interval=30s --timeout=5s --start-period=20s CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=3).status == 200 else 1)"`. The slim image has no curl.
  - `CMD ["spend-tracker", "serve", "--host", "0.0.0.0", "--port", "8000"]`.

**docker-compose.yml**:

```yaml
services:
  app:
    image: ghcr.io/robearlam/spend-tracker:${SPEND_TRACKER_VERSION:-latest}
    build: .
    ports:
      - "${SPEND_TRACKER_PORT:-8000}:8000"
    volumes:
      - spend-tracker-data:/data
    environment:
      SPEND_TRACKER_SECRET_KEY: ${SPEND_TRACKER_SECRET_KEY:-}
      SPEND_TRACKER_SECURE_COOKIES: ${SPEND_TRACKER_SECURE_COOKIES:-false}
    restart: unless-stopped
volumes:
  spend-tracker-data:
```

An empty `SECRET_KEY` falls through to the generated `/data/secret_key` (`load_secret_key` treats empty as unset). `SECURE_COOKIES` must default to `false`, not empty, because an empty string would fail the pydantic bool parse.

**.env.example**: documents `SPEND_TRACKER_PORT`, `SPEND_TRACKER_VERSION`, `SPEND_TRACKER_SECRET_KEY` (optional, leave blank to auto-generate) and `SPEND_TRACKER_SECURE_COOKIES` (set `true` behind HTTPS). It carries comments and placeholder values only. `.gitignore` already whitelists it.

**.dockerignore**: `.git`, `.github`, `.venv`, `node_modules`, `data`, `tests`, `factory`, `.factory`, `.claude`, `*.db*`, `.env`, `.env.*` (but `!.env.example`), caches (`__pycache__`, `.pytest_cache`, `.mypy_cache`, `.ruff_cache`, `.import_linter_cache`), `src/spend_tracker/web/static/css` and `.../vendor` (the image builds its own), and `.hygiene-denylist`.

**CI** (`.github/workflows/ci.yml`): `validate` is untouched. Add a second job `docker`, non-required, `runs-on: ubuntu-latest`, with these steps:

- checkout, `setup-uv`, `setup-python` 3.12;
- `uv sync --locked`;
- `docker build -t spend-tracker:ci .`;
- `SPEND_TRACKER_DOCKER_TESTS=1 uv run pytest -m docker tests/acceptance`, with the env set at step level.

The acceptance helper itself runs `compose up -d --build`, so the explicit build step is a fast-fail and layer-cache warm-up.

**Docs**:

- `README.md` is rewritten. Sections: what it is; supported statements (Layouts A to C, summarised in a short fictional example each, taken from the PRD's fictional lines); Run with Docker (`docker compose up -d`, then open `http://localhost:8000`, create the account); Configuration (table of variables); Back up (`docker run --rm -v spend-tracker-data:/data -v "$PWD":/backup busybox tar czf /backup/spend-tracker-backup.tgz -C /data .`, or stop the app and copy `spend-tracker.db`); Upgrade (`docker compose pull && docker compose up -d`); Forgotten password (`docker compose exec app spend-tracker reset-password`, matching the text the login help page already shows); Develop (the existing section); Licence.
- `LICENSE`: MIT, "Copyright (c) 2026 robearlam/spend-tracker". No name or email.
- `SECURITY.md`: use GitHub's "Report a vulnerability" private reporting on `robearlam/spend-tracker` (Security tab), do not open public issues, what to include (no real statement data), supported versions (latest release).
- `THIRD_PARTY_NOTICES.md`: runtime Python dependencies from `pyproject.toml` and the vendored htmx and Chart.js, with name, licence and project URL. Build must confirm each licence from the installed package metadata or `node_modules/*/package.json`, not from memory.

## Approach

Follow ADR-007 exactly. The only real design problem is asset ordering. `uv sync --no-editable` installs the project as a wheel, so the git-ignored CSS and JS must exist in `src/` before the final sync. Running the dev-group sync and `build_assets.py` first, then the `--no-dev --no-editable` sync, keeps the runtime venv free of dev tools while the wheel contains the assets. Both stages use `python:3.12-slim` and the same `/app/.venv` path, so the venv's interpreter symlinks stay valid after the copy.

Running as `app` with `/data` pre-owned lets a fresh named volume inherit ownership. `serve` runs migrations and the first start creates `/data/secret_key` (mode 0600), which AT-052 checks persists in the volume. `reset-password` works through `docker compose exec app`, because the venv bin is on `PATH`.

The static tests parse the files as text (and the compose file with `yaml` only if already available through a locked dependency; otherwise use line and regex checks, to avoid a new dependency). `docker compose config` is not run by tests. Docker is unavailable to the factory.

Files affected: `Dockerfile`, `.dockerignore`, `docker-compose.yml`, `.env.example`, `.github/workflows/ci.yml`, `README.md`, `LICENSE`, `SECURITY.md`, `THIRD_PARTY_NOTICES.md`, `tests/acceptance/test_f09_docker.py` (decorators only), and new `tests/unit/test_docker_files.py`. No `src/` change is expected. If the build shows that the assets are missing from the wheel (see Risks), the fix is a `pyproject.toml` `[tool.uv.build-backend]` setting, which Build must record as a decision.

## Slices

1. `.dockerignore` and `Dockerfile` (builder, then runtime with user, volume, healthcheck and CMD).
2. `docker-compose.yml` and `.env.example`.
3. Static tests, `tests/unit/test_docker_files.py`. Write them first against the files above, and confirm they pass.
4. Enable AT-051 to AT-053 (delete the skip decorators and the unused `PENDING` constant only). Confirm that without the env var they still report as skipped through `conftest.py`.
5. CI: add the `docker` job and leave `validate` unchanged.
6. `LICENSE`, `SECURITY.md`, `THIRD_PARTY_NOTICES.md`.
7. `README.md`, then run `uv run python scripts/check_repo_hygiene.py`.
8. `factory/validate all`. Report that Docker was unavailable locally, if so.

## Test Plan

- Criterion 1: the three acceptance tests, run in CI's `docker` job with `SPEND_TRACKER_DOCKER_TESTS=1`. Locally they show as skipped. A check with `uv run pytest tests/acceptance/test_f09_docker.py` confirms that they skip because of the env gate and not because of a leftover decorator.
- Criterion 2:
  - AT-053 proves `id -u` is not 0, and AT-052 proves `/data/secret_key` is written and persists.
  - Static tests assert `USER app` appears after the last `FROM`, and that `useradd` uses UID 10001.
  - Static tests assert the compose service has no `user: root` or `privileged`.
  - "Writes only under /data": the runtime's `WORKDIR /data` plus no other writable path. Verified by AT-052 behaviour, since a read-only failure would stop the start.
- Criterion 3: `check_repo_hygiene.py` (run in `lint`). A static test reads `README.md` and asserts the headings (Run, Back up, Upgrade, Forgotten password) and the command `docker compose exec app spend-tracker reset-password`.
- Criterion 4: `tests/unit/test_docker_files.py` covers:
  - Dockerfile: non-root `USER`, `HEALTHCHECK`, `VOLUME /data`, `EXPOSE 8000`, `SPEND_TRACKER_DATA_DIR=/data` and the exact `CMD`.
  - Compose: `${SPEND_TRACKER_PORT:-8000}:8000`, `spend-tracker-data:/data`, the `build:` and `image:` keys, `restart: unless-stopped`, and the top-level `volumes: spend-tracker-data`.
  - Others: `.dockerignore` lists `tests`, `factory` and `data`, and `.env.example` mentions every variable the compose file reads.
- Criterion 5: `factory/validate all`.

## Risks

- Docker is unavailable in the factory sandbox, so the Dockerfile, compose file and AT-051 to AT-053 are unverified until CI runs. The report must say so plainly.
- `uv_build` might leave out the git-ignored `static/css` and `static/vendor` files from the wheel. The ADR assumes they are included. CI's AT-051 would not catch missing CSS, because it checks only the `/setup` redirect. Mitigation: a static check, or a note for the maintainer, that `docker run --rm <image> python -c "import spend_tracker,pathlib; ..."` finds `app.css`. Consider adding an `ls` of the installed `static/css/app.css` as a `RUN test -f` in the Dockerfile builder, so a missing asset fails the build.
- `npm ci` in the builder needs network access to the npm registry, which is fine on CI and user hosts.
- The pinned uv image tag must exist. Build picks the tag matching the `uv` version in `uv.lock` or `.github` (`setup-uv@v6`), and it must not use `latest`.
- A pre-existing `./data` bind in dev is not used by compose; the named volume avoids host permission problems with UID 10001.
- README must not hit hygiene patterns (no email, no 13 or more digit runs, no home paths).

## Decisions

- Healthcheck uses Python's `urllib` against `/healthz` — the slim image has no curl or wget, and adding packages enlarges the attack surface.
- Compose passes `SPEND_TRACKER_SECURE_COOKIES` with a default of `false`, and `SPEND_TRACKER_SECRET_KEY` with an empty default — an empty bool would fail settings parsing, while an empty secret correctly falls back to the generated file.
- `/data` is created and chowned to `app` in the image before `VOLUME` — a new named volume copies the image directory's ownership, so UID 10001 can write without running as root.
- The CI Docker check is a separate non-required `docker` job and `validate` is untouched — the task allows either, and `validate` is a required check by name in branch protection.
- Static file tests use text and regex checks, adding no YAML dependency — the ADRs forbid unneeded dependencies, and the checks are simple.
- The builder runs `build_assets.py` with the dev group installed, then re-syncs with `--no-dev --no-editable` — this puts compiled assets in the wheel and keeps dev tools out of the runtime venv.
- The now-unused `PENDING` constant in `test_f09_docker.py` is removed with the skip decorators — leaving it would be dead code, and it is not an assertion, input or expected text.
- THIRD_PARTY_NOTICES licences are taken from installed package metadata, not memory — an incorrect licence statement would be worse than none.
