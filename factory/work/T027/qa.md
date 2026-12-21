# QA Review — T027: Safer Docker defaults and README

Run: RUN-2026-12-21-T027-QA
Date: 2026-12-21

## Verdict

Pass With Minor Issues

`factory/validate all` reproduced: PASS 5/5 (2099 passed, 12 skipped; screens 19 passed). No blocking issues. Not verifiable here: the Dockerfile and compose changes in a real build (no Docker), and CI `docker` job on `main` (gh denied). AT-051 to AT-053 depend on CI's `docker` job on the PR; Ship must wait for it.

## Acceptance Criteria Review

1. CI first: not verified. `gh` was denied, and the plan allows this ("record and rely on the PR's docker job"). Recorded in build.md. Met as far as possible.
2. Compose loopback: met. `docker-compose.yml` now has `127.0.0.1:${SPEND_TRACKER_PORT:-8000}:8000`; `test_compose_publishes_only_on_loopback` parses the YAML and would fail on removal or on 0.0.0.0.
3. README run/expose: met. Loopback statement with the reason, "Expose it deliberately" with the mapping edit, create-account-first, TLS and `SPEND_TRACKER_SECURE_COOKIES=true`.
4. README back up: met. stop, tar, start; Python `Connection.backup` online copy via `compose exec`; "running or stopped" removed; CSV export mentioned as not a restore path.
5. README upgrade: met. `git pull`, `docker compose up -d --build`, `SPEND_TRACKER_VERSION` note, "Back up first".
6. Dockerfile: partly met. Derived site-packages path is done (no `python3.12` in any RUN; tested). The digest pin is NOT done. Both FROM lines are tag-only, with a comment on how to pin. Deferred by recorded decision (registry unreachable, a digest must not be guessed). Treated as a spec question, non-blocking (see Issues, decision logged).
7. Notices: met. 38 runtime packages with licences and URLs; Jinja2 is BSD-3-Clause; the "own dependencies" sentence is removed. `test_notices_list_every_runtime_package` walks `uv.lock` including extras.
8. Tests rewritten around parsed YAML and parsed Dockerfile instructions: met, except the digest-pin test, which follows from the deferral.
9. AT-051 to AT-053 untouched: `git diff` of `tests/acceptance` over the task range shows no changes. Their pass depends on CI.
10. No real names or data: repo hygiene passes in `factory/validate lint`.

## Correctness Pass Findings

1. README.md:92, `backup.db` left in the volume: confirmed, Low and non-blocking. The README says to copy it out and delete it afterwards. SQLite's backup replaces the destination contents, so a stale file is not corrupted. The remaining risk is that it ends up in the next tar backup if the user forgets to delete it.
2. test_docker_files.py:99, test asserts comment text only: not a defect. It is deliberate: the digest pin is deferred, and the test guards the documented update path. Spec question; replace with a real digest assertion when the pin lands.
3. test_docker_files.py:143, `fnmatch` in `_ignored`: confirmed as a limitation, Low and non-blocking. `*` matches `/` and `**` is not special. The current `.dockerignore` patterns and the paths checked give correct results, and the tests pass. It only matters if patterns with `**` or anchoring are added.
4. README.md:48, IPv4-only loopback against `localhost`: mostly rejected. Browsers fall back from `::1` to `127.0.0.1` on localhost. A clearer wording would be `http://127.0.0.1:8000`, which is cosmetic. Non-blocking.

## Issues

| # | Severity | Blocking | Issue |
|---|---|---|---|
| 1 | Medium | No | Criterion 6 digest pin missing; both FROM lines are tag-only, so the build is not reproducible. Deferred by decision, so a spec question; does not break normal use. Follow-up. |
| 2 | Low | No | Online backup leaves `backup.db` in the volume (README tells the user to delete it). |
| 3 | Low | No | `_ignored` helper uses `fnmatch`, which does not model Docker `**` or anchoring. |
| 4 | Low | No | README says `localhost`, while the bind is IPv4 loopback only. |
| 5 | Low | No | Digest-pin test asserts comment text only, so it does not guard the pin. |

## Test Coverage Review

- Loopback bind, compose hygiene, non-root, healthcheck, volume, port, CMD, derived site-packages path, asset check ordering, `.dockerignore` contents, `.env.example`, README sections and notices all have parsed-structure tests that would fail without the change.
- The digest pin has no real test (deferred).
- The Docker build itself is covered only by CI's `docker` job, which could not be run here.
- No new acceptance tests were added or changed. No `.github/` change in the diff stat.

## Follow-ups

Candidate follow-up task: pin both `FROM python:3.12-slim` lines by the multi-arch index digest, replace the comment-text test with a test that every FROM has `@sha256:<64 hex>`, make the README backup command write `backup.db` to a path that is cleaned up (or write straight out through a bind mount), switch the README URL to `http://127.0.0.1:8000`, and make the `.dockerignore` matcher handle `**`.
