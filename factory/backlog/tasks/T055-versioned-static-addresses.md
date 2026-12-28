# T055 — Static file addresses carry the running version
Epic: E20
Milestone: M9
Depends on: None
Size: M
Priority: 100
Acceptance tests: AT-187, AT-188, AT-189, AT-190, AT-191

## Summary

Every stylesheet, script and icon address ends `?v=<version>`, so an upgrade can't leave a browser using the previous version's files (PRD 007 change 1; ADR-015).

## Scope

In scope: the `static_url` helper and the context processor in `web/templating.py`; the keyword-only `version` argument of `create_app` and `app.state.version`; `base.html`, `dashboard/index.html` and `reporting/index.html`; the `app_factory` fixture in `tests/conftest.py`; a unit test over templates and hand-written sources; `CHANGELOG.md`.

Out of scope: `Cache-Control` or any other header, hashed file names, a version setting or environment variable, changing how files are served, any visible change.

## Acceptance Criteria

- `create_app(..., version=None)` sets `app.state.version` to the argument or `get_version()`; `cli.py` passes nothing. The footer, Settings and the addresses all read it; the `app_version` Jinja global is gone.
- `static_url(path)` returns `/static/<path>?v=<version>` with the version encoded by `urllib.parse.quote(version, safe="")`, and works in pages and in fragments rendered with a `request`.
- No file under `web/templates/` contains `/static/`, and no hand-written source (`frontend/*.css`, `web/static/js/`) contains `/static/` or `url(`; a unit test fails otherwise. Vendored and compiled files are not checked.
- The `app_factory` fixture accepts `version=` and passes it to `create_app`; without it the app runs as `get_version()`.
- The address without the parameter still answers 200; response headers and the Content-Security-Policy are unchanged.
- AT-187 to AT-191 are enabled (only the skip decorators deleted) and pass; every earlier acceptance test passes unedited.

## Notes

AT-191 passes against today's charts: it guards against a chart that draws no bars.
