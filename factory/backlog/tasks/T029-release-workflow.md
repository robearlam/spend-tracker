# T029 — Release workflow and release docs
Epic: E9
Milestone: M3
Depends on: T028, T014
Size: M
Priority: 310
Acceptance tests: AT-077, AT-078, AT-079

## Summary

A manually triggered "Release" GitHub Actions workflow tests the code, bumps the version, tags it, publishes the Docker image to GHCR and creates the GitHub Release. The factory only writes it; it never runs it.

## Scope

In scope (ADR-007):
- `.github/workflows/release.yml`:
  - `on: workflow_dispatch` only, with input `bump` (type `choice`, options `major`, `minor`, `patch`, required). No `push`, `pull_request`, `schedule` or `release` triggers.
  - `permissions: contents: write` and `packages: write`.
  - Job `test`: the same steps as CI's `validate` job (`factory/validate all`, then the `pip-audit` step).
  - Job `release` with `needs: test`: check out `main` with full history; set the git identity to `github-actions[bot]`; run `uv run python scripts/bump_version.py "${{ inputs.bump }}"` and capture the printed version; `uv lock`; commit `Release vX.Y.Z`; `git tag vX.Y.Z`; `git push` the commit and the tag; log in to GHCR with `GITHUB_TOKEN`; `docker/build-push-action` for `linux/amd64` with tags `ghcr.io/robearlam/spend-tracker:X.Y.Z` and `:latest`; `gh release create vX.Y.Z --generate-notes`.
  - Order inside `release`: the bump, commit, tag and push come after `needs: test`, and the image is pushed only after the tag push succeeds.
  - Third-party actions pinned to major tags. No secrets other than the built-in `GITHUB_TOKEN`. The bump input is passed through an environment variable, not interpolated into a shell string.
  - A concurrency group so two releases cannot run at once.
- `RELEASING.md`: when to choose MAJOR, MINOR or PATCH; how to run the workflow from the Actions page; what it does; that `main` branch protection must allow GitHub Actions to push the bump commit; how to roll back a bad release; that a private repository gives a private image (`docker login ghcr.io`).
- `CHANGELOG.md` (Keep a Changelog) with an `Unreleased` section summarising M1 and M2 in plain words, no names of people, banks or issuers.
- Structural unit tests in `tests/unit/test_release_workflow.py` that parse the YAML (not string search): triggers are only `workflow_dispatch`; `bump` is a choice of the three parts; `release` needs `test`; the `test` job runs `factory/validate`; both image tags and the platform are present; the push step comes after the tag step; permissions are exactly the two needed.
- Turn on AT-077, AT-078 and AT-079 by deleting their `skip` decorators only. They check text, so make the workflow's text satisfy them (`needs: test` must appear before `git tag`; `workflow_dispatch:` and the three bump parts must be above `jobs:`; no other trigger word above `jobs:`, including in comments).
- Add `pyyaml` as a dev dependency only if it is not already in the lockfile (it is a test-only need).

Out of scope: running the workflow, publishing anything, ARM images, changing `docker-compose.yml` (T031), CI changes beyond what the new tests need.

## Acceptance Criteria

- [ ] AT-077 to AT-079 are enabled with nothing else changed.
- [ ] The parsed-YAML tests fail if a push trigger, the `needs`, the `linux/amd64` platform or either image tag is removed.
- [ ] `RELEASING.md` and `CHANGELOG.md` exist; `check_repo_hygiene.py` stays clean; no bank, issuer or personal detail.
- [ ] The existing CI job names (`validate`, `docker`) are unchanged.
- [ ] `factory/validate all` passes. Say in the build notes that the workflow was not run.

## Notes

- The maintainer's first real run is the only true test of this file. Keep it short and readable so a mistake is easy to see.
