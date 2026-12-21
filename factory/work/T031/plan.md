# Task Plan — T031: Release-ready image, compose file and README

Task: T031
Run: RUN-2026-12-21-T031-PLAN
Date: 2026-12-21

## Goal

Someone running Spend Tracker from the published image or from a local build gets one consistent
set of instructions. The README, `docker-compose.yml`, the `Dockerfile` and the release workflow
agree on how to run, upgrade, pin a version of and back up the app. The Docker static tests check
real structure instead of matching strings: a correct `.dockerignore` matcher, README commands
checked against the compose file, and a digest pin on the base image when one can be fetched.

## Acceptance Criteria

Refined from the task (scope unchanged):

1. **README "Upgrading" section** (heading `## Upgrading`, replacing `## Upgrade`) contains:
   - `Back up first`;
   - the published-image upgrade `docker compose pull && docker compose up -d`;
   - the local-build upgrade `git pull` then `docker compose up -d --build`;
   - a sentence saying database migrations run automatically on start and data in the volume is kept;
   - how to pin a version: set `SPEND_TRACKER_VERSION` (in `.env` or the shell) to a release number
     without the `v`, e.g. `SPEND_TRACKER_VERSION=1.3.0`, and that `latest` follows the newest release;
   - where the running version is shown: the sidebar footer (`Spend Tracker vX.Y.Z`) and Settings > About;
   - links to `RELEASING.md` and `CHANGELOG.md`;
   - a note that while the repository is private the image is private too, so run `docker login ghcr.io` first.
   The text "no image is published yet" is gone.
2. **Local address:** the README gives `http://127.0.0.1:8000` as the local address and contains no
   `localhost:8000`.
3. **Back up section:** the cold backup (stop, copy, start) uses a `docker compose` command, so it
   reads the Compose project's volume, and writes the archive to the host. The online backup writes
   its SQLite copy to `/tmp/...` inside the container (not under `/data`), copies it out with
   `docker compose cp`, and deletes it. `/data/backup.db` no longer appears anywhere. The CSV-export
   note stays.
4. **Compose:** the `image:` line stays `ghcr.io/robearlam/spend-tracker:${SPEND_TRACKER_VERSION:-latest}`
   with a comment directly above it saying releases are published as `:X.Y.Z` and `:latest` and how to
   pin. The loopback port line, `build: .`, the volume and the other keys are unchanged. A test checks that the
   compose image repository equals the repository in `release.yml`'s `docker/build-push-action` tags,
   and that those tags are exactly one version tag and `latest`.
5. **Base image pin:** if Build can fetch the multi-arch index digest of `python:3.12-slim`, both
   `FROM` lines read `python:3.12-slim@sha256:<64 hex>` with the same digest, the comment says how to
   refresh it, and `test_dockerfile_documents_how_to_pin_by_digest` is replaced by a test that every
   `FROM python:` line carries the same `@sha256:` digest. If it cannot be fetched, the Dockerfile and
   that test stay as they are and the build notes say so (the same decision as T027).
6. **`.dockerignore` matcher** follows Docker's rules: patterns are relative to the context root
   (a leading `/` is the same as none), `*` and `?` do not cross `/`, `**` matches any number of
   directories (including none), a pattern that matches a directory excludes everything in it, `!`
   re-includes, and the last matching pattern wins. Its own unit tests cover `**`, a leading slash, a
   negation, `*` not crossing `/`, and a directory covering its contents.
7. **`.dockerignore`** excludes nested caches and database files (`**/__pycache__`, `**/*.db` and so on),
   and the existing keep/exclude tests still pass with the new matcher, plus nested examples.
8. **README/compose consistency test:** every `docker compose` command in a README code block uses a
   known Compose subcommand. Every service it names (`exec`/`run` target, `cp` source) exists in
   `docker-compose.yml`. The variables in the README's Configuration table are exactly the
   `${SPEND_TRACKER_*}` variables in `docker-compose.yml`. Every `SPEND_TRACKER_*` variable named in
   the Upgrading section is a compose variable.
9. No bank, card issuer or personal detail in any new text; the only identifying string is `robearlam/spend-tracker`.
10. CI's `docker` job is green on the PR; `tests/acceptance/test_f09_docker.py` (AT-051 to AT-053) is
    not edited. `factory/validate all` passes.

PRD acceptance tests turned on: **none** (task file says "Acceptance tests: None"). AT-051, AT-052,
AT-053 must stay unchanged and keep passing in CI's `docker` job.

## Design

Design kinds touched: **none of UI, HTTP routes, data model or CLI**. This task changes only
deployment files, docs and tests. The user-facing "surface" is the README and compose file:

- `docker-compose.yml` (only addition is a comment):
  ```yaml
  services:
    app:
      # Releases are published as ghcr.io/robearlam/spend-tracker:X.Y.Z and :latest.
      # Pin one by setting SPEND_TRACKER_VERSION=X.Y.Z (no "v"); "docker compose up -d --build"
      # builds this image locally instead (see README, Upgrading).
      image: ghcr.io/robearlam/spend-tracker:${SPEND_TRACKER_VERSION:-latest}
      build: .
      ...unchanged
  ```
- README Back up commands (shape; exact prose is Build's):
  ```
  docker compose stop
  docker compose run --rm -T app tar czf - -C /data . > spend-tracker-backup.tgz
  docker compose start
  ```
  ```
  docker compose exec app python -c "import sqlite3; s = sqlite3.connect('/data/spend-tracker.db'); d = sqlite3.connect('/tmp/spend-tracker-backup.db'); s.backup(d); d.close(); s.close()"
  docker compose cp app:/tmp/spend-tracker-backup.db ./spend-tracker-backup.db
  docker compose exec app rm /tmp/spend-tracker-backup.db
  ```
  The image is Debian slim, so `tar` is present. The app user (UID 10001) owns `/data` and can write `/tmp`.
  Streaming the tar to stdout avoids host bind-mount permission problems.
- README Upgrading commands:
  ```
  docker compose pull && docker compose up -d
  ```
  ```
  git pull
  docker compose up -d --build
  ```

## Approach

1. **Matcher as a shared test helper.** `pathspec` is not a dependency (not in `pyproject.toml`), so
   write `tests/support/dockerignore.py`:
   - `read_patterns(text: str) -> list[str]`: strip lines, drop blanks and `#` comments.
   - `pattern_regex(pattern: str) -> re.Pattern[str]`: drop a leading `/`, collapse `./` and
     duplicate slashes, and drop any trailing `/`. Then translate: `**/` → `(?:.*/)?`, a final `**` → `.*`,
     `*` → `[^/]*`, `?` → `[^/]`, `[...]` copied as a class, everything else `re.escape`d; full match.
   - `is_ignored(path: str, patterns: list[str]) -> bool`: for each pattern in order, it matches if
     its regex full-matches the path or any parent prefix (`a`, `a/b`, ...); `!` sets ignored to False,
     otherwise True; last match wins.
   This follows moby's `patternmatcher` (MatchesOrParentMatches). It lives in `tests/support/` so the
   matcher and its tests are separate from the file checks.
2. **`test_docker_files.py`** uses the helper in place of `fnmatch` (remove the `fnmatch` import and
   `_ignored`). Add nested examples to the keep/exclude tests.
3. **`.dockerignore`**: change `*.db`, `*.db-shm`, `*.db-wal`, `__pycache__`, `.pytest_cache`,
   `.mypy_cache`, `.ruff_cache`, `.import_linter_cache` to `**/` forms. Under Docker's real rules the
   current entries only match at the root. Leave the rest (including `.env`, `.env.*`,
   `!.env.example` order) alone.
4. **README**: rewrite "Run with Docker" address (127.0.0.1), volume wording, "Back up" (compose-based
   cold backup, `/tmp` online backup), and replace "Upgrade" with "Upgrading" per AC 1. Update the
   Configuration table's `SPEND_TRACKER_VERSION` meaning ("a release number such as `1.3.0`, or
   `latest`"). Keep "Expose it deliberately", "Forgotten password" and the rest unchanged.
5. **README/compose test**: in `test_docker_files.py`, a helper `_compose_commands(markdown) -> list[list[str]]`
   collects lines inside fenced code blocks, splits each on `&&`, `shlex.split`s each part, and
   keeps those starting `docker compose`. A helper `_service_of(argv) -> str | None` skips global
   flags and reads the subcommand. For `exec`/`run`, the service is the first non-flag token after the
   subcommand. For `cp`, it is the part before `:` of the argument that has one. Assertions are in AC 8.
   The allowed subcommands are `up, down, pull, stop, start, restart, exec, run, cp, logs, ps`. Give
   the helper a small parametrised unit test, including a wrong service name that must be detected.
6. **Compose/release agreement test**: `yaml.safe_load` `.github/workflows/release.yml`, find the step
   whose `uses` starts with `docker/build-push-action`, split `tags` lines. Assert one tag ends `:latest`, the
   other ends `:${{ steps.bump.outputs.version }}`, and both share the repository
   `ghcr.io/robearlam/spend-tracker`, equal to the compose `image` up to the last `:`.
   Also assert the comment above `image:` mentions `:X.Y.Z` and `:latest`, by reading the line before
   `image:` in the raw text.
7. **Digest pin**: no Docker in the sandbox. Build may try the registry API anonymously (token from
   `auth.docker.io` for `repository:library/python:pull`, then a `HEAD` on
   `registry-1.docker.io/v2/library/python/manifests/3.12-slim` with the OCI index and Docker
   manifest-list `Accept` headers, and read `Docker-Content-Digest`). Only if that succeeds, pin both
   `FROM` lines and swap the test (AC 5). Otherwise fall back, and record it in the build notes.
   Do not pin the `ghcr.io/astral-sh/uv` COPY source (out of the task's "both FROM lines").
8. **CHANGELOG.md**: one `[Unreleased]` bullet: "Upgrade, version pinning and backup instructions for the
   published Docker image."
9. Do not touch `tests/acceptance/test_f09_docker.py`, `tests/support/docker.py`, CI or release workflows.

Files affected: `README.md`, `docker-compose.yml`, `.dockerignore`, `Dockerfile` (only if the digest
is fetched), `CHANGELOG.md`, `tests/unit/test_docker_files.py`, new `tests/support/dockerignore.py`,
new `tests/unit/test_dockerignore_matcher.py`.

## Slices

1. **Matcher**: add `tests/support/dockerignore.py` and `tests/unit/test_dockerignore_matcher.py`;
   switch `test_docker_files.py` to it; update `.dockerignore` to `**/` forms; add nested
   examples. `factory/validate lint typecheck test` green.
2. **Compose comment and release agreement**: comment above `image:`; the compose/release test.
3. **README**: Run with Docker (127.0.0.1, volume wording), Back up, Upgrading, Configuration row;
   update the existing README tests (`test_readme_documents_operating_the_app` heading list to
   "Upgrading", `test_readme_upgrade_matches_local_build` → expanded per AC 1,
   `test_readme_backup_stops_before_copying` plus no `/data/backup.db`, `/tmp/` online copy); add the
   compose-command/variable test and the 127.0.0.1 test. CHANGELOG line.
4. **Digest pin (conditional)**: try to fetch; pin both `FROM` lines and replace the comment test,
   or leave as is and note it.
5. `factory/validate all`; push; wait for CI `validate` and `docker` jobs.

## Test Plan

| AC | Test |
|---|---|
| 1 | `test_readme_upgrading_covers_published_and_local_images` (rewrite of `test_readme_upgrade_matches_local_build`): each required string/link in the Upgrading section; "no image is published yet" absent. `test_readme_documents_operating_the_app` heading list uses "Upgrading". |
| 2 | `test_readme_uses_loopback_address`: `http://127.0.0.1:8000` present, `localhost:8000` absent. |
| 3 | `test_readme_backup_stops_before_copying` extended: stop before start; every backup command is `docker compose ...` (no `docker run`); `/data/backup.db` absent; the online copy's target starts with `/tmp/`; that file is removed by a later `rm`; CSV-export note present. |
| 4 | `test_compose_image_matches_release_tags` (new); `test_compose_hygiene`, `test_compose_publishes_only_on_loopback` unchanged. |
| 5 | Digest fetched: `test_dockerfile_pins_base_image_by_digest` replaces `test_dockerfile_documents_how_to_pin_by_digest`. Not fetched: existing test stays. CI `docker` job proves the pinned image builds. |
| 6 | `tests/unit/test_dockerignore_matcher.py`, parametrised: `**/*.db` matches `a.db` and `x/y/a.db`; `*.db` matches `a.db` but not `src/a.db`; `/tests` behaves like `tests` and covers `tests/unit/x.py`; `.env.*` then `!.env.example` keeps `.env.example` and ignores `.env.local`; `node_modules` covers `node_modules/a/b.js`; `?` matches one non-slash char; `docs/**` covers `docs/a/b.md`; comments and blank lines dropped by `read_patterns`. |
| 7 | `test_dockerignore_keeps_build_inputs_in_the_context` and `test_dockerignore_excludes_tests_factory_data_and_secrets` on the new matcher, with added excluded paths `src/spend_tracker/__pycache__/app.cpython-312.pyc`, `scripts/__pycache__/build_assets.cpython-312.pyc`, `src/spend_tracker/local.db`. |
| 8 | `test_readme_compose_commands_match_compose_file` (new) and a parametrised `test_service_of_reads_exec_run_and_cp_targets` for the helper (wrong service detected). `test_env_example_documents_every_compose_variable` unchanged. |
| 9 | `check_repo_hygiene` in `factory/validate lint`; reviewer reads new text. |
| 10 | CI `docker` job (AT-051 to AT-053) green; `git diff` shows `tests/acceptance/test_f09_docker.py` untouched; `factory/validate all`. |

## Risks

- **No Docker in the sandbox.** The Dockerfile, `.dockerignore` and compose changes are only
  proven by CI's `docker` job. Keep Dockerfile edits to the conditional digest pin. Ship waits for `docker`.
- **`.dockerignore` `**/` change** could exclude a build input by accident. The keep-list test,
  using the now-correct matcher, guards it, and CI's image build checks the assets.
- **Digest fetch** may be blocked by the network sandbox. The fallback is defined, so the task does
  not stall. A pinned digest also needs refreshing for security updates; the comment says how.
- **README commands cannot be executed here.** `docker compose run -T ... > file` and
  `docker compose cp` are standard Compose v2 commands. The structural test checks service names, not
  behaviour. The maintainer is the final check.
- **Volume naming:** Compose prefixes the volume with the project name. The old
  `docker run -v spend-tracker-data:/data busybox` backup would have archived an empty volume.
  Moving to `docker compose run` fixes it. The README must not tell users to use the raw volume name.

## Decisions

- Write the `.dockerignore` matcher as a shared test helper (`tests/support/dockerignore.py`) with its own unit tests. `pathspec` is not a project dependency, and the task allows it only if it already is one.
- Change root-only `.dockerignore` entries (`*.db`, `__pycache__`, the cache folders) to `**/` forms. Under Docker's real rules, which the new matcher follows, they match only at the context root.
- Do the cold backup with `docker compose run --rm -T app tar czf - -C /data . > file`, not `docker run -v spend-tracker-data:/data busybox`. Compose prefixes named volumes with the project name, so the old command read the wrong, empty volume. Streaming to stdout avoids bind-mount permission problems for the non-root user.
- Write the online backup to `/tmp/spend-tracker-backup.db` in the container, copy it out with `docker compose cp`, then delete it. `/tmp` is outside the data volume and writable by the app user.
- Rename the README section from "Upgrade" to "Upgrading", as the task names it. Keep the `git pull` plus `--build` path alongside `pull && up -d`, because compose has both `image:` and `build:` (ADR-007).
- Check README/compose consistency in fenced code blocks only: services named by `exec`/`run`/`cp`, an allowlist of subcommands, and Configuration-table variables equal to compose variables. These are the parts that can drift; prose is not parsed.
- Check that the compose image repository equals the `release.yml` build-push tags, and that the tags are one version tag plus `latest`. This turns "matches what T029 publishes" into a structural check instead of a string match.
- Build tries the Docker Hub registry API anonymously for the `python:3.12-slim` index digest, because the sandbox has no Docker CLI. On failure it keeps the T027 fallback and records it in the build notes.
- Leave the `ghcr.io/astral-sh/uv` COPY source on its version tag. The task scopes digest pinning to the two `FROM` lines.
- Add one CHANGELOG `[Unreleased]` bullet for the new upgrade and backup instructions. ADR-007 keeps a Keep a Changelog file, and each task so far has added its user-visible change there.
