# Task Plan — T027: Safer Docker defaults and README

Task: T027
Run: RUN-2026-12-21-T027-PLAN
Date: 2026-12-21

## Goal

A fresh `docker compose up -d` publishes the app only on the host's loopback address, so nobody else on a shared network can claim `/setup`. The README gives backup and upgrade advice that cannot corrupt the database and matches what the repo really ships. The image build is reproducible (base image pinned by digest, no hard-coded Python path), the notices file is complete, and static tests guard all of it.

## Acceptance Criteria

1. **CI first.** Before any other change, Build checks the latest `docker` job result on `main` (`gh run list --workflow CI --branch main`, then `gh run view --log-failed`). If it is not green, Build fixes what it reports first and says so in the build notes. If `gh` is unavailable, Build records that and relies on the PR's `docker` job. (The Planner's own `gh` call was denied, so the state of `main` is unknown.)
2. `docker-compose.yml` publishes `127.0.0.1:${SPEND_TRACKER_PORT:-8000}:8000`. `docker compose config` shows host IP `127.0.0.1`. The default is still port 8000.
3. README, "Run with Docker": states the loopback-only default and why. A new "Expose it deliberately" subsection tells the user to change the mapping (for example `0.0.0.0:8000:8000`, or a LAN address) and to put TLS in front, and to set `SPEND_TRACKER_SECURE_COOKIES=true`. It says to create the account before exposing it.
4. README, "Back up": the method is stop, copy, start (`docker compose stop`, the busybox tar command, `docker compose start`), or SQLite's online backup (`sqlite3 /data/spend-tracker.db ".backup ..."` or Python's `sqlite3.Connection.backup`, run so it works inside the container without extra tools). The "with the app running or stopped" sentence and the bare "copy the db out" advice are removed. It mentions the in-app CSV export under Settings (T013) as a readable copy, not a restore path.
5. README, "Upgrade": matches `build: .`. The section is `git pull` then `docker compose up -d --build`. It notes that `docker compose pull` applies only if the user sets `SPEND_TRACKER_VERSION` to a published tag, and that nothing is published until Milestone 3. It keeps "Back up first".
6. Dockerfile: both `FROM python:3.12-slim` lines become `python:3.12-slim@sha256:<digest>`, with a comment above saying how to update it. The comment names the command that shows the digest (`docker buildx imagetools inspect python:3.12-slim`) and says to change both stages together. The hard-coded `python3.12` paths in the asset check are replaced by a path derived from the venv's interpreter. The uv pin stays as is.
7. `THIRD_PARTY_NOTICES.md`: lists every runtime package in `uv export --no-dev --no-hashes --no-emit-project`, including transitive ones (uvicorn[standard] extras, starlette, pydantic, pdfminer.six, pypdfium2, Pillow, cryptography, and so on), each with its licence and project URL. Jinja2 reads `BSD-3-Clause`. The "Their own dependencies carry their own licences" sentence goes.
8. `tests/unit/test_docker_files.py` is rewritten around parsed YAML and parsed Dockerfile instructions. The checks are in the Test Plan.
9. AT-051 to AT-053 (`tests/acceptance/test_f09_docker.py`, `tests/support/docker.py`) are untouched and pass in CI's `docker` job, which is green on the task's PR.
10. No real data, bank, issuer or personal name appears in any new text. `factory/validate all` passes.

PRD acceptance tests turned on by this task: none (AT-051 to AT-053 are only kept passing).

## Design

Only the deployment surface changes (no UI, route, data model or CLI change).

**Compose port mapping**

```yaml
ports:
  - "127.0.0.1:${SPEND_TRACKER_PORT:-8000}:8000"
```

No new environment variable: the bind address is deliberately edited in the file, not set from `.env`, so exposing the app is a visible act. `.env.example` is unchanged.

**Dockerfile shape**

```dockerfile
# Base image pinned by digest. To update: run
#   docker buildx imagetools inspect python:3.12-slim
# copy the top-level "Digest:" and replace it on BOTH FROM lines.
FROM python:3.12-slim@sha256:<digest> AS builder
...
RUN SITE="$(/app/.venv/bin/python -c 'import sysconfig; print(sysconfig.get_path("purelib"))')" \
    && test -f "$SITE/spend_tracker/web/static/css/app.css" \
    && test -f "$SITE/spend_tracker/web/static/vendor/htmx.min.js" \
    && test -f "$SITE/spend_tracker/web/static/vendor/chart.umd.min.js"
FROM python:3.12-slim@sha256:<digest> AS runtime
```

The COPY of `/app/.venv` into the runtime stage keeps working because both stages use the same pinned image, so the interpreter path matches.

**README sections touched**: "Run with Docker", "Configuration" (port row says it binds to 127.0.0.1), "Back up", "Upgrade".

## Approach

1. Check CI on `main` first; fix anything it reports before the rest.
2. Edit the compose file, Dockerfile, README and notices directly. These are small text edits.
3. Digest: Build looks it up from the registry (`curl` of the manifest list `Docker-Content-Digest`, or `docker buildx imagetools inspect` if Docker exists; the sandbox has none, so use the registry HTTP API if the network allows). Use the multi-arch index digest, not a single-platform one, so the build works on both amd64 and arm64. If the digest cannot be obtained, Build stops and reports it instead of inventing one.
4. Notices: derive the package list from `uv export --no-dev --no-hashes --no-emit-project`. Take each licence from installed package metadata (`importlib.metadata`, the `License-Expression` field first, then the `License` classifier). Do this with `uv run python -I -c ...` read-only, and type the results into the table by hand (Edit tool). Do not add a script.
5. Tests: parse the compose file with `yaml.safe_load`. Parse the Dockerfile with a small helper in the test module (join `\` continuations, split into `(INSTRUCTION, args)` per stage, skip comments). PyYAML is already in `uv.lock` but only transitively (uvicorn extras), so declare it for the tests with `uv add --dev pyyaml types-pyyaml` (`types-pyyaml` because mypy runs in strict mode over `tests`). Commit `pyproject.toml` and `uv.lock` together. Both are permissively licensed dev-only packages and add nothing to the image.
6. The vendored-JS test reproduces `.dockerignore` semantics in a tiny matcher: last matching pattern wins, `!` negates, directory patterns cover their contents. It asserts that `src/spend_tracker/web/static/vendor` is not ignored in the context. Today `.dockerignore` ignores it, because the builder generates the files, so that is not an accident. See Decisions: the test therefore asserts what the build needs, which is that the sources for the build (`package.json`, `package-lock.json`, `frontend/`, `scripts/build_assets.py`, `src/`, `.python-version`) are in the context. It also asserts that the Dockerfile asset check names the vendored JS files and that `scripts/build_assets.py` runs before the no-dev install.

## Slices

1. Verify CI on `main`; fix and note anything it reports.
2. Compose: loopback bind. Update the compose test to match (red/green).
3. Dockerfile: digest pin with comment and derived site-packages path.
4. README: run/expose, back up, upgrade, configuration row.
5. `THIRD_PARTY_NOTICES.md`: full runtime list, exact Jinja2 licence.
6. Dev dependency `pyyaml` and `types-pyyaml`; rewrite `tests/unit/test_docker_files.py` with parsed YAML and Dockerfile instructions, plus the `.dockerignore` matcher.
7. `factory/validate all`; push and wait for the CI `docker` job (Ship waits on it).

## Test Plan

All in `tests/unit/test_docker_files.py`, no Docker needed. Each assertion is on parsed structure, not substring presence.

| Criterion | Test |
|---|---|
| 2 loopback bind | Parse compose; the single `app` port entry splits to host IP `127.0.0.1`, host port expression `${SPEND_TRACKER_PORT:-8000}`, container port `8000`. Fails if the IP is removed or set to `0.0.0.0`. |
| 2 compose hygiene | `build == "."`, image name prefix, `restart == "unless-stopped"`, named volume mounted at `/data` and declared top-level, no `privileged`, no `user: root`. |
| Non-root | Final stage instructions: last `USER` is `app` and comes before `CMD`; `RUN` instruction creates uid 10001; no `USER root` in any stage. Fails if `USER app` is dropped. |
| Healthcheck, volume, port, cmd | Final stage has `HEALTHCHECK` using `/healthz`, `VOLUME ["/data"]` or `/data`, `EXPOSE 8000`, `ENV` data dir, and exact `CMD` JSON list. |
| 6 digest pin | Every `FROM` has an `@sha256:` followed by 64 hex characters. A preceding comment mentions how to update. No `python3.12` literal in any `RUN`. |
| Vendored JS in image | The asset-check `RUN` names `htmx.min.js` and `chart.umd.min.js`; `build_assets.py` runs before `uv sync --no-dev`. The `.dockerignore` matcher confirms the build inputs are in the context and that tests, factory, data, `.env` are excluded. If anyone swaps the negation order so a needed path is ignored, it fails. |
| `.env.example` | Every `${SPEND_TRACKER_*}` variable in compose is documented (kept, now via parsed YAML text). |
| 3, 4, 5 README | Headings exist; README has the `127.0.0.1` statement, an expose-deliberately heading mentioning TLS; Back up section contains `docker compose stop` before `docker compose start` and does not contain "running or stopped"; Upgrade contains `--build`; README mentions the CSV export. |
| 7 notices | Every package from `uv.lock` that is a runtime dependency appears in the notices. The test walks `uv.lock` (parsed with `tomllib`) from the project's `dependencies` including the extras of `uvicorn[standard]`, and asserts each name appears (case and `-`/`_` insensitive). Jinja2 line contains `BSD-3-Clause`. |
| 1, 9 | CI `docker` job on the PR; AT-051 to AT-053 are not edited (diff check at review). |
| 10 | `factory/validate all`, including repo hygiene for names. |

## Risks

- **No Docker in the sandbox**: the Dockerfile and compose changes are proven only by CI. Keep changes minimal and mirror known-good syntax. Ship must wait for the `docker` job.
- **Digest lookup may be blocked** by the sandbox network. If so, Build reports it and stops rather than guessing a digest.
- **Notices walk**: resolving extras in `uv.lock` is slightly fiddly. A fallback is a hand-maintained list inside the test, but then it can go stale, so prefer the lock walk.
- **A pinned digest gets stale**: the comment documents the update; a Dependabot-style automation is out of scope.
- **Compose `127.0.0.1` binding and the Docker tests**: `tests/support/docker.py` already uses `127.0.0.1`, so AT-051 to AT-053 are unaffected. Do not change that helper.
- **Reverse proxy users** on the same host reach the app over loopback; users on another host must edit the mapping, which the README explains.

## Decisions

- Loopback bind is fixed in the compose file, with no `SPEND_TRACKER_BIND` variable — a variable would make exposure a silent `.env` change and add a documented variable to keep in step.
- Keep the `SPEND_TRACKER_PORT` override inside the loopback mapping — existing users and the Docker tests rely on it.
- Online backup in the README is `sqlite3` via Python's built-in module run with `docker compose exec` — the runtime image has no `sqlite3` CLI, and Python's `Connection.backup` is the supported online method.
- Upgrade section uses `git pull` and `docker compose up -d --build` — `build: .` is what is really used, and no image is published until Milestone 3.
- Pin the multi-arch index digest, not a platform digest — the image must build on amd64 CI and arm64 developer machines.
- Add `pyyaml` and `types-pyyaml` as dev dependencies instead of relying on the transitive copy — the tests import it directly, and strict mypy needs the stubs.
- The vendored-JS static test asserts the build inputs and the in-image asset check rather than un-ignoring `static/vendor` in `.dockerignore` — the vendored JS is generated inside the builder stage by `build_assets.py`, so ignoring host copies is correct and the guard must protect the build path.
- Notices are written by hand from package metadata, guarded by a lock-walking test — no new script, and drift is caught by the test.
