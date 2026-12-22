# Task Plan — T037: Move the default port to 7736 and remove the private-repository notes

Task: T037
Run: RUN-2026-12-22-T037-PLAN
Date: 2026-12-22

## Goal

The app is reached on port 7736 instead of 8000, both with Docker Compose and with `spend-tracker serve`. The README and `RELEASING.md` no longer say the repository is private or tell users to run `docker login ghcr.io`.

## Acceptance Criteria

1. `spend-tracker serve` with no `--port` listens on `127.0.0.1:7736`, and `GET /` ends at `/setup` on a fresh data folder (AT-090).
2. `spend-tracker serve --port N` listens on `N` (AT-091).
3. With `SPEND_TRACKER_PORT` unset, `docker compose up` publishes only `127.0.0.1:7736` to container port `7736/tcp`, and nothing on 8000. A set `SPEND_TRACKER_PORT` still chooses the host port (AT-092; AT-051 to AT-053 unedited).
4. Inside the container the app answers `http://127.0.0.1:7736/healthz` and Docker reports the container `healthy` (AT-093).
5. No standalone `8000` remains in `Dockerfile`, `docker-compose.yml`, `.env.example`, `README.md`, `src/`, `ct/` or `install/` (AT-094). `ct/` and `install/` do not exist yet and are not created here.
6. `README.md` and `RELEASING.md` contain no `docker login`, `repository is private` or `private repositor` (the last two ignoring case). The README "Upgrading" section still contains `docker compose pull && docker compose up -d` (AT-095). Nothing else in either file changes apart from the port.
7. `CHANGELOG.md` has a line for the port change that says Docker installs need the new `docker-compose.yml`, with no fallback or upgrade instructions.
8. AT-090 to AT-095 are enabled by deleting their `skip` decorators only. AT-051 to AT-053 and AT-073 to AT-081 pass with their test files unedited. `factory/validate all` passes. AT-092 and AT-093 are Docker tests: run by CI, skipped where Docker is not available.

Acceptance tests turned on: AT-090, AT-091, AT-092, AT-093, AT-094, AT-095 (all in `tests/acceptance/test_f09_port.py`).

## Design

No UI, route or data model change. No migration.

**CLI surface:** `serve [--host 127.0.0.1] [--port 7736]`. Only the default changes.

**Deployment files** (ADR-007, amendment of 2026-12-22):

| File | Change |
|---|---|
| `Dockerfile` | `EXPOSE 7736`; health check URL `http://127.0.0.1:7736/healthz`; `CMD` ends `"--port", "7736"` |
| `docker-compose.yml` | ports entry `"127.0.0.1:${SPEND_TRACKER_PORT:-7736}:7736"` |
| `.env.example` | `SPEND_TRACKER_PORT=7736` |

**Docs:**

- `README.md`, port: the address `<http://127.0.0.1:7736>` in "Run with Docker"; `0.0.0.0:${SPEND_TRACKER_PORT:-7736}:7736` in "Expose it deliberately"; the `SPEND_TRACKER_PORT` default `7736` in the "Configuration" table.
- `README.md`, "Upgrading": delete the last paragraph ("While the repository is private ... before pulling."), leaving one blank line before "## Forgotten password".
- `RELEASING.md`: delete the whole "## Private repositories" section and the blank line before it, so the file ends after "Users can stay on the last good version by pinning `SPEND_TRACKER_VERSION`."
- `CHANGELOG.md`, under `[Unreleased]` / `### Changed`, add: "The default port is now 7736 instead of 8000, for `spend-tracker serve` and Docker. Docker installs need the new `docker-compose.yml`."

## Approach

Replace the port literals where they are and delete the two notes. The only Python change is the `--port` default in `src/spend_tracker/cli.py`. No new constant, setting or dependency.

Files affected: `src/spend_tracker/cli.py`, `Dockerfile`, `docker-compose.yml`, `.env.example`, `README.md`, `RELEASING.md`, `CHANGELOG.md`, `tests/unit/test_docker_files.py`, `tests/acceptance/test_f09_port.py` (decorators only).

Do not edit `tests/acceptance/test_f09_docker.py` (its ":8000" docstring stays), `tests/support/`, the Release workflow, the design standard (already 7736) or past factory records.

## Slices

1. **Port.** In `tests/unit/test_docker_files.py` change the expected port to 7736 in `test_dockerfile_has_healthcheck_volume_port_and_cmd` (`EXPOSE` and `CMD`), `test_compose_publishes_only_on_loopback` (host default and container port) and `test_readme_uses_loopback_address` (`http://127.0.0.1:7736`, and `localhost:7736` not in the README, so the check keeps its meaning). Then change `cli.py`, `Dockerfile`, `docker-compose.yml`, `.env.example` and the README port uses. Delete the four `skip(reason=PENDING_PORT)` decorators that cover AT-090 to AT-093 and the one covering AT-094 (five in all); keep `@pytest.mark.docker` and the `PENDING_PORT` constant.
2. **Docs.** In `test_readme_upgrading_covers_published_and_local_images` replace `assert "docker login ghcr.io" in upgrade` with `assert "docker login" not in upgrade`. Remove the README paragraph and the `RELEASING.md` section, add the `CHANGELOG.md` line, and delete the `skip(reason=PENDING_NOTES)` decorator (AT-095).
3. **Verify.** Run `factory/validate all`.

## Test Plan

| Criterion | Tests |
|---|---|
| 1 | AT-090 `test_f09_serve_listens_on_7736_by_default` |
| 2 | AT-091 `test_f09_serve_port_option_overrides_the_default` |
| 3 | AT-092 `test_f09_compose_up_publishes_7736_by_default` (Docker); unit `test_compose_publishes_only_on_loopback`; existing `test_f09_docker.py` (Docker) |
| 4 | AT-093 `test_f09_health_check_passes_on_7736_inside_the_container` (Docker); unit `test_dockerfile_has_healthcheck_volume_port_and_cmd` |
| 5 | AT-094 `test_f09_no_use_of_port_8000_remains`; unit `test_readme_uses_loopback_address` |
| 6 | AT-095 `test_f09_docs_no_longer_say_the_repository_is_private`; unit `test_readme_upgrading_covers_published_and_local_images` |
| 7 | QA reads `CHANGELOG.md` |
| 8 | `factory/validate all`; the diff of `test_f09_port.py` shows only deleted decorators; no diff in the other acceptance test files |

The health check URL is not asserted by a unit test (the existing one only looks for `/healthz`). AT-094 catches a leftover 8000 there, and AT-093 proves it in CI. QA should read that line, because Docker tests do not run where Docker is missing.

## Risks

- AT-090 needs port 7736 free. The test helper fails with "Something else is already listening on port 7736" if it is not; that is an environment problem, not a code fault. AT-092 needs it free too.
- AT-092 and AT-093 cannot run without Docker. Build and QA should report them as not run locally; CI's `docker` job is where they are proven.
- Until a release includes this change, the published `latest` image listens on 8000, so a clone that pulls it does not answer on 7736. `docker compose up -d --build` does. This is accepted in ADR-007.

## Decisions

- The `docker login ghcr.io` unit assertion is inverted rather than deleted (`"docker login" not in upgrade`), so the removal stays guarded.
- The `CHANGELOG.md` line goes under the existing `[Unreleased]` / `Changed` heading and names both ports and the need for the new `docker-compose.yml`.
- The port literals change in place, with no shared constant: the Dockerfile, Compose file and docs cannot import one, and `cli.py` is the only Python use.
- No README note is added about published images that still listen on 8000: the task rules out upgrade instructions and ADR-007 already records the consequence.
