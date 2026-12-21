# Build Record — T031: Release-ready image, compose file and README

Task: T031
Run: RUN-2026-12-21-T031-BUILD
Base commit: 54ce9c0630a6b0b21a03bf55dc788982ebe93c38

## Summary

- Added a `.dockerignore` matcher that follows Docker's rules (`tests/support/dockerignore.py`) with its own unit tests, and switched the Docker file tests to it (no more `fnmatch`).
- `.dockerignore`: `*.db*`, `__pycache__` and the cache folders now use `**/` forms so they match nested paths.
- `docker-compose.yml`: comment above `image:` on `:X.Y.Z`, `:latest` and pinning. Nothing else changed.
- README: loopback address `http://127.0.0.1:8000`; volume wording; Back up now uses `docker compose run --rm -T app tar ...` (cold) and a `/tmp` copy with `docker compose cp` then `rm` (online); `## Upgrade` became `## Upgrading` per AC 1; Configuration row for `SPEND_TRACKER_VERSION` updated.
- New tests: compose image equals the `release.yml` tags (one version tag plus `latest`); README `docker compose` commands use known subcommands and existing services; Configuration table variables equal compose variables; Upgrading variables are compose variables.
- CHANGELOG `[Unreleased]` bullet added.
- **Digest pin not done (AC 5 fallback).** The anonymous Docker Hub registry request was denied in this session, and there is no Docker CLI, so the digest could not be fetched. Both `FROM` lines and `test_dockerfile_documents_how_to_pin_by_digest` are unchanged, the same as T027. The Dockerfile is not touched.

## Files Changed

- `.dockerignore`
- `docker-compose.yml`
- `README.md`
- `CHANGELOG.md`
- `tests/support/dockerignore.py` (new)
- `tests/unit/test_dockerignore_matcher.py` (new)
- `tests/unit/test_docker_files.py`

`tests/acceptance/test_f09_docker.py`, `tests/support/docker.py`, CI and release workflows are untouched.

## Validation Evidence

Final run, `factory/validate all`: RESULT PASS (5/5).

| Command | Result |
|---|---|
| `factory/validate all` > lint | PASS (ruff, format, lint-imports 4 kept, bandit, hygiene clean) |
| `factory/validate all` > typecheck | PASS (mypy, 233 files) |
| `factory/validate all` > build | PASS |
| `factory/validate all` > test | PASS, 2190 passed, 3 skipped (AT-051 to AT-053, need Docker; run in CI's `docker` job) |
| `factory/validate all` > screens | PASS, 19 passed |

Earlier runs failed on this task's own new tests (two ruff findings, then tag parsing in `test_compose_image_matches_release_tags`); fixed in 3 rounds, all green on the last.

## Acceptance Tests Enabled

None. The task's `Acceptance tests:` line is "None". AT-051, AT-052 and AT-053 are unchanged and still run only under `SPEND_TRACKER_DOCKER_TESTS=1` in CI.

## Assumptions and Follow-ups

- The Docker image build, the new `.dockerignore` and the README backup commands cannot be run here (no Docker); CI's `docker` job and the maintainer are the check.
- Digest pin for `python:3.12-slim` remains open. Fetch the index digest where Docker or registry access is available, pin both `FROM` lines, and swap the comment test for a digest test.
- No CI changes.

## Standards Additions

None.
