# T027 — Safer Docker defaults and README
Epic: E8
Milestone: M2
Depends on: T014, T013
Size: S
Priority: 230
Acceptance tests: None

## Summary

The Docker setup publishes only on the host's loopback address by default, the README's backup advice cannot corrupt the database, and the image build is pinned. This clears the T014 follow-ups, and first checks that M1's Docker tests really ran.

## Scope

In scope:
- **Verify first:** the Dockerfile, the compose file and AT-051 to AT-053 were never run in the build environment (no Docker). Check the CI `docker` job on `main`; if it did not run green, fix what it reports before anything else and say so in the build notes.
- **Bind address:** `docker-compose.yml` publishes `127.0.0.1:8000:8000` by default (otherwise the first visitor to `/setup` on a shared network claims the account). The README explains how to expose it deliberately (change the mapping and put TLS in front). AT-051 to AT-053 must keep passing without edits.
- **README:** backup says stop the app first (`docker compose stop`, copy the volume, `docker compose start`) or use SQLite's online backup; the upgrade section matches what is really published (`build: .` today); mention the in-app CSV export (T013).
- **Image:** pin the base image by digest with a comment saying how to update it; derive the site-packages path instead of hard-coding `python3.12`.
- **Notices:** `THIRD_PARTY_NOTICES.md` lists the transitive runtime dependencies and the exact Jinja2 licence.
- **Static tests** (`tests/unit/test_docker_files.py`): assert vendored JS is in the image context, the `.dockerignore` negation order keeps it, and the loopback bind; replace the weak string-presence checks with parsed YAML and Dockerfile instructions.

Out of scope: publishing the image (Milestone 3); TLS termination; a backup command in the CLI.

## Acceptance Criteria

- [ ] CI's `docker` job is green on the task's PR, and AT-051 to AT-053 are unchanged and passing there.
- [ ] The static tests fail if the bind address, the non-root user or the vendored-JS inclusion is removed.
- [ ] No real data, bank or issuer names appear in any new text.
- [ ] `factory/validate all` passes.

## Notes

- The sandbox has no Docker: this task's evidence is CI, so Ship must wait for the `docker` job.
