# Build Record — T027: Safer Docker defaults and README

Run: RUN-2026-12-21-T027-BUILD
Date: 2026-12-21
Status: Implemented, `factory/validate all` passes.

## Summary

- Slice 1 (CI on main): skipped by instruction; `gh` is denied in this session. The state of the `docker` job on `main` is **unverified**; rely on the PR's `docker` job.
- Slice 2: `docker-compose.yml` now publishes `127.0.0.1:${SPEND_TRACKER_PORT:-8000}:8000`.
- Slice 3: Dockerfile asset check now derives site-packages from the venv interpreter (`sysconfig.get_path("purelib")`) instead of a hard-coded `python3.12` path. The digest pin is DEFERRED by decision: both `FROM` lines stay on `python:3.12-slim`, with a comment above explaining how to pin by digest (`docker buildx imagetools inspect python:3.12-slim`, change both lines together). No digest-pin test was added.
- Slice 4: README "Run with Docker" states the loopback default and why; new "Expose it deliberately" subsection (edit mapping, create account first, TLS reverse proxy, `SPEND_TRACKER_SECURE_COOKIES=true`); "Back up" is stop, tar, start, or Python `Connection.backup` online copy via `docker compose exec`, and mentions the CSV export as a readable copy, not a restore path; "Upgrade" is `git pull` then `docker compose up -d --build`, with the `SPEND_TRACKER_VERSION` note; Configuration port row mentions `127.0.0.1`.
- Slice 5: `THIRD_PARTY_NOTICES.md` lists all 38 runtime packages (including transitive and uvicorn[standard] extras) with licences read from installed package metadata; Jinja2 is `BSD-3-Clause`; the "own dependencies" sentence is removed.
- Slice 6: `uv add --dev pyyaml types-pyyaml`; `tests/unit/test_docker_files.py` rewritten around parsed YAML, parsed Dockerfile instructions, a `.dockerignore` matcher, README section checks and a `uv.lock`-walking notices test. `.dockerignore` was not changed (`static/vendor` stays ignored; the builder generates it).

## Files Changed

- `docker-compose.yml`
- `Dockerfile`
- `README.md`
- `THIRD_PARTY_NOTICES.md`
- `tests/unit/test_docker_files.py`
- `pyproject.toml`, `uv.lock`

## Validation Evidence

| Command | Result |
|---|---|
| `uv add --dev pyyaml types-pyyaml` | OK |
| `factory/validate all` (first run) | FAIL: lint S104 on the `0.0.0.0` literal in a test; fixed with a justified `noqa` |
| `factory/validate all` (second run) | PASS 5/5: lint, typecheck, build, test (2099 passed, 12 skipped), screens (19 passed) |

No Docker in the sandbox, so the Dockerfile and compose changes are proven only by CI's `docker` job (AT-051 to AT-053, untouched).

## Acceptance Tests Enabled

None. T027 turns on no PRD acceptance tests.

## Assumptions and Follow-ups

- Follow-up (deferred by decision): pin both `FROM python:3.12-slim` lines by multi-arch index digest and add a digest-pin test. The registry was unreachable from the sandbox.
- Unverified: CI `docker` job result on `main` (`gh` denied). Ship should wait on the PR's `docker` job.
- Licences were read from installed metadata; Uvicorn (BSD-3-Clause), SQLAlchemy (MIT) and python-multipart (Apache-2.0) were kept from the earlier notices. cryptography's `Apache-2.0 OR BSD-3-Clause` and pypdfium2's `BSD-3-Clause, Apache-2.0` are as declared.
- Standards Additions: none.
- CI changes: none.
