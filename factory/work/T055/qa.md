# QA Review — T055: Static file addresses carry the running version

Task: T055
Run: RUN-2026-12-28-T055-QA
Date: 2026-12-28
Base commit: 22e6ca9ac2d50cfbbaf62acd57147ee2317cc22f

## Verdict

Pass With Minor Issues

All acceptance criteria are met. `factory/validate all` was rerun in QA and passed 5/5 (3097 tests
passed, 16 skipped; 21 screens passed). The skips shown include the Docker installer tests, which
were not run; no T055 criterion depends on them. The task names no mockup and changes nothing
visible, so no screenshot comparison was needed.

## Acceptance Criteria Review

| Criterion | Result | Evidence |
|---|---|---|
| `create_app(version=None)` sets `app.state.version` to the argument or `get_version()`; `cli.py` passes nothing; footer, Settings and addresses read it; the `app_version` global is gone | Met | `app.py` sets it from the argument or `get_version()`; `cli.py` is not in the diff. `templating.py` replaces the global with the `_version_context` processor. The `frame.html`, `auth.html` and `settings/index.html` uses are all rendered with `TemplateResponse`. The only direct `render` calls (`insights.py:105,110`) render fragments that use neither name. |
| `static_url` returns `/static/<path>?v=` plus `quote(version, safe="")`, in pages and in fragments with a `request` | Met | `templating.py` `static_url`; unit test with `+` and `/` rendered from a string with `request`; AT-189. |
| No `/static/` in templates; no `/static/` or `url(` in hand-written sources; a unit test fails otherwise | Met | `tests/unit/test_static_addresses.py`; a search of `src/` finds no literal static address in any template. Tailwind `@source` lines are skipped, as recorded in the decision log. |
| `app_factory` accepts `version=`; without it the app runs as `get_version()` | Met | `tests/conftest.py`; `test_the_app_runs_as_the_installed_version_unless_told_otherwise`. |
| Plain address still answers 200; headers and Content-Security-Policy unchanged | Met | No middleware or mount change in the diff; AT-187; `test_a_versioned_address_is_served_like_the_plain_one`. |
| AT-187 to AT-191 enabled by deleting only the decorators, and pass; earlier acceptance tests unedited | Met | The diff of `test_f13_static_versions.py` removes five decorators only; no other acceptance file changed; `acceptance.toml` flips five `enabled` flags only; test run passed, browser tests included. |
| `CHANGELOG.md` has an Unreleased entry (plan criterion 8) | Met | New Fixed section under Unreleased. |

The code follows the plan's design and ADR-015. `.github/` is unchanged.

## Correctness Pass Findings

1. `CHANGELOG.md:10`, local Docker builds link `?v=0.0.0`: **spec question**, non-blocking. The
   facts are right (`Dockerfile:15`, `README.md:201`), but PRD 007 Out of Scope and ADR-015
   exclude builds with no version passed in. The changelog describes released versions, and
   release images and Proxmox installs carry one. The wording stays; resolution added to the
   decision log. A local build's first upgrade to this change is still covered, because
   `?v=0.0.0` differs from the old unversioned address.
2. `tests/unit/test_static_addresses.py:24`, hidden files are read: **confirmed** by reading the
   code, Low. `rglob("*")` matches a `.DS_Store`, which is git-ignored, and `read_text` with UTF-8
   can fail on its binary content. No such file is present now and the test passes. Not
   reproduced by running it.

## Issues

| # | Severity | Blocking | Issue | Why it does not block |
|---|---|---|---|---|
| 1 | Low | No | `tests/unit/test_static_addresses.py:24`: `_files(..., "*")` includes hidden files, so a stray binary `.DS_Store` in `web/templates/` or `static/js/` could raise `UnicodeDecodeError`. | Test-only, needs a stray local file, and does not affect a clean checkout or CI. |
| 2 | Low | No | Spec question: local builds share `?v=0.0.0`, so the changelog's claim does not hold between two local builds. | Explicitly out of scope in PRD 007 and ADR-015. |

### Follow-ups

Candidate follow-up task: in `tests/unit/test_static_addresses.py`, skip files whose name starts
with a dot (issue 1).

## Test Coverage Review

- AT-187 to AT-190 fail without the change, since the old addresses had no `?v=` and the version
  could not be chosen. AT-191 is a guard that passes against the earlier charts, as the task says.
- The unit tests cover the encoding and the no-literal-address rule; the integration tests cover
  the per-app version, the footer and unchanged serving.
- The header comparison in the integration test is a regression guard; it covers
  Content-Security-Policy and Cache-Control.
- New tests define no stand-ins or subclasses of internal interfaces. The `Starlette()` app in the
  unit test is the real framework class used as a holder for `app.state`.
- Not run: the Docker installer tests (`test_f11_proxmox_update.py`); unrelated to this task.
