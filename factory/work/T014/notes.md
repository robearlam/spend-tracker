# T014 orchestrator notes

- Plan -> Build -> QA. Build committed e051833; validate all 5/5. Docker not available in sandbox, so AT-051..053 and the Dockerfile are unverified until CI's `docker` job.
- Correctness pass (/code-review medium): 7 findings, passed to QA to confirm or reject:
  1. docker-compose.yml:6 publishes on all interfaces; first visitor to /setup claims the account (suggest 127.0.0.1 bind).
  2. README.md:62 backup via raw tar while app running can corrupt SQLite.
  3. README.md:79 `docker compose pull` upgrade path with no published image / `build: .`.
  4. Dockerfile:19 hardcoded python3.12 site-packages path, base image unpinned (nit).
  5. ci.yml:32 `docker` job not required / header comment (nit).
  6. tests/unit/test_docker_files.py:49 weak string-presence tests (nit).
  7. THIRD_PARTY_NOTICES.md:8 incomplete transitive deps, vague Jinja2 licence (nit).
- Build flagged: README doesn't mention in-app export (T013 unmerged, parked at Ship).

## Follow-ups
QA: Pass With Minor Issues. Of 7 findings: #2 confirmed (non-blocking), #3 and #5 rejected (spec/plan-intended), #1 spec question, #4/#6/#7 nits.
- Candidate task "Harden Docker docs and defaults": README backup should stop the app first or use `sqlite3 .backup`; consider binding 127.0.0.1 by default; pin base image digest; strengthen static tests (vendored JS, .dockerignore negation order); list transitive deps in THIRD_PARTY_NOTICES.md.
- Stray duplicate factory/work/T014/review.md (QA wrote the wrong path first); qa.md is canonical.
- Unverified: Dockerfile, compose and AT-051..053 until CI's `docker` job runs.
