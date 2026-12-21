# Task Plan — T029: Release workflow and release docs

Task: T029
Run: RUN-2026-12-21-T029-PLAN
Date: 2026-12-21

## Goal

A manually triggered "Release" GitHub Actions workflow (`.github/workflows/release.yml`) runs the tests, bumps the version, commits and tags it, pushes the Docker image to GHCR (`X.Y.Z` and `latest`), and creates the GitHub Release. `RELEASING.md` tells the maintainer how to use and roll back the workflow, and `CHANGELOG.md` summarises M1 and M2. The factory only writes the workflow; it never runs it.

## Acceptance Criteria

- `.github/workflows/release.yml` exists. Its only trigger is `workflow_dispatch`, with a required `bump` input of type `choice` and options `major`, `minor`, `patch`.
- Workflow `permissions` are exactly `contents: write` and `packages: write`. No secret other than `GITHUB_TOKEN` is used.
- A `concurrency` group stops two releases running at once. It does not cancel one that is in progress.
- Job `test` runs the same steps as CI's `validate` job, including `factory/validate all` and the `pip-audit` step.
- Job `release` has `needs: test`. Inside it, the steps run in this order: checkout of `main` with full history, git identity set to `github-actions[bot]`, bump (version captured), `uv lock`, commit `Release vX.Y.Z`, `git tag vX.Y.Z`, `git push` of commit and tag, GHCR login, image build and push, `gh release create vX.Y.Z --generate-notes`.
- The image is built for `linux/amd64` only, with tags `ghcr.io/robearlam/spend-tracker:X.Y.Z` and `ghcr.io/robearlam/spend-tracker:latest`. It is built and pushed only after the tag push step.
- The `bump` input reaches the shell through an `env:` variable, never `${{ }}` inside `run:`. Third-party actions use major-version tags.
- PRD acceptance tests turned on by deleting only their `skip` decorators in `tests/acceptance/test_f10_releases.py`:
  - AT-077 `test_f10_pushing_to_main_does_not_release`
  - AT-078 `test_f10_failing_tests_stop_the_release`
  - AT-079 `test_f10_release_workflow_tags_publishes_and_creates_the_release`
- `tests/unit/test_release_workflow.py` parses the YAML. Each of these changes makes it fail: adding a `push` trigger, removing `needs: test`, removing `linux/amd64`, removing either image tag, moving the push before the tag, or widening permissions.
- `RELEASING.md` and `CHANGELOG.md` exist. `scripts/check_repo_hygiene.py` stays clean, and no bank, issuer or personal detail appears.
- CI job names `validate` and `docker` are unchanged; `ci.yml` is not edited.
- `factory/validate all` passes. The build notes say the workflow was not run.

## Design

No UI, API, data model or CLI surface changes. The one interface is the workflow's single input.

The text-based acceptance tests check the raw file:
- `workflow_dispatch:` and `major`, `minor`, `patch` appear before the first `jobs:`.
- None of `push:`, `pull_request:`, `schedule:` or `release:` appears before the first `jobs:`, comments included.
- The word `jobs:` must not appear earlier, for example in a comment.
- `needs: test` appears before `git tag`.
- `contents: write`, `packages: write`, `git push`, `git tag`, `linux/amd64`, `ghcr.io/robearlam/spend-tracker`, `:latest`, `gh release create` and `--generate-notes` all appear.

Sketch of `release.yml`. Build writes the final text and keeps the header comment free of the forbidden words:

```yaml
# Release: run by hand from the Actions page. Tests, bumps, tags, publishes the image.
name: Release

on:
  workflow_dispatch:
    inputs:
      bump:
        description: Which part of the version to raise (major, minor or patch)
        type: choice
        required: true
        options: [major, minor, patch]

permissions:
  contents: write
  packages: write

concurrency:
  group: release-workflow
  cancel-in-progress: false

jobs:
  test:
    name: test
    runs-on: ubuntu-latest
    steps: # same as the CI validate job: checkout, setup-uv, setup-python 3.12,
           # uv sync --locked, playwright install, factory/validate all, pip-audit
  release:
    name: release
    needs: test
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4          # with: ref: main, fetch-depth: 0
      - uses: astral-sh/setup-uv@v6
      - uses: actions/setup-python@v5      # 3.12
      - name: Set git identity             # github-actions[bot], noreply address
      - name: Bump version                 # id: bump; env BUMP: ${{ inputs.bump }}
        # run: version=$(uv run python scripts/bump_version.py "$BUMP")
        #      echo "version=$version" >> "$GITHUB_OUTPUT"
      - name: Refresh lockfile             # run: uv lock
      - name: Commit and tag               # env VERSION: steps.bump.outputs.version
        # git add pyproject.toml uv.lock; git commit -m "Release v$VERSION"; git tag "v$VERSION"
      - name: Push commit and tag          # git push --atomic origin HEAD:main "v$VERSION"
      - uses: docker/setup-buildx-action@v3
      - uses: docker/login-action@v3       # ghcr.io, github.actor, secrets.GITHUB_TOKEN
      - uses: docker/build-push-action@v6  # context ., platforms linux/amd64, push true, tags X.Y.Z + latest
      - name: Create GitHub Release        # env GH_TOKEN; gh release create "v$VERSION" --generate-notes --title "v$VERSION"
```

Notes for Build:
- The tag push is its own named step, placed before the build step. The commit and tag go in one `git push --atomic origin HEAD:main "v$VERSION"`, so a rejected branch push leaves no orphan tag. The task text says `git push` of the commit and the tag, so keep the literal `git push`.
- The `test` job must not need the bump. `release` checks out `main`, not the dispatch ref, so a run started from another branch still releases `main`.
- The hygiene script flags email-like strings unless they contain `noreply`. Use `41898282+github-actions[bot]@users.noreply.github.com`, and do not write any other email.
- Docker tags are literal lowercase `ghcr.io/robearlam/spend-tracker:${{ steps.bump.outputs.version }}` and `:latest`. A `${{ }}` expression is acceptable in `with:` values, because it is not shell.

`RELEASING.md` sections:
- Choosing MAJOR, MINOR or PATCH, with one plain sentence each.
- Running it: Actions, then Release, then Run workflow, then pick a bump.
- What it does, in order.
- `main` branch protection must allow GitHub Actions to push the bump commit. The `validate` required check does not run on the bump commit before it lands, so the bypass is needed.
- Rolling back a bad release: delete the GitHub Release and the tag (`git push --delete origin vX.Y.Z`), repoint or delete the `latest` image tag, and ship a fixed PATCH. Users pin the previous `SPEND_TRACKER_VERSION`.
- A private repository gives a private image, so users need `docker login ghcr.io`.
- A note that the factory writes this workflow but never runs it.

`CHANGELOG.md`: Keep a Changelog header and an `Unreleased` section with `Added` bullets in plain words. M1 covers account and login, statement import with preview and duplicate handling, categories and rules, the dashboard, editing, export and Docker. M2 covers the review page, unusual payment checks, insights, budgets, and request hardening. Use no names, banks or issuers.

## Approach

Write the workflow as a short linear file so a mistake is easy to see. The `test` job copies CI's `validate` steps, because they must stay in step. Nothing is shared or refactored, and `ci.yml` is untouched.

`pyyaml` and `types-pyyaml` are already dev dependencies in `uv.lock` (`test_docker_files.py` imports `yaml`), so no dependency change is needed. The structural tests use `yaml.safe_load`. PyYAML parses the key `on` as boolean `True`, so the test reads `doc.get("on", doc.get(True))`.

Files affected:
- `.github/workflows/release.yml` (new)
- `RELEASING.md` (new)
- `CHANGELOG.md` (new)
- `tests/unit/test_release_workflow.py` (new)
- `tests/acceptance/test_f10_releases.py` (delete the three `@pytest.mark.skip(reason=PENDING_WORKFLOW)` decorators only). After that, the `PENDING_WORKFLOW` constant is unused. Leave it, since the assertions and everything else in that file must not change. If ruff flags it, a module-level constant is not flagged.

## Slices

1. Write `tests/unit/test_release_workflow.py` first. It fails because there is no file.
2. Write `.github/workflows/release.yml`, following the ordering rules and header-text constraints above.
3. Delete the three `PENDING_WORKFLOW` skip decorators in `tests/acceptance/test_f10_releases.py`.
4. Write `CHANGELOG.md`.
5. Write `RELEASING.md`.
6. Run `factory/validate all`, which covers lint, hygiene, typecheck and tests. Record in the build notes that the workflow was never run.

## Test Plan

`tests/unit/test_release_workflow.py` (typed, parsed YAML, a `workflow` fixture loads the file):
- Triggers are exactly `{"workflow_dispatch"}`. This covers criterion "fail if a push trigger is added".
- `bump` is `type: choice`, `required: true`, and its options equal `["major", "minor", "patch"]`.
- Top-level permissions equal `{"contents": "write", "packages": "write"}`.
- The `concurrency` group is set and `cancel-in-progress` is false.
- `release` has `needs == "test"` (or `["test"]`). Both jobs exist.
- The `test` job has a step whose `run` contains `factory/validate all` and another containing `pip-audit`.
- The `release` steps contain a build-push step with `platforms == "linux/amd64"` and tags that include both `ghcr.io/robearlam/spend-tracker:` with a version expression, and `ghcr.io/robearlam/spend-tracker:latest`.
- Step ordering by index: bump, then `uv lock`, then commit, then `git tag`, then push, then build-push, then `gh release create`. The push step comes after the tag step and before the image step.
- No `run` string contains `${{ inputs.`. The bump step has `env.BUMP` set from `inputs.bump`.
- Every `uses:` of a third-party action has a pinned major version, matching `@v\d+$`.
- The only `secrets.` reference in the whole text is `secrets.GITHUB_TOKEN`.
- `ci.yml` still has job names `validate` and `docker` (guards the "unchanged" criterion).

Acceptance (AT-077 to AT-079): the three existing tests pass against the new file. This is a text check. Sanity-check by reading the header lines above `jobs:` for forbidden words.

Repo checks: `check_repo_hygiene.py` runs inside `factory/validate lint` and covers the two new docs and the workflow. Ruff and mypy cover the new test file.

## Risks

- The text-based acceptance tests are brittle. A comment above `jobs:` that contains `push:` or `release:` fails them. Mitigation: a short header comment, then a read-through of the part above `jobs:`.
- `uv lock` after the bump only rewrites the project's own version entry. If it rewrites more, it would be a surprise in the release commit. Mitigation: `uv sync --locked` ran in the test job, so the lock was consistent beforehand.
- Branch protection may reject the bump push. This is documented in `RELEASING.md`, and only the maintainer's first real run can confirm it.
- Docker build in the release job is not smoke-tested. The `docker` job in CI builds the same Dockerfile.
- A partial failure after the tag push (for example the image push) leaves a tag without an image. `RELEASING.md` rollback covers it.

## Decisions

- Single `git push --atomic origin HEAD:main "v$VERSION"` for commit and tag — one step, no orphan tag if the branch push is rejected, and still contains the literal `git push` the tests look for.
- The `bump` input goes through `env: BUMP` and is passed as `"$BUMP"` — the task requires no interpolation into the shell string, which avoids script injection.
- The concurrency group does not cancel in-progress runs — cancelling a release halfway could leave a tag without an image.
- No new dependency — `pyyaml` and `types-pyyaml` are already locked as dev dependencies.
- Release job checks out `ref: main` with `fetch-depth: 0` — a release is always cut from `main`, and `--generate-notes` needs the tag history.
- Use the `users.noreply.github.com` address for the bot identity — it satisfies the hygiene script's email rule.
