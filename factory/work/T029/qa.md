# QA Review — T029: Release workflow and release docs

Run: RUN-2026-12-21-T029-QA

## Verdict

Pass With Minor Issues

`factory/validate all` reproduced: PASS 5/5 (2150 passed, 5 skipped). No blocking issues. Non-blocking items are listed below.

## Acceptance Criteria Review

- Trigger only `workflow_dispatch`, required `bump` choice with major/minor/patch: met (`release.yml` lines 4-11; unit test `test_only_trigger_is_workflow_dispatch`, `test_bump_input_is_a_required_choice`).
- Permissions exactly `contents: write` and `packages: write`; only `GITHUB_TOKEN` secret: met (lines 13-15; tests for both).
- Concurrency group with `cancel-in-progress: false`: met (lines 17-19).
- `test` job mirrors CI `validate` (sync, playwright, `factory/validate all`, pip-audit): met. The only difference is `ref: main`, which Build recorded.
- `release` job `needs: test`, with steps in the required order (checkout main, fetch-depth 0, bot identity, bump, `uv lock`, commit, tag, push, login, build, `gh release create`): met (lines 45-105; `test_release_steps_run_in_order`).
- Image `linux/amd64` only, tags `X.Y.Z` and `latest`, built after the push step: met.
- `bump` goes through `env: BUMP`; no `${{ inputs.` inside `run:`; actions pinned to major tags: met.
- AT-077/078/079 enabled by removing only the three skip decorators; diff shows no assertion changes: met. `acceptance.toml` flags updated.
- Structural unit tests cover the listed mutations (push trigger, `needs`, amd64, tags, order, permissions): met.
- `RELEASING.md` and `CHANGELOG.md` exist; hygiene clean: met. Each planned section of `RELEASING.md` is present.
- `ci.yml` untouched and job names guarded by a test: met.
- Build notes state the workflow was never run: met.
- Not checked: the workflow itself was not executed, as the factory never runs it. No criterion depends on a run.

## Correctness Pass Findings

1. `release.yml:28`, test and release both check out moving `main`. Rejected as a defect. The plan requires `release` to check out `main`, and Build deliberately did the same in `test`. If `main` moves between the jobs, the `git push --atomic origin HEAD:main` is rejected as non-fast-forward and no tag is left. This fails safe. It is a possible hardening (resolve the SHA once), listed in Follow-ups.
2. `release.yml:79`, commit and tag are pushed before the image build. Spec question. The criteria require the build to come after the tag push, and the plan's Risks section records the partial-failure case. A real gap remains in `RELEASING.md`: its rollback does not mention reverting the bump commit (see Issues). Decision logged.
3. `release.yml:12`, workflow-level permissions. Spec question. The criterion says workflow `permissions` are exactly those two scopes, and a test enforces it. Decision logged.
4. `release.yml:62`, `uv run` and `uv lock` without `--locked`. Non-blocking edge case. The lock was verified by `uv sync --locked` in the `test` job, and `uv lock` is the intended refresh. Adding `--locked` to the bump step would be a cheap hardening.
5. `release.yml:24`, mutable major tags. Rejected. The plan requires major tags and a test enforces it. Covered by the decision logged under finding 3.
6. `test_f10_releases.py:19`, unused `PENDING_WORKFLOW`. Rejected. The plan says to leave it so that nothing but the three decorators changes in that file. Ruff passes.
7. `RELEASING.md:32` and rollback. Partly confirmed. See Issues 1 and 2 below. Both are documentation gaps and non-blocking.

## Issues

1. Non-blocking, Low: `RELEASING.md` rollback does not say to revert the bump commit on `main`, or that a rerun after a partial failure (tag pushed, image missing) will bump again. It does not block because the plan only listed the other rollback steps, and a maintainer can follow them.
2. Non-blocking, Low: `RELEASING.md` and `CHANGELOG.md` do not say that the `[Unreleased]` section should be moved under the new version heading when releasing. The criteria did not ask for this.
3. Non-blocking, Low: the `test` and `release` jobs could use one pinned SHA, and the `test` job could use job-level read-only permissions. The criteria fix the top-level permissions, so this is a spec question, not a defect.

## Test Coverage Review

- Each workflow criterion has a structural test in `tests/unit/test_release_workflow.py` that would fail if the property were removed (trigger, choice input, permissions, concurrency, `needs`, validate and audit steps, platform and tags, step order, env passing, action pins, secrets, CI job names).
- AT-077/078/079 are active, text-based checks, as the plan describes. They are unchanged apart from the removed skip decorators.
- The new tests use no stand-ins or subclasses of internal interfaces, and no shared-fake rules apply.
- The CHANGELOG and RELEASING.md content is not tested, which is acceptable for documentation.
- No `.github/` change weakens CI: `ci.yml` is unchanged and `release.yml` is a new file.

## Follow-ups

Candidate task: tidy the release docs and the workflow.
- Add to the `RELEASING.md` rollback: revert the bump commit, and note that a rerun bumps again.
- Add a "move `[Unreleased]` to the new version" step to `RELEASING.md`.
- Optionally resolve the `main` SHA once and check it out in both jobs, and add `--locked` to the `uv run` in the bump step.
