# Build Record — T055: Static file addresses carry the running version

Task: T055
Run: RUN-2026-12-28-T055-BUILD
Date: 2026-12-28

## Summary

Every stylesheet, script and icon address now ends `?v=<running version>`, URL-encoded (ADR-015).
`create_app` takes a keyword-only `version`, stored in `app.state.version` (default
`get_version()`). The `app_version` Jinja global is replaced by a context processor, and a new
`static_url` global builds all the addresses. `cli.py`, `frontend/app.css` and response headers
are unchanged. No visible change. All five plan slices are done.

Carry-forward from Plan: the CSS check skips Tailwind `@source` lines, as planned.

Assumptions and follow-ups: none. No standards additions (the coding standard already describes
`static_url`), no new dependencies and no CI changes.

## Files Changed

- `src/spend_tracker/app.py`: `version` argument and `app.state.version`.
- `src/spend_tracker/web/templating.py`: `_version_context` processor and `static_url`.
- `src/spend_tracker/web/templates/base.html`, `dashboard/index.html`, `reporting/index.html`:
  addresses built with `static_url`.
- `tests/conftest.py`: `app_factory` accepts `version=`.
- `tests/unit/test_static_addresses.py` (new): no literal `/static/` in templates or hand-written
  sources; `static_url` encoding.
- `tests/integration/test_static_versions.py` (new): per-app version, footer, versioned and plain
  addresses served alike.
- `tests/acceptance/test_f13_static_versions.py`: the five `skip` decorators deleted.
- `factory/backlog/acceptance.toml`: AT-187 to AT-191 enabled.
- `CHANGELOG.md`: Unreleased, new Fixed entry.

## Validation Evidence

`factory/validate all`, first run: FAIL (4/5). `lint` failed on `ruff format --check` for
`web/templating.py` (one wrapped call); typecheck, build, test (3097 passed, 16 skipped) and
screens (21 passed) passed. The line was reformatted.

`factory/validate all`, second run, on the committed code: PASS (5/5).

| Check | Result |
|---|---|
| lint | PASS (ruff, format, lint-imports 4 kept 0 broken, bandit, repo hygiene, shellcheck) |
| typecheck | PASS (mypy, 298 source files) |
| build | PASS |
| test | PASS: 3097 passed, 16 skipped |
| screens | PASS: 21 passed |

The skips shown in the output include the installer tests in `test_f11_proxmox_update.py`, which
need Docker and were not run here.

`uv run pytest tests/acceptance/test_f13_static_versions.py tests/unit/test_static_addresses.py
tests/integration/test_static_versions.py -v`: 12 passed, 0 skipped, including the browser test
AT-191.

## Acceptance Tests Enabled

All in `tests/acceptance/test_f13_static_versions.py`, passing, with `enabled = true`:

- AT-187 `test_f13_every_address_carries_the_version_and_answers`
- AT-188 `test_f13_a_new_version_changes_every_address`
- AT-189 `test_f13_a_development_version_is_url_encoded`
- AT-190 `test_f13_no_page_has_an_address_without_the_version`
- AT-191 `test_f13_the_year_chart_draws_its_bars`
