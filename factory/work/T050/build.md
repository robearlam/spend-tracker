# Build Record — T050: Reporting page with timeframe, comparison and category

Task: T050
Run: RUN-2026-12-28-T050-BUILD
Date: 2026-12-28

## Summary

Added `GET /reporting`: total spend for a week, month, year, all time or custom range, its change
from the previous timeframe, a category picker, the empty states and the menu item. It reuses the
T049 timeframe resolver and picker unchanged. All four slices of the plan are done. No migration and
no new dependency.

Commit: `3f20d8a` (code, tests, docs and decision log).

Assumptions and follow-ups:

- A single row reads `1 purchase or refund` (decision logged).
- The `else` branch after `report-empty` in `reporting/index.html` is left for T051 to T053.
- The screenshots use the design history, whose latest month nets to a refund (`−$3.01`, down
  102%). That is the seeded data, not a formatting fault.
- Not checked by eye: dark mode, the tablet icon sidebar, the phone drawer, the custom range view
  and the colour dot with a category chosen. The screenshots cover 1440 px and 390 px, light, All
  categories only.

### Standards Additions

- Route `/reporting` (`web/routes/reporting.py`), service `services/reporting.py`, template
  `templates/reporting/index.html`.
- Test ids `report-total`, `report-change`, `report-no-comparison`, `report-empty`,
  `category-filter`; form id `category-form`.
- Jinja filter `whole_percent`; test helper `tests/support/html.py: current_links`.

## Files Changed

New:

- `src/spend_tracker/services/reporting.py`
- `src/spend_tracker/web/routes/reporting.py`
- `src/spend_tracker/web/templates/reporting/index.html`
- `tests/unit/test_reporting_service.py`
- `tests/integration/test_reporting_routes.py`

Changed:

- `src/spend_tracker/domain/periods.py` (`comparison_period`), `domain/reports.py` (`whole_percent`)
- `src/spend_tracker/db/repositories/reports.py` (`spend_and_count`)
- `src/spend_tracker/web/formatting.py`, `web/templating.py`, `app.py`
- `src/spend_tracker/web/templates/macros/nav.html`, `macros/icons.html`
- `README.md`, `CHANGELOG.md`
- `tests/unit/test_periods.py`, `tests/unit/test_reports_domain.py`
- `tests/integration/test_hidden_equivalence.py`, `tests/integration/test_cache_headers.py`
- `tests/screens/test_screens.py` (`reporting`, `reporting-phone`), `tests/support/html.py`
- `tests/acceptance/test_f12_reporting.py` (the eight skip decorators removed, and the then unused
  `import pytest`, which lint refuses; no assertion changed)
- `factory/backlog/acceptance.toml`, `factory/decisions.md`

`tests/integration/test_auth_gate.py` was not changed: it walks every route and lists no pages.

## Validation Evidence

`factory/validate all`, round 1: FAIL (3/5). `lint` failed on formatting in three files and
`typecheck` on one variable name clash in `test_hidden_equivalence.py`; `build`, `test` (2917
passed, 37 skipped) and `screens` (21 passed) passed. Fixed with `uv run ruff format src tests` and
a rename.

`factory/validate all`, round 2: PASS (5/5).

| Check | Result |
|---|---|
| lint | PASS (4 import contracts kept, repository hygiene clean) |
| typecheck | PASS (no issues in 288 source files) |
| build | PASS |
| test | PASS: 2917 passed, 37 skipped, 1 warning |
| screens | PASS: 21 passed, 1 warning |

`factory/screens/reporting.png` and `reporting-phone.png` were read. There is no mockup for this
page; the header, picker and card match the existing components in
`factory/design/screens/transactions.png`.

## Acceptance Tests Enabled

All in `tests/acceptance/test_f12_reporting.py`, set `enabled = true` and passing:

- AT-158: a month is compared with the month before
- AT-159: a year with no earlier data says so
- AT-160: a week and a custom range are compared with the days before
- AT-161: a backwards range is refused
- AT-162: Reporting is in the menu and opens on the chosen month
- AT-163: a category narrows the total and stays when the timeframe changes
- AT-164: spend leaves out repayments and hidden rows and subtracts refunds
- AT-165: empty states
