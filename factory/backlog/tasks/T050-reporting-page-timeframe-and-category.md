# T050 — Reporting page with timeframe, comparison and category
Epic: E18
Milestone: M8
Depends on: T049
Size: L
Priority: 90
Acceptance tests: AT-158, AT-159, AT-160, AT-161, AT-162, AT-163, AT-164, AT-165

## Summary

`/reporting` shows the total spend for any timeframe, its change from the previous one, narrowed to one category, and is in the menu (PRD 006 New Features 1 and 3; ADR-014).

## Scope

In scope: the route (login required, reads only), `services/reporting.py`, `comparison_period` in `domain/periods.py`, the `VISIBLE` aggregate queries it needs (added to the hidden equivalence test), the timeframe macro, the category picker, the total and comparison, empty states, the navigation item with its icon and carried month, `CHANGELOG.md` and README.

Out of scope: the chart (T051), the reports (T052, T053), the Dashboard link (T051).

Design: no mockup for this page; follow design standard section 8 and the existing components (factory/design/screens/transactions.png for the picker, factory/design/screens/dashboard.png for the total card).

## Acceptance Criteria

- The page follows ADR-013's address, fallback, arrow and range rules; `category=<id>` is kept by every picker link, arrow and form; an unknown category means All categories. It opens on the latest month with data.
- The comparison follows ADR-014 (previous week, month or year; same number of days before a custom range; none for all time or before the first data) and the intake's percentage rules.
- Page contract (read by `tests/support/site.py`): test ids `month-label`, `month-prev`, `month-next` (as the macro has them); `report-total` holds only the amount; `report-change` reads like `up $210.00 (60%) from October 2026 ($350.00)` (the words `up` or `down` are visible text; the previous timeframe and its amount are included; no percentage when the previous spend is not above 0) and is absent when there is nothing to compare; `report-no-comparison` reads `No earlier data to compare`; `report-empty` reads `No spending in this timeframe`.
- The category picker is `<select name="category" data-testid="category-filter" data-autosubmit>` in `<form method="get" action="/reporting" id="category-form">`, with the current timeframe as hidden inputs, and works without JavaScript.
- The custom range form has action `/reporting` and is the only one with `shown_from`.
- With no transactions the empty state's button reads `Import statements` and links to `/import`.
- Reporting is in the menu between Review and Insights; a chosen month is carried to and from it, no other timeframe or category is.
- AT-158 to AT-165 are enabled (skip decorator deleted only) and pass.
- The screen follows design standard section 8 at desktop and phone width, in light and dark; eight menu items fit the sidebar, icon sidebar and phone drawer.
