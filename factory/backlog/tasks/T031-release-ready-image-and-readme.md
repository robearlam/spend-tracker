# T031 — Release-ready image, compose file and README
Epic: E9
Milestone: M3
Depends on: T029, T027
Size: S
Priority: 330
Acceptance tests: None

## Summary

The published image, the compose file and the README tell one consistent story about running, upgrading and backing up the app, and the Docker static tests stop being string checks. This clears the T027 follow-ups and adds the release wording that Feature 10 needs.

## Scope

In scope:
- **README:** an "Upgrading" section that says `docker compose pull && docker compose up -d` for the published image and `docker compose up -d --build` for a local build, that migrations run on start and data is kept, how to pin a version with `SPEND_TRACKER_VERSION`, where the version is shown in the app, and a link to `RELEASING.md` and `CHANGELOG.md`. Use `http://127.0.0.1:8000` for the local address. Note that a private repository means `docker login ghcr.io` first.
- **Backup:** the online-backup example writes its copy to a temporary path outside the data volume (or deletes it), so `backup.db` is not left in `/data`.
- **Compose:** the image tag line and the comment above it match what T029 publishes (`:X.Y.Z` and `:latest`). The loopback bind from T027 stays and AT-051 to AT-053 stay unedited.
- **Base image pin:** pin both `FROM` lines by multi-arch index digest if the registry is reachable from the build environment, and replace the comment-text test with a real `@sha256:` check. If the digest cannot be fetched, leave the tags and the pin comment, say so in the build notes, and do not add the digest test (the same decision as T027).
- **Tests:** make the `.dockerignore` matcher in `tests/unit/test_docker_files.py` handle `**` and anchored patterns (use `pathspec` only if it is already a dependency; otherwise write the small matcher and test it). Add a test that every `docker compose` command shown in the README matches a service and variable in `docker-compose.yml`.

Out of scope: running the release, ARM images, TLS, a backup command in the CLI.

## Acceptance Criteria

- [ ] README upgrade and backup sections match the compose file (checked by the new test).
- [ ] The `.dockerignore` matcher has tests for `**`, a leading slash and a negation.
- [ ] CI's `docker` job is green on the PR; AT-051 to AT-053 unchanged and passing there.
- [ ] No bank, issuer or personal detail in any new text.
- [ ] `factory/validate all` passes.

## Notes

- The sandbox has no Docker: this task's evidence for the Dockerfile and compose changes is CI, so Ship waits for the `docker` job (as in T027).
