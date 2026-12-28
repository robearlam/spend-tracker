# Task Plan — T055: Static file addresses carry the running version

Task: T055
Run: RUN-2026-12-28-T055-PLAN
Date: 2026-12-28

## Goal

Every stylesheet, script and icon address on every page ends `?v=<running version>`, so after an upgrade a browser can't keep using the previous version's files (PRD 007 change 1; ADR-015). Nothing visible changes, and files are served as before.

## Acceptance Criteria

1. `create_app(settings, *, clock, pdf_extractor, version: str | None = None)` sets `app.state.version` to `version`, or to `get_version()` when it is None. `cli.py` is unchanged.
2. The footer (`frame.html`, `auth.html`), Settings and the static addresses all show `app.state.version`. The `app_version` Jinja global no longer exists.
3. `static_url(path)` returns `/static/<path>?v=` plus `urllib.parse.quote(version, safe="")`, so `0.2.2.dev22+gab3bb78` gives `?v=0.2.2.dev22%2Bgab3bb78`. It works in pages and in any template rendered with `request` in its context.
4. No file under `web/templates/` contains `/static/`. No hand-written source (`frontend/*.css`, `web/static/js/`) contains `/static/` or `url(`, apart from Tailwind `@source` lines in CSS (see Decisions). A unit test fails otherwise. Vendored and compiled files are not checked.
5. The `app_factory` fixture accepts `version=` and passes it to `create_app`; without it the app runs as `get_version()`.
6. Both `/static/<path>` and `/static/<path>?v=...` answer 200 with the same bytes. No response header, including the Content-Security-Policy, changes.
7. AT-187 to AT-191 are enabled by deleting only their `skip` decorators, and pass. Every earlier acceptance test passes unedited.
8. `CHANGELOG.md` has an Unreleased entry for the change.

PRD acceptance tests turned on, all in `tests/acceptance/test_f13_static_versions.py`:

| ID | Test |
|---|---|
| AT-187 | `test_f13_every_address_carries_the_version_and_answers` |
| AT-188 | `test_f13_a_new_version_changes_every_address` |
| AT-189 | `test_f13_a_development_version_is_url_encoded` |
| AT-190 | `test_f13_no_page_has_an_address_without_the_version` |
| AT-191 | `test_f13_the_year_chart_draws_its_bars` (browser; passes against today's charts) |

## Design

**UI:** no visible change and no mockup.

**API contract:** no new route, query handling or header. The `StaticFiles` mount ignores `?v=`.

**Python surface** in `web/templating.py`:

- A context processor passed to `Jinja2Templates(..., context_processors=[...])`, returning `{"app_version": request.app.state.version}`. It replaces line 19 (`templates.env.globals["app_version"] = get_version()`); drop the `get_version` import.
- A global `static_url`, decorated with `@pass_context`, with signature `static_url(context: dict[str, object], path: str) -> str`. It follows the pattern of `csrf_token`: read `context["request"]`, raise `TypeError` if it is not an `HTTPConnection`, then return `f"/static/{path}?v={quote(request.app.state.version, safe='')}"`. `path` has no leading slash, for example `static_url('js/app.js')`.

The context processor runs only for `TemplateResponse`. The two direct `get_template(...).render(...)` calls in `web/routes/insights.py` render fragments that use neither `app_version` nor `static_url`, so they stay as they are. No macro uses either, so no import needs `with context`.

**Data model and CLI surface:** no change.

## Approach

Follow ADR-015 as written: the version moves from a module-wide global to per-app state, and one helper builds every address.

Files affected:

- `src/spend_tracker/app.py`: add the keyword-only `version` argument; set `app.state.version = version if version is not None else get_version()` with the other `app.state` lines; import `get_version` from `spend_tracker.version`.
- `src/spend_tracker/web/templating.py`: the context processor and `static_url`, as in Design.
- `src/spend_tracker/web/templates/base.html`: the six addresses on lines 8 to 13 (`css/app.css`, `icons/favicon.ico`, `icons/favicon.svg`, `icons/apple-touch-icon.png`, `vendor/htmx.min.js`, `js/app.js`). Keep the other attributes and the order.
- `src/spend_tracker/web/templates/dashboard/index.html` and `reporting/index.html`: `vendor/chart.umd.min.js` and `js/charts.js`.
- `tests/conftest.py`: `build` gains `version: str | None = None` and passes it to `create_app`.
- `CHANGELOG.md`: add `### Fixed` under `## [Unreleased]`, saying that after an upgrade the browser now loads the new version's styles, scripts and icons rather than saved copies of the old ones.

`settings/index.html`, `auth.html` and `frame.html` keep using `app_version` unchanged. `Site.run_as` and `static_addresses` already exist in `tests/support/`. The coding standard and `AGENTS.md` already describe `static_url`.

## Slices

1. `create_app` gains `version` and sets `app.state.version`; `app_factory` passes it through.
2. Replace the `app_version` global with the context processor and add `static_url`.
3. Change the addresses in `base.html`, `dashboard/index.html` and `reporting/index.html`.
4. Add the new unit and integration tests.
5. Delete the five `skip` decorators in `test_f13_static_versions.py` and add the CHANGELOG entry. Run `factory/validate all`.

## Test Plan

New `tests/unit/test_static_addresses.py`:

- Every file under `web/templates/` lacks `/static/` (criterion 4).
- Every `frontend/*.css` file and every file under `web/static/js/` lacks `/static/` and `url(`. For CSS, drop lines whose stripped text starts with `@source` before checking. Assert that each file list is non-empty, so a moved folder can't pass silently (criterion 4).
- `static_url` rendered through `templates.env.from_string(...)` with `request=Request({"type": "http", "app": app})`, where `app` is a `Starlette()` with `app.state.version` set: parametrize a plain version and one containing `+` and `/`, expecting `%2B` and `%2F` (criterion 3).

New `tests/integration/test_static_versions.py`:

- `app_factory()` gives `app.state.version == get_version()`, and `app_factory(version="9.8.7")` gives `"9.8.7"`, read through `client.app` (narrow it with `isinstance(..., FastAPI)` for mypy) (criteria 1 and 5).
- With `version="9.8.7"`, `/setup` shows `Spend Tracker v9.8.7` in the footer (criterion 2).
- `/static/js/app.js` and `/static/js/app.js?v=9.8.7` give the same status, body, Content-Security-Policy and Cache-Control (criterion 6).

Existing and acceptance tests:

- AT-187: criteria 3 and 6, and the Settings version (criterion 2). AT-188 and AT-189: criteria 2 and 3. AT-190: every page type, logged in and out (criterion 4). AT-191: the Reporting year chart draws bars.
- `test_health.py`, `test_settings.py`, `test_setup.py`, `test_cache_headers.py` and `test_f01_favicon.py` pass unedited (criteria 2, 6 and 7).

## Risks

- A missing `app_version` renders as an empty string rather than failing. It would happen only if a template using it were rendered without `TemplateResponse`; none is today, and AT-187 and the footer test cover the normal route.
- AT-187 and AT-191 need the built assets and, for AT-191, a browser. Run `factory/validate build` first; report it if the browser test can't run.

## Decisions

- The unit test over hand-written CSS ignores Tailwind `@source` lines, and `frontend/app.css` is not changed. Line 6 (`@source "../src/spend_tracker/web/static/js";`) contains `/static/`, but it is a build-time file path that no browser requests, so a plain substring check would fail on today's code.
- The CHANGELOG entry goes under Unreleased in a new Fixed section, because the change repairs stale files after an upgrade and alters nothing visible.
