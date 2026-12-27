# Architecture Review — Increment 6

Date: 2026-12-28

## Summary <!-- required -->

The architecture holds: same layers, stack and data model, with no migration and no new dependency. One thing was not covered by earlier decisions, the Reporting page with its comparisons, chart buckets and merchant breakdowns, plus the merchants behind a category increase (ADR-014).

- The Transactions page's timeframe code is shared, not copied: the resolver moves to `services/timeframes.py` and the picker to `macros/timeframe_picker.html`, with no change in behaviour (ADR-013 amendment).
- One read-only route, `GET /reporting`, a new `services/reporting.py`, a pure `domain/report_buckets.py`, `comparison_period` in `domain/periods.py`, and `VISIBLE` aggregate queries in `repositories/reports.py`.
- A top merchant's transactions load only when it is opened (HTMX fragment, or the same address as a full page), addressed by rank so that no merchant name reaches the access log.
- The Dashboard loses the chart and `SPEND_OVER_TIME_MONTHS`; its 12-month read for the average stays.
- The category-increase recommendation gains an optional `increase` view, shown on Insights only.

Points for Decomposition:

- Move the shared timeframe code first, as its own refactor with `test_f06_timeframes.py` and the transactions tests unchanged.
- The driver `tests/support/site.py` will need new methods for Reporting; its existing `custom_range` keeps looking for the `/transactions` form. Test ids are in design standard section 8.
- Tests to move or update, as the PRD allows: `test_reports_service.py`, `test_charts_data.py`, `test_dashboard_browser.py`, `test_dashboard_routes.py`, `test_screens.py`.
- The new queries join the hidden equivalence test (ADR-011). Add a performance test: All time, 20,000 transactions, under 1 second.
- `CHANGELOG.md` and README updates belong in the work.

## ADR Changes <!-- required -->

- New: `ADR-014-reporting-and-category-increases.md`.
- Amended: ADR-013 (timeframes shared with Reporting; navigation month), ADR-011 (new visible-only queries).
- Superseded: none.

## Contract Impact <!-- required -->

No acceptance test file has an inline stand-in or subclass. Only AT-157 (`test_f06_dashboard_caption.py`) is superseded.

- `tests/acceptance/test_f06_dashboard_caption.py` — `/dashboard`: superseded by the PRD
- `tests/acceptance/test_f06_dashboard_caption.py` — `over-time-heading`: superseded by the PRD
- `tests/acceptance/test_f01_favicon.py` — `/dashboard`: design keeps it working — only the panel goes; the page head is unchanged
- `tests/acceptance/test_f01_login.py` — `/dashboard`: design keeps it working — route, redirects and totals unchanged
- `tests/acceptance/test_f10_releases.py` — `/dashboard`: design keeps it working — the version footer is unchanged
- `tests/acceptance/test_f11_proxmox_install.py` — `/dashboard`: design keeps it working — the login redirect is unchanged
- `tests/acceptance/test_f01_login.py` — `/transactions`: design keeps it working — the timeframe code only moves; the page behaves as before
- `tests/acceptance/test_f06_hidden_view.py` — `/transactions`: design keeps it working — same page and `Show hidden` link
- `tests/acceptance/test_f06_hidden_not_counted.py` — `/transactions`: design keeps it working — the edit route is untouched
- `tests/acceptance/test_f06_timeframes.py` — `/transactions`: design keeps it working — the shared macro keeps the test ids, link texts and the range form's action
- `tests/acceptance/test_f08_bulk_changes.py` — `/transactions`: design keeps it working — list and bulk routes unchanged
- `tests/acceptance/test_f08_row_delete.py` — `/transactions`: design keeps it working — list and delete routes unchanged
- `tests/acceptance/test_f07_insights.py` — `insights`: design keeps it working — titles, savings, ranking and linked transactions are unchanged; the added text avoids the snippets the driver searches for
- `tests/acceptance/test_f06_hidden_not_counted.py` — `insights`: design keeps it working — the new view reads visible rows only and only adds to a category increase

## Stack Changes <!-- required -->

None.

## Standards Changes <!-- required -->

- `factory/standards/design-standard.md`: new section 8 (navigation item, Dashboard link, Reporting layout, bar labels, test ids, the Insights category increase).
