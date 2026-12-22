# T037 — Move the default port to 7736 and remove the private-repository notes
Epic: E12
Milestone: M5
Depends on: None
Size: S
Priority: 390
Acceptance tests: AT-090, AT-091, AT-092, AT-093, AT-094, AT-095

## Summary

The app is reached on port 7736 instead of 8000, in Docker and with `spend-tracker serve`, and the docs no longer say the repository is private (PRD `factory/prds/003-proxmox.md`, "Changes to Existing Features").

## Scope

In scope:
- `Dockerfile` (`EXPOSE`, health check, start command), `docker-compose.yml` (`127.0.0.1:${SPEND_TRACKER_PORT:-7736}:7736`), `.env.example`, the `--port` default in `src/spend_tracker/cli.py`, and every use of the port in the README.
- Remove the `docker login ghcr.io` note from the README's "Upgrading" section and the "Private repositories" section of `RELEASING.md`. Everything else in both files stays.
- A line in `CHANGELOG.md` for the port change (it needs the new `docker-compose.yml`; no fallback or upgrade instructions).
- Unit tests in `tests/unit/test_docker_files.py`: the new port in `test_dockerfile_has_healthcheck_volume_port_and_cmd`, `test_compose_publishes_only_on_loopback` and `test_readme_uses_loopback_address`, and the `docker login ghcr.io` assertion in `test_readme_upgrading_covers_published_and_local_images` removed or inverted (intake, Conflicts 1).

Out of scope: the "Run on Proxmox" section (T039); `tests/acceptance/test_f09_docker.py`, whose ":8000" docstring stays as it is; past factory records; the design standard, which already says 7736; any other change to the app, the image or the Release workflow.

## Acceptance Criteria

- [ ] AT-090 to AT-095 are enabled (skip decorator deleted only) and pass; AT-092 and AT-093 are Docker tests, run by CI and skipped where Docker is not available.
- [ ] `SPEND_TRACKER_PORT` and `--port` still override the host port and the local port.
- [ ] AT-051 to AT-053 and AT-073 to AT-081 pass with their test files unedited.
- [ ] `factory/validate all` passes.

## Notes

- AT-090 needs port 7736 free on the machine running the tests.
