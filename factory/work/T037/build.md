# Build Record — T037: Move the default port to 7736 and remove the private-repository notes

Task: T037
Run: RUN-2026-12-22-T037-BUILD
Date: 2026-12-22

## Summary

The default port is now 7736 for `spend-tracker serve`, the Docker image and Docker Compose. The
README paragraph and the `RELEASING.md` section about a private repository are removed. All plan
slices are done, in commit `13288d1`. `factory/validate all` passed on the first run.

The Docker tests (AT-092, AT-093 and AT-051 to AT-053) did not run here: they were skipped with
"needs Docker: set SPEND_TRACKER_DOCKER_TESTS=1". CI's `docker` job is where they are proven. The
health check URL in the `Dockerfile` (now `http://127.0.0.1:7736/healthz`) is covered locally only
by AT-094, which checks that no 8000 remains.

## Files Changed

- `src/spend_tracker/cli.py`: `serve --port` defaults to 7736.
- `Dockerfile`: `EXPOSE`, health check URL and `CMD` use 7736.
- `docker-compose.yml`: publishes `127.0.0.1:${SPEND_TRACKER_PORT:-7736}:7736`.
- `.env.example`: `SPEND_TRACKER_PORT=7736`.
- `README.md`: port uses changed to 7736; the `docker login` paragraph removed from "Upgrading".
- `RELEASING.md`: the "Private repositories" section removed.
- `CHANGELOG.md`: port change line under `[Unreleased]` / `Changed`.
- `tests/unit/test_docker_files.py`: expected port 7736; the `docker login` assertion inverted.
- `tests/acceptance/test_f09_port.py`: six `skip` decorators deleted, nothing else.
- `factory/backlog/acceptance.toml`: AT-090 to AT-095 enabled.

No CI change, no dependency, no migration.

## Validation Evidence

`factory/validate all`: RESULT PASS (5/5).

| Check | Result |
|---|---|
| lint | PASS (ruff, format, lint-imports, bandit, repository hygiene: clean) |
| typecheck | PASS (no issues in 247 source files) |
| build | PASS |
| test | PASS: 2377 passed, 18 skipped, 1 warning |
| screens | PASS: 19 passed, 1 warning |

To see the per-test results, I also ran
`uv run pytest tests/acceptance/test_f09_port.py tests/acceptance/test_f09_docker.py -v -rs`:
4 passed (AT-090, AT-091, AT-094, AT-095), 5 skipped for want of Docker (AT-092, AT-093 and
AT-051 to AT-053).

## Acceptance Tests Enabled

| ID | Test | Local result |
|---|---|---|
| AT-090 | `test_f09_serve_listens_on_7736_by_default` | passed |
| AT-091 | `test_f09_serve_port_option_overrides_the_default` | passed |
| AT-092 | `test_f09_compose_up_publishes_7736_by_default` | not run (Docker) |
| AT-093 | `test_f09_health_check_passes_on_7736_inside_the_container` | not run (Docker) |
| AT-094 | `test_f09_no_use_of_port_8000_remains` | passed |
| AT-095 | `test_f09_docs_no_longer_say_the_repository_is_private` | passed |

## Assumptions and Follow-ups

- Until a release includes this change, the published `latest` image still listens on 8000, so a
  clone that pulls it does not answer on 7736; `docker compose up -d --build` does (accepted in
  ADR-007).
- `factory/decisions.md` had uncommitted changes before this pass started; they are not part of
  the Build commit.
