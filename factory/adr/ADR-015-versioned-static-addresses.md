# ADR-015: Static file addresses carry the running version

Date: 2026-12-28

## Status

Accepted (RUN-2026-12-28-PROJECT-ARCHREV)

## Context

PRD `factory/prds/007-spend-tracker-reporting-fixes.md`: the templates link static files at fixed addresses, so after an upgrade a browser can keep the previous version's scripts and styles. Every static address must carry `?v=<running version>`, URL-encoded, with no change to how files are served, to the response headers or to the stack. Tests must be able to run the app as a chosen version. Today `app_version` is a Jinja global fixed when `web/templating.py` is imported.

## Decision

- **The version belongs to the app.** `create_app` gains a keyword-only `version: str | None = None`; it sets `app.state.version` to it, or to `get_version()` when None. `cli.py` passes nothing. There is no environment variable or setting for it.
- **One source for templates.** The `app_version` global is removed. `templates` takes a Starlette context processor that gives `app_version` from `request.app.state.version`, so the footer, Settings and the addresses always agree.
- **One helper.** `web/templating.py` registers the global `static_url(path)` (`pass_context`, reads `request.app.state.version`). `static_url('js/app.js')` returns `/static/js/app.js?v=` followed by `urllib.parse.quote(version, safe="")`, so `+` becomes `%2B`. It works in pages and in fragments rendered with a `request` in the context.
- **Templates never spell `/static`.** Every stylesheet, script and icon reference in `base.html`, `dashboard/index.html` and `reporting/index.html` calls `static_url`. A unit test fails if any file under `web/templates/` contains `/static/`.
- **Stylesheets and scripts.** The hand-written sources (`frontend/*.css`, `web/static/js/`) build no static address today. The same test fails if one gains `/static/` or `url(`, so that whoever adds one decides how it is versioned. Vendored and compiled files are not checked.
- **Serving is unchanged.** The `StaticFiles` mount ignores the query string; the plain address still answers. No header changes.
- **Tests.** The `app_factory` fixture passes a `version` through, so a test can run `0.3.0`, `0.3.1` or a development version on the same data. A browser test opens Reporting on a year and reads the drawn bars from Chart.js (`Chart.getChart(canvas)`, the bar elements' heights) after `data-chart-ready`, not from `data-chart`. `charts.js` already draws without animation, so no wait on timing is needed.

## Consequences

- Each new version gives each file a new address. A build with no version reports `0.0.0`, so two such builds share addresses (out of scope in the PRD).
- A new static reference must use `static_url`.
- Vendored files get the app's version, so they are fetched again after every upgrade even when unchanged.

## Alternatives Considered

- **Content hash in the query or file name:** out of scope in the PRD, and needs a build step or a manifest.
- **`Cache-Control` on static files:** out of scope, and would not help copies already saved.
- **Keep the global and patch it in tests:** acceptance tests may not monkeypatch internals, and one module-wide value cannot serve two apps.
- **A `SPEND_TRACKER_VERSION` setting:** a user-facing knob nobody needs.
