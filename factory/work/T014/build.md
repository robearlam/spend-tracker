# Build Record — T014: Docker image, compose file and README

Task: T014
Run: RUN-2026-12-21-T014-BUILD
Date: 2026-12-21

## Summary

Added the multi-stage `Dockerfile` (non-root `app`, UID 10001; `/data` volume; healthcheck via `urllib`; pinned `ghcr.io/astral-sh/uv:0.13.10`, matching the local uv), `.dockerignore`, `docker-compose.yml`, `.env.example`, a non-required `docker` CI job (`validate` untouched), `LICENSE`, `SECURITY.md`, `THIRD_PARTY_NOTICES.md` (licences read from installed package metadata and `node_modules/*/package.json`) and a rewritten `README.md`. Added static tests (`tests/unit/test_docker_files.py`). The builder stage runs `build_assets.py` before the `--no-dev --no-editable` sync, then `RUN test -f` checks that `app.css`, `htmx.min.js` and `chart.umd.min.js` are inside the installed package, so a wheel that omits git-ignored assets fails the build. No `src/` change.

Docker is not available in the sandbox: the image was never built and AT-051 to AT-053 were not run locally. They are skipped here by the `SPEND_TRACKER_DOCKER_TESTS` gate (confirmed in the `-rs` output, not by a leftover decorator). CI's `docker` job is where they must pass; the Dockerfile and compose file are unverified until then.

## Files Changed

- `Dockerfile`, `.dockerignore`, `docker-compose.yml`, `.env.example` (new)
- `.github/workflows/ci.yml` (new `docker` job: build image, run `pytest -m docker tests/acceptance` with `SPEND_TRACKER_DOCKER_TESTS=1`; `validate` unchanged)
- `README.md` (rewritten), `LICENSE`, `SECURITY.md`, `THIRD_PARTY_NOTICES.md` (new)
- `tests/unit/test_docker_files.py` (new, 7 tests)
- `tests/acceptance/test_f09_docker.py` (skip decorators and unused `PENDING` constant removed; no assertion changed)
- `factory/backlog/acceptance.toml` (AT-051, AT-052, AT-053 `enabled = true`)

## Validation Evidence

- `uv run python scripts/check_repo_hygiene.py`: clean.
- `uv run pytest tests/acceptance/test_f09_docker.py tests/unit/test_docker_files.py -rs`: 7 passed, 3 skipped (Docker gate).
- `factory/validate lint`: first run failed (import spacing and one format fix in my files); fixed.
- `factory/validate all`: PASS 5/5 — lint pass, typecheck pass (178 files), build pass, test pass (1303 passed, 32 skipped), screens pass (14 passed, 5 skipped).

Not run: `docker build`, `docker compose config`, AT-051 to AT-053 (no Docker in sandbox).

## Acceptance Tests Enabled

- AT-051 `test_f09_compose_up_shows_the_create_account_page`
- AT-052 `test_f09_data_survives_down_and_up`
- AT-053 `test_f09_app_does_not_run_as_root`

All enabled in `factory/backlog/acceptance.toml`; they run in CI only.

## Assumptions and Follow-ups

- The `site-packages` path in the Dockerfile `test -f` checks assumes `/app/.venv/lib/python3.12`, correct for `python:3.12-slim`.
- The README Back up section mentions copying `spend-tracker.db` (the name in `config.py`); it does not mention an in-app export, which is not yet routed.
- Jinja2's licence is listed as declared in its metadata ("BSD License" classifier), not a specific BSD variant.
- If CI shows the wheel lacks assets, the fix is a `[tool.uv.build-backend]` setting in `pyproject.toml`, to be recorded as a decision.

## Standards Additions

None.
