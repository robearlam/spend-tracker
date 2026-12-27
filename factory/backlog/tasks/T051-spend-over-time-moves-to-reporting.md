# T051 — Move Spend over time to Reporting
Epic: E18
Milestone: M8
Depends on: T050
Size: L
Priority: 80
Acceptance tests: AT-166, AT-167, AT-168, AT-169, AT-170, AT-171, AT-172, AT-173

## Summary

"Spend over time" follows the Reporting page's timeframe and category, and leaves the Dashboard, which links to Reporting instead (PRD 006 New Features 2 and 3; ADR-014).

## Scope

In scope: `domain/report_buckets.py`; the bar query and series ranking; bar data in `web/charts.py`; bar presses, narrow-screen labels and merchant series in `charts.js`; the Dashboard panel, `over_time` and `SPEND_OVER_TIME_MONTHS` removed; `See more in Reporting`; moving or updating the tests the PRD names (`test_reports_service.py`, `test_charts_data.py`, `test_dashboard_browser.py`, `test_dashboard_routes.py`, `test_screens.py`); `CHANGELOG.md`.

AT-157 is superseded by AT-173: delete `tests/acceptance/test_f06_dashboard_caption.py`, which holds only that test.

Out of scope: the breakdown and merchant reports; other Dashboard changes.

Design: factory/design/screens/dashboard.png (without the "Spend over time" panel); Reporting has no mockup, see design standard section 8.

## Acceptance Criteria

- Buckets, series (top five and `All other categories` or `All other merchants`, negatives as zero per bar), colours, bar labels and links follow ADR-014 and design standard section 8.
- Page contract: the panel is `<section aria-labelledby="over-time-heading">`; the chart sits in a `[data-chart]` element with a `canvas`; the screen reader table is `<table data-testid="over-time-table" aria-labelledby="over-time-heading">`, a header row (first cell, then one per series, in legend order) and one row per bar whose first cell holds the label and, when the bar has one, the link; other cells hold the amounts, zero included. No `Spend by month and category` caption.
- Pressing a month or year bar anywhere in its column opens it, keeping the category; day bars and buckets outside the data do nothing.
- The Dashboard's totals and averages are unchanged; `See more in Reporting` (that exact text) links to `/reporting?month=<shown month>`.
- AT-166 to AT-173 are enabled and pass; no CSP errors.
- The Dashboard matches its mockup's layout, components and states at desktop and phone width, apart from the removed panel.
