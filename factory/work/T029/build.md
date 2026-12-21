# Build Record — T029: Release workflow and release docs

Run: RUN-2026-12-21-T029-BUILD

## Summary

Added the manually triggered Release workflow (`workflow_dispatch` only, `bump` choice input), `RELEASING.md` and `CHANGELOG.md`. Wrote structural unit tests for the workflow first, then turned on AT-077, AT-078 and AT-079 by deleting their skip decorators only. The header above `jobs:` contains none of the forbidden words. **The workflow was never run**; the factory only writes it.

Details: the `release` job has `needs: test`, with separate steps for commit, tag, atomic push, image build and `gh release create`. The `bump` input goes through `env: BUMP`. CI (`ci.yml`) is unchanged, and no CI change was needed.

## Files Changed

- `.github/workflows/release.yml` (new)
- `RELEASING.md` (new)
- `CHANGELOG.md` (new)
- `tests/unit/test_release_workflow.py` (new)
- `tests/acceptance/test_f10_releases.py` (three skip decorators removed)
- `factory/backlog/acceptance.toml` (AT-077/078/079 enabled)

## Validation Evidence

- `factory/validate all`: PASS 5/5. lint PASS (hygiene clean), typecheck PASS (228 files), build PASS, test PASS (2150 passed, 5 skipped; skips are Docker-only and two pending F10 version tests), screens PASS (19 passed).
- A first run failed typecheck on the new test file (an `Any | None` type). Fixed with a typed helper, then the full run passed.

## Acceptance Tests Enabled

- AT-077 `test_f10_pushing_to_main_does_not_release`
- AT-078 `test_f10_failing_tests_stop_the_release`
- AT-079 `test_f10_release_workflow_tags_publishes_and_creates_the_release`

## Assumptions and Follow-ups

- The `test` job checks out `main` too, so it tests what the release job will release. The plan sketch left this unspecified.
- Commit and tag are two separate steps (the plan sketch showed one) so the unit test can check their order.
- Branch protection must allow the bot to push the bump commit; the maintainer's first real run will confirm it.

## Standards Additions

None.
