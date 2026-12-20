# Build Record — T010: Monthly dashboard

Task: T010
Run: RUN-2026-12-21-T010-BUILD
Date: 2026-12-21

## Summary

Built the monthly dashboard from the plan's six slices. `GET /dashboard` shows one calendar month, by default the latest with data. It has the total spend card, change against the previous month and the 12-month average, a Transactions count card, spend by category (doughnut and table), top merchants, 12 months of stacked bars and a transactions card with its own search and category filter.

- **Domain.** `domain/months.py` gains `clamp_month`, `months_between` and `short_month_name`. `services/transactions._resolve_month` now calls `clamp_month`, with the same behaviour. The new `domain/reports.py` holds `divide_rounded`, `percent_tenths`, `average_window`, `top_series` and `clamp_positive`. `domain/thresholds.py` gets the six new constants.
- **Data.** `db/repositories/reports.py` has `spend_by_month_and_category`, `top_merchants` and `month_counts`. They share one `CASE` for the spend rule and use `date >= first AND date < after` range predicates. `services/reports.py` has `monthly_dashboard` and the frozen dataclasses. It makes one 13-month aggregate query that feeds the previous month, the average, the category table and the bars. It reads the transactions card rows through the existing `list_page` and `count_and_spend`. It does not commit.
- **Web.**
  - The `percent` filter is added.
  - `web/charts.py` builds the chart JSON with server-formatted tooltips.
  - `web/routes/dashboard.py` returns the full page, or only `_transactions.html` when `HX-Request` is true and `HX-Target` is `dashboard-transactions`.
  - New templates are `dashboard/index.html`, `_empty.html`, `_transactions.html` and `macros/stat_card.html`. The testid contract is `total`, `category-row` with `category-name` and `category-spend`, `merchant-row` with `merchant-name` and `merchant-spend`, and `dashboard-tx-row`.
  - Every item is in the DOM once. Phone differences are CSS only.
  - The M2 slots (review callout, Budgets stat, top-3 recommendations) are template comments and do not render.
- **JS.**
  - `static/js/charts.js` is new and draws the doughnut and the stacked bars with the vendored Chart.js. It outlines the selected month, reads colours from the CSS variables, redraws on a colour-scheme change and sets `data-chart-ready`.
  - `app.js` gains `data-percent` widths (set through the DOM, so CSP-safe) and the `data-expand-toggle` buttons with `aria-expanded`.
  - `base.html` gains `{% block scripts %}`.
- **Driver and screens.** `Site.dashboard()` is implemented. `dashboard` and `dashboard-phone` move to `DELIVERED`. The screen test waits for `data-chart-ready`.

## Files Changed

Source:
- `src/spend_tracker/domain/months.py`, `domain/thresholds.py`, `domain/reports.py` (new)
- `src/spend_tracker/db/repositories/reports.py` (new)
- `src/spend_tracker/services/reports.py` (new), `services/transactions.py` (uses `clamp_month`)
- `src/spend_tracker/web/formatting.py`, `web/templating.py`, `web/charts.py` (new), `web/routes/dashboard.py`
- `src/spend_tracker/web/templates/base.html`, `dashboard/index.html`, `dashboard/_empty.html` (new), `dashboard/_transactions.html` (new), `macros/stat_card.html` (new)
- `src/spend_tracker/web/static/js/app.js`, `static/js/charts.js` (new)

Tests and backlog:
- Unit: `tests/unit/test_months.py` (extended), `test_reports_domain.py` (new), `test_reports_service.py` (new), `test_charts_data.py` (new), `test_web_formatting.py` (extended)
- Integration: `tests/integration/test_dashboard_routes.py`, `test_dashboard_browser.py` and `test_dashboard_performance.py` (all new)
- Support: `tests/support/site.py` (`Site.dashboard`), `tests/support/rows.py` (new: bulk ORM row insert for integration tests only)
- Screens: `tests/screens/test_screens.py`
- Acceptance: `tests/acceptance/test_f01_login.py`, `test_f02_import.py` and `test_f06_dashboard.py` (skip decorator removed; see below)
- `factory/backlog/acceptance.toml` (AT-003, AT-019 and AT-044 set to `enabled = true`)

## Validation Evidence

Run from the project root:

| Command | Result | Counts |
|---|---|---|
| `factory/validate lint` (inside `all`) | PASS | ruff, ruff format, import-linter 4 kept and 0 broken, bandit, repo hygiene clean |
| `factory/validate typecheck` (inside `all`) | PASS | mypy strict, 165 source files, no issues |
| `factory/validate build` (inside `all`) | PASS | CSS and 2 vendored files built |
| `factory/validate test` (inside `all`) | PASS | 1062 passed, 42 skipped (pending acceptance tests of later tasks, Docker and F10) |
| `factory/validate screens` (inside `all`) | PASS | 14 passed, 5 skipped (review and insights screens are pending) |
| `factory/validate all` | PASS | 5/5 passed |

Fixes during validation:
- The first two `all` runs failed `lint` only, on four docstrings of 101 or 102 characters and two ambiguous `×` literals in a test (now `\u00d7`). The third run passed all five checks.
- There was one validate-fix round. The limit is three.

Screen checks: I read `factory/screens/dashboard.png` and `dashboard-phone.png` beside the mockups, and `dashboard-empty.png` stays delivered.
- Layout, card order, chips, doughnut, bars with the outlined selected month, merchant bars, transactions card and footer all follow the mockup.
- The phone order is picker, total with the two change figures under a divider, category (top 5 and "Show all N categories"), spend over time, merchants (top 5 and "Show top N") and transactions (4 rows, search only).
- Known differences from the mockup:
  - The review callout and the Budgets column are absent by design (M2).
  - The legend shows full category names where the mockup shortens them (for example "Eating Out").
  - The screen's data is a smaller fictional set than the mockup's 142 transactions.

## Acceptance Tests Enabled

| ID | Test | Result |
|---|---|---|
| AT-003 | `tests/acceptance/test_f01_login.py::test_f01_gbp_amounts_are_shown_with_pound_sign` | passes |
| AT-019 | `tests/acceptance/test_f02_import.py::test_f02_layout_a_example` | passes (the import preview was not the cause of any failure) |
| AT-044 | `tests/acceptance/test_f06_dashboard.py::test_f06_january_2024_totals_by_calendar_month` | passes |

`enabled = true` is set for all three in `factory/backlog/acceptance.toml`.

Only the `@pytest.mark.skip` line was deleted from each test; no assertion, input or expected text was touched. Removing the decorator left `import pytest` unused in `test_f02_import.py` and `test_f06_dashboard.py`, which fails `ruff` F401, so those two import lines were removed. The now-unused `PENDING*` string constants were left alone, as `test_f01_login.py` already keeps its other unused ones.

## Assumptions and Follow-ups

Assumptions:
- Series ranking for Spend over time uses the 12-month sum of the clamped monthly values. "All other categories" is always the sixth series, even when it is all zeros (recorded as a Build decision).
- The legend shows full category names. The mockup shortens them, but a name rule could collide on user-defined categories.
- The percent chip is hidden when the baseline is ≤ 0 or the change is 0 (plan decision 3). A change of exactly 0 shows `$0.00` with no sign.
- The category `<select>` is hidden on phones, as in `dashboard-phone.png`. A `category` already in the URL is still sent with the form.
- The select does not use `data-autosubmit`. HTMX handles its change, and the no-JS path is the visually hidden Search button.
- The screen test seeds a busier November on top of `seed_design_dataset()` (`BUSY_NOVEMBER` in `tests/screens/test_screens.py`), taught through real edits, so the charts have something to show.
- `tests/support/rows.py` inserts ORM rows for integration tests (route, browser, performance) only. Acceptance tests do not use it.
- The performance test passes with margin on this machine (20,000 rows, warm `GET /dashboard`, budget 1 s).

Follow-ups:
- The M2 task fills the three slots marked with `{# M2: ... #}` comments in `dashboard/index.html`.

CI changes: none.

## Standards Additions

- `data-testid` values on the dashboard: `total`, `category-row`, `category-name`, `category-spend`, `merchant-row`, `merchant-name`, `merchant-spend`, `dashboard-tx-row` (deliberately not `tx-row`), `change-chip`, `dashboard-tx-count`.
- JS hooks: `[data-chart]` (JSON) and `[data-chart-ready]`, `[data-percent]`, `[data-expandable]`, `[data-expand-toggle]`, `[data-expand-label]`, with `data-more` and `data-less` on the toggle.
- A `percent` Jinja filter (`247` → `24.7%`, with a real minus sign when negative).
- A `{% block scripts %}` in `base.html` for page-specific `<script src defer>` tags.
- Fragment convention: the dashboard transactions card is swapped when `HX-Target: dashboard-transactions`.
- Test helper `tests/support/rows.py: insert_rows` for bulk rows in integration tests.
