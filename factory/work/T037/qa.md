# QA Review — T037: Move the default port to 7736 and remove the private-repository notes

Task: T037
Run: RUN-2026-12-22-T037-QA
Commit reviewed: 13288d1
Base: 7ea1ae0ed881fadbb2a60063b80f0f671496497f

## Verdict

Pass With Minor Issues

No blocking issue. `factory/validate all` was re-run here and passed (5/5: 2377 passed, 18 skipped, 19 screens).

Not run here: the Docker tests AT-092, AT-093 and AT-051 to AT-053 (no `SPEND_TRACKER_DOCKER_TESTS`). The runtime proof of criteria 3 and 4, and the AT-051 to AT-053 part of criterion 8, depends on CI's `docker` job. They are not counted as passed.

## Acceptance Criteria Review

Criteria are numbered as in the task plan, which covers the task file's four.

| Criterion | Result | Evidence |
|---|---|---|
| 1. `serve` with no `--port` listens on 127.0.0.1:7736 | Met | `cli.py` default is 7736. AT-090 passes. |
| 2. `serve --port N` listens on N | Met | AT-091 passes. |
| 3. Compose publishes only 127.0.0.1:7736 to 7736/tcp; `SPEND_TRACKER_PORT` still chooses the host port | Met by reading; Docker proof not run | `docker-compose.yml` has `127.0.0.1:${SPEND_TRACKER_PORT:-7736}:7736` and `test_compose_publishes_only_on_loopback` passes. AT-092 and AT-051 to AT-053 not run. |
| 4. The app answers on 7736 inside the container and is `healthy` | Met by reading; Docker proof not run | `Dockerfile` line 41 `EXPOSE 7736`; line 45 health check URL `http://127.0.0.1:7736/healthz`; line 46 `CMD` uses `--port 7736`. All three agree. AT-093 not run. |
| 5. No standalone 8000 in the shipped files | Met | AT-094 passes. A search outside `factory/` finds 8000 only in the CHANGELOG line, test files and an unrelated amount. `ct/` and `install/` do not exist. |
| 6. No private-repository notes; "Upgrading" keeps the pull command; nothing else changes | Met | AT-095 passes. The README and `RELEASING.md` diffs are the port uses and the two deletions only. |
| 7. CHANGELOG line, with no fallback or upgrade instructions | Met | Under `[Unreleased]` / `Changed`; names both ports and the need for the new `docker-compose.yml`. |
| 8. AT-090 to AT-095 enabled by deleting decorators only; other acceptance files unedited; `validate all` passes | Met, except the Docker tests (not run) | The diff of `test_f09_port.py` is six deleted decorators. No other acceptance test file is in the diff. `acceptance.toml` marks the six enabled. |

The code follows the plan and the ADR-007 amendment of 2026-12-22. No dependency, migration or workflow file changed, and the project has no packs. The task names no mockup. CI's `docker` job runs `pytest -m docker tests/acceptance` with the Docker tests switched on, and the test helper uses `up -d --build`, so AT-092 and AT-093 will test this code and not the published image.

## Correctness Pass Findings

1. **A fresh clone pulls a `latest` image that still listens on 8000** (`README.md:45`). Confirmed: tag `v0.2.0` uses 8000 in its Dockerfile and Compose file. It is a spec question, not a reason to send the task back; see issue 1.
2. **An existing install following "Upgrading" keeps the 8000 mapping** (`README.md:110`). Confirmed by reading. It is a spec question; see issue 2.
3. **Nothing says to check that the GHCR package is public** (`RELEASING.md:73`). Rejected as a defect of this task: the package's visibility is not verified, and criterion 6 allows no other change to `RELEASING.md`. Listed as a maintainer check under Follow-ups.

## Issues

1. **Low, non-blocking (spec question).** Until a release includes this change, `docker compose up -d` from a clone pulls an image listening on 8000, so `http://127.0.0.1:7736` does not answer. Pinning `SPEND_TRACKER_VERSION` to `0.2.0` or older does the same with the new Compose file, also after that release. Doesn't block: ADR-007 records the consequence, PRD 003 says the new image needs the new Compose file and wants no fallback, and criterion 6 rules out a README note. Resolution recorded in the decision log.
2. **Low, non-blocking (spec question).** After the next release, an existing Docker install that runs only `docker compose pull && docker compose up -d` keeps the old `docker-compose.yml` and stops answering. Doesn't block: PRD 003 makes the port the one allowed breaking change, rules out upgrade instructions and asks only for the CHANGELOG line. Resolution recorded in the decision log.
3. **Low, non-blocking.** No test that runs without Docker asserts the port in the health check URL; `test_dockerfile_has_healthcheck_volume_port_and_cmd` looks only for `/healthz`. A wrong port other than 8000 would pass locally. Doesn't block: the URL is correct and AT-093 checks Docker's health status in CI.

## Test Coverage Review

Criteria 1, 2, 5 and 6 have acceptance tests that pass here and would fail without the change. Criterion 3 has a local unit test plus AT-092 (CI). Criterion 4 has a unit test for `EXPOSE` and `CMD` plus AT-093 (CI); see issue 3 for the health check URL. Criterion 7 was checked by reading `CHANGELOG.md`.

The unit test edits are those the task asks for: the new port in three tests, and the `docker login` assertion inverted so the removal stays guarded. No assertion was weakened, and no test defines a stand-in for an internal interface (D-044).

## Follow-ups

Candidate follow-up task (optional): assert the port in the health check URL in `test_dockerfile_has_healthcheck_volume_port_and_cmd` (issue 3).

For the maintainer at release time, not a code task:

- Release soon after merge, to close the window in issue 1.
- Choose the bump with issue 2 in mind: `RELEASING.md` puts changes that need manual upgrade steps under MAJOR.
- After making the repository public, check that the GHCR package is public too.
