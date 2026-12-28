# Architecture Review — Increment 7

Date: 2026-12-28

## Summary

The architecture holds. There is no migration, no new dependency, no new route and no layer change. Two decisions are new:

- **Static addresses** (ADR-015): one template helper, `static_url(path)`, adds `?v=<version>`. The version moves from a module-wide Jinja global to `app.state.version`, which `create_app` can be given (keyword-only `version`), so tests can run the app as any version. The chart test reads the drawn bar heights from Chart.js.
- **Regular spending** (ADR-016): "What changed" is filtered to merchants with purchases in 3 or more months of a 12-month window, before the five-per-side limit. One new grouped, visible-only query. "Nothing to compare" is still judged on all merchants.

## ADR Changes

- New: `factory/adr/ADR-015-versioned-static-addresses.md`.
- New: `factory/adr/ADR-016-regular-spending-changes.md`.
- Amended: `factory/adr/ADR-014-reporting-and-category-increases.md` (its "What changed" sentence is replaced by ADR-016; the rest stands).
- Superseded: none.

## Contract Impact

- `tests/acceptance/test_f12_reporting_reports.py` — `risen`: superseded by the PRD
- `tests/acceptance/test_f12_reporting_reports.py` — `fallen`: superseded by the PRD
- `tests/acceptance/test_f12_reporting_reports.py` — `new`: superseded by the PRD
- `tests/acceptance/test_f12_reporting_reports.py` — `What changed`: superseded by the PRD
- `tests/acceptance/test_f07_insights_increase.py` — `new`: design keeps it working — this is `IncreaseMerchant.new` on Insights, which ADR-016 does not touch
- `tests/acceptance/test_f10_releases.py` — `get_version`: design keeps it working — `get_version()` is unchanged and remains the default of `create_app`'s new `version` argument, so the footer and Settings show the same value

Only AT-177 and AT-178 are superseded in `test_f12_reporting_reports.py`; its other tests use none of these names. No active acceptance test uses `create_app`, `app_version`, `movers`, `is_new` or a literal `/static/` address.

## Stack Changes

None

## Standards Changes

- `factory/standards/coding-standard.md`: `create_app` signature with `version`; static addresses only through `static_url`.
- `factory/standards/testing-standard.md`: run the app as a version with `app_factory(version=...)`, never by patching.
- `factory/standards/design-standard.md`: the panel's new name; test id `mover-new` removed and `mover-none` added.
- `AGENTS.md`: one convention line for `static_url`.
