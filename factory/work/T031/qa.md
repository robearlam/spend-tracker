# QA Review — T031: Release-ready image, compose file and README

Task: T031
Run: RUN-2026-12-21-T031-QA

## Verdict

Pass With Minor Issues

I reproduced `factory/validate all`. All 5 stages passed: lint (including repo hygiene), typecheck, build, test (2190 passed, 3 Docker acceptance tests skipped) and screens (19 passed). All 10 criteria are met except one I couldn't check here: CI's `docker` job (AC 10), which needs Docker. It is listed below as not run. Every correctness-pass finding is non-blocking or rejected. I found no blocking issue.

## Acceptance Criteria Review

1. README `## Upgrading`: met. The section has "Back up first", `docker compose pull && docker compose up -d`, `git pull` then `docker compose up -d --build`, and the sentence that migrations run on start and data in the volume is kept. It shows how to pin with `SPEND_TRACKER_VERSION=1.3.0` (no `v`), says `latest` follows the newest release, and gives the sidebar footer `Spend Tracker vX.Y.Z` and Settings > About as where the version shows. The About card exists in `src/spend_tracker/web/templates/settings/index.html:16`. It links `RELEASING.md` and `CHANGELOG.md` and has the `docker login ghcr.io` note. "no image is published yet" is gone. Covered by `test_readme_upgrading_covers_published_and_local_images`, and the heading list in `test_readme_documents_operating_the_app` now uses "Upgrading".
2. Local address: met. The README has `http://127.0.0.1:8000` and no `localhost:8000` (`test_readme_uses_loopback_address`).
3. Back up: met. The cold backup is `docker compose stop` / `docker compose run --rm -T app tar czf - -C /data . > spend-tracker-backup.tgz` / `docker compose start`. The Dockerfile has only `CMD`, no `ENTRYPOINT`, so `run app tar ...` runs tar directly. The Debian slim base has tar. `-T` keeps the stream binary-clean. The online backup writes to `/tmp/spend-tracker-backup.db`, copies it out with `docker compose cp app:/tmp/...` and then runs `rm`. `git grep backup.db` outside `factory/` finds only these lines and the tests, so `/data/backup.db` is gone. The CSV-export note stays.
4. Compose: met. Only a three-line comment was added above the unchanged `image:` line. It names `:X.Y.Z`, `:latest` and the `SPEND_TRACKER_VERSION` pin. `test_compose_image_matches_release_tags` parses `release.yml` (lines 98-100: one `${{ steps.bump.outputs.version }}` tag and `latest`, both `ghcr.io/robearlam/spend-tracker`) and checks the compose repository equals it. It also checks the comment block. The loopback, volume and hygiene tests are unchanged and pass.
5. Base image pin: met through the plan's defined fallback. The build record says the anonymous registry request was denied and the sandbox has no Docker CLI. The Dockerfile and `test_dockerfile_documents_how_to_pin_by_digest` are unchanged, the same as T027. The task file and plan AC 5 both allow exactly this, so it is acceptable. The pin stays a follow-up.
6. Matcher: met. `tests/support/dockerignore.py` drops a leading `/`, keeps `*` and `?` within a segment, treats `**/` as zero or more directories, lets a directory cover its contents through parent prefixes, applies `!` and lets the last match win. `tests/unit/test_dockerignore_matcher.py` covers `**`, a leading slash, negation and its order, `*` not crossing `/`, a directory covering its contents, and comment stripping.
7. `.dockerignore`: met. The db files and caches now use `**/` forms. The keep and exclude tests run on the new matcher with nested examples (`src/spend_tracker/__pycache__/...`, `scripts/__pycache__/...`, `src/spend_tracker/local.db`) and a nested template that must stay in the context.
8. README/compose consistency: met. `test_readme_compose_commands_match_compose_file` checks the subcommand allowlist and that every exec/run/cp service exists. It also checks that the Configuration-table variables equal the compose variables, and that Upgrading names only compose variables. The helper has parametrised tests and a test that catches a wrong service.
9. No bank, issuer or personal detail: met. I read every added line, and only `robearlam/spend-tracker` appears. The hygiene check is clean.
10. `factory/validate all` passes: met, reproduced. `tests/acceptance/test_f09_docker.py`, `tests/support/docker.py`, `.github/` and the `Dockerfile` are not in the diff (`git diff --stat` lists only the 7 planned files). **Not run: CI's `docker` job.** There is no Docker in this sandbox. AT-051 to AT-053, the image build with the new `.dockerignore`, and the README backup commands depend on it, so I did not count them as passed. Ship must wait for that job, as the task notes say.

## Correctness Pass Findings

1. `tests/support/dockerignore.py:53`, backslash is literal and `a**b` is handled differently from moby: confirmed. moby treats `\` as an escape on Linux and turns an inner `**` into `(.*/)?` rather than `.*`. No pattern in `.dockerignore` uses either form, and neither is in AC 6. Non-blocking, Low: an edge case outside normal use.
2. `.dockerignore:16`, `.env` and `.env.*` match only at the root: confirmed as behaviour, resolved as a spec question. The plan (Approach step 3) deliberately left these entries alone. The issue predates the task. A nested `.env` would reach only the builder stage, never the runtime image. I recorded a decision and listed it as a follow-up. Non-blocking, Low.
3. `README.md:84`, stdout redirect of `docker compose run -T`: partly confirmed. Compose v2 writes its progress output to stderr, and `-T` disables the TTY, so normal use gives a clean archive. The image is already present after `stop`, so no pull output runs. A failed run does leave a truncated file. Non-blocking, Low: failure path only.
4. `tests/unit/test_docker_files.py:296`, `&&` split before `shlex.split`: confirmed. A quoted `&&` or a backslash continuation would break it, but no README code block has either and the test passes. Non-blocking, Low.
5. `tests/unit/test_docker_files.py:410`, exact count of 6 backup commands: confirmed as a brittleness that only matters on future README edits. It still checks the AC correctly. Non-blocking, Low.
6. `README.md:96`, leftover `/tmp/spend-tracker-backup.db` if a step fails: confirmed, but harmless. The file sits in the container's writable layer, not in the `/data` volume, so it doesn't break AC 3. It disappears when the container is recreated, for example on upgrade. Non-blocking, Low.

Base image digest pin not done: accepted. It is the plan's documented fallback (AC 5), the build notes record it, and it stays a follow-up.

## Issues

No blocking issues.

1. Low, non-blocking: the matcher's backslash and inner-`**` handling differs from moby (finding 1). Unused forms, so it doesn't affect any check.
2. Low, non-blocking (spec question, decision recorded): `.env` and `.env.*` in `.dockerignore` are root-only (finding 2). This predates the task, the plan left it alone on purpose, and it doesn't reach the runtime image.
3. Low, non-blocking: the cold backup leaves a truncated archive if the run fails (finding 3). Failure path only.
4. Low, non-blocking: `_compose_commands` splits on `&&` before shell parsing (finding 4). No current README input triggers it.
5. Low, non-blocking: the backup test asserts an exact command count (finding 5). Test brittleness only.
6. Low, non-blocking: a failed online backup can leave a stale `/tmp` file in the container (finding 6). It isn't in the volume and goes away on recreate.

Decision-log entry added (QA): keep the root-only `.env` entries for T031, with recursive forms as a follow-up.

## Test Coverage Review

- AC 1, 2 and 3: the README tests would fail if any required phrase, link, command or address came back wrong. Examples: `localhost:8000` returning, `/data/backup.db` reappearing, or the `cp` and `rm` steps going missing or out of order.
- AC 4: `test_compose_image_matches_release_tags` would fail if the compose repository or the release tags drifted, or the comment lost `:X.Y.Z` or `:latest`.
- AC 6 and 7: the matcher tests would fail under the old `fnmatch` logic (for example, `*.db` vs `src/a.db`, and `/tests` vs `src/tests/x.py`). The nested-path cases in the exclude test would fail against the old root-only `.dockerignore` entries.
- AC 8: the compose-consistency test plus its wrong-service test would catch a renamed service or a Configuration-table drift.
- The new tests use no stand-ins of internal interfaces. They are static file checks in `tests/unit/`. No acceptance test was edited.
- Not run: CI's `docker` job (AT-051 to AT-053, image build, real `.dockerignore` effect). AC 10's CI part depends on it.

## Follow-ups

Candidate follow-up task, "Docker docs and matcher polish":
- Pin `python:3.12-slim` by multi-arch `@sha256:` digest in both `FROM` lines where registry access exists, and swap the comment test for a digest test.
- Make `.env` and `.env.*` recursive in `.dockerignore` (`**/.env`, `**/.env.*`, `!**/.env.example`), with nested test cases.
- Match moby for backslash escapes and an inner `**` in `tests/support/dockerignore.py`.
- Make `_compose_commands` shell-parse before splitting on `&&` and join backslash continuations. Loosen the exact-count assertion in the backup test.
- Backup docs: write the cold archive to a temp name and rename it on success. Have the online backup clean up `/tmp` even if a step fails.
