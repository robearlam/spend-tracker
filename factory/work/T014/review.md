# QA Review — T014: Docker image, compose file and README

Task: T014
Run: RUN-2026-12-21-T014-QA
Date: 2026-12-21

## Verdict

Pass With Minor Issues

The Docker image and compose file were not built or run (no Docker in the sandbox), so AT-051 to AT-053 and `docker compose config` are unchecked here. Their result comes from CI's `docker` job. `factory/validate test` was reproduced: 1303 passed, 32 skipped.

## Acceptance Criteria Review

1. AT-051 to AT-053 enabled: met. The diff removes only the skip decorators and the unused `PENDING` constant, and no assertion changed. `acceptance.toml` marks them enabled. Locally they skip through the `SPEND_TRACKER_DOCKER_TESTS` gate. They have not been run, so CI's `docker` job must pass them.
2. Compose valid, `USER app` (10001), writes only under `/data`: met by reading, not run. The Dockerfile has `useradd --uid 10001`, `chown app:app /data` before `VOLUME`, `USER app`, `WORKDIR /data` and `SPEND_TRACKER_DATA_DIR=/data`. `docker compose config` was not run.
3. README sections and hygiene: met. The README has Run with Docker, Configuration, Back up, Upgrade, Forgotten password and Develop, plus the layouts and the sample-statement command. It names no bank or issuer. Hygiene is part of `lint`, which passed in Build's `validate all`.
4. Static tests: met. `tests/unit/test_docker_files.py` has 7 tests and they pass.
5. `factory/validate all`: the test stage was reproduced and passes. Build recorded all five stages passing.

## Correctness Pass Findings

1. docker-compose.yml:6, port published on all host interfaces. Confirmed as a risk, not a blocker. The first visitor to `/setup` creates the account, so a LAN-exposed fresh install is a concern. The PRD (F9) and the plan specify exactly `"${SPEND_TRACKER_PORT:-8000}:8000"`, so this is a spec question. Decision recorded. Non-blocking.
2. README.md:66, backup "with the app running or stopped". Confirmed. `db/engine.py` sets `PRAGMA journal_mode=WAL`, so a raw tar of a running volume can capture an inconsistent db and WAL pair. Non-blocking: the outcome is a possibly unusable backup, not a normal-use failure, and "stop first" is documented as the alternative. Listed as a follow-up.
3. README.md:77 and SECURITY.md, `docker compose pull` upgrade. Rejected as a defect. PRD F10 specifies this upgrade path and the image is published by the F10 release task. The README and compose are correct for the target state. Decision recorded.
4. Dockerfile:19, hardcoded python3.12 path and unpinned base digest. Not a defect. The paths are correct for `python:3.12-slim`, and a mismatch would fail the build loudly. Nit.
5. ci.yml, `docker` job not a required check. This is deliberate, per the plan's decision. `validate` is untouched and the new job does not weaken CI. Rejected.
6. test_docker_files.py, weak string-presence tests. Accepted as a nit. The plan chose text checks, and the Dockerfile's own `RUN test -f` covers the vendored JS.
7. THIRD_PARTY_NOTICES.md, transitive dependencies and the Jinja2 licence wording. Nit. Build took the licences from package metadata and recorded that Jinja2 is listed as declared.

## Issues

- Medium, non-blocking: the README backup command is not safe against the WAL database while the app runs. It doesn't block because a documented stop-first alternative exists and no acceptance criterion tests backup consistency.
- Low, non-blocking: the compose port binds all interfaces. This follows the PRD and plan, so it is a spec question and not a defect.
- Low, non-blocking: the Dockerfile pins the uv image tag but not the base image digest, and hardcodes `python3.12` in the `test -f` paths.
- Low, non-blocking: the static tests check string presence only.

## Test Coverage Review

- AT-051 to AT-053 cover compose up, persistence and non-root. They are CI-only, so coverage is unproven until the `docker` job runs.
- Unit tests cover the Dockerfile (USER, HEALTHCHECK, VOLUME, EXPOSE, CMD), the compose port and volume mapping, the `.dockerignore` entries, the `.env.example` variables and the README headings. They would fail if these were removed.
- The Dockerfile's `RUN test -f` for `app.css` and the vendored JS is what guards against missing assets in the wheel at build time.
- No earlier acceptance assertion was weakened, and no test defines its own stand-in for an internal interface.

## Follow-ups

Candidate task: "Harden Docker docs and defaults". Change the README backup to stop the app first, or use `sqlite3 .backup`. Consider binding `127.0.0.1` by default with an opt-in for LAN exposure. Pin the base image digest. Add vendored-JS and `.dockerignore` negation-order assertions to the static tests. List transitive dependencies in `THIRD_PARTY_NOTICES.md`.
