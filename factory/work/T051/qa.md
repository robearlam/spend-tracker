# QA Review — T051: Move Spend over time to Reporting

Task: T051
Run: RUN-2026-12-28-T051-QA
Date: 2026-12-28
Reviewed: 3d3af7e..HEAD (5776035)

## Verdict

Pass With Minor Issues

No blocking issue. `factory/validate all` was rerun for this review and passed 5/5 (test: 2981 passed, 25 skipped; screens: 21 passed), matching the build record. All eight T051 acceptance tests have no skip decorator.

## Acceptance Criteria Review

Numbering follows the plan, which covers every criterion in the task file.

| # | Criterion | Result | Evidence |
|---|---|---|---|
| 1 | Bar unit per timeframe, limits of 31 days and 24 months | Met | `bar_unit`; `test_report_buckets.py`; AT-166, AT-167, AT-171 |
| 2 | Bars cut to the timeframe; outer yearly bars of a custom range dropped | Met | `buckets`; unit tests for cut ends and the yearly trim |
| 3 | Labels | Met | `bar_labels`; unit tests |
| 4 | Links on month and year bars that overlap the data, keeping the category | Met | `_bar_link`; service and route tests, AT-168, AT-171 |
| 5 | Top five by net spend, the rest as "All other", only when non-zero | Met | `rank_keys`, `_series_values`; service tests, AT-170 |
| 6 | Negatives count as 0 per key and bar; no repayments or hidden rows | Met | Clamped before others are summed; query filters on type and `VISIBLE`; hidden equivalence test |
| 7 | Colours | Met | Service tests for category colours, merchant rank and index 13 |
| 8 | Panel and table contract, no caption | Met | Template read; AT-173 and the route test of header order |
| 9 | Panel shown in a timeframe with no spending | Met | `test_an_empty_timeframe_still_has_the_chart_with_no_legend`, AT-171 |
| 10 | Pressing a linked column opens it, others do nothing; no outline; no console errors | Met when the chart has a series; not met when it has none (issue 1) | AT-169; browser tests for day and month columns |
| 11 | Dashboard panel gone, figures unchanged, link added | Met | AT-172; the read still covers `AVERAGE_MONTHS` before the month; route test of the link |
| 12 | Dashboard matches its mockups apart from the panel and link | Met | `dashboard` and `dashboard-phone` read beside the mockups |

**Screens.** Card order, grid, doughnut, category table and merchant bars match. The new link fits beside the heading at both widths. The other differences (seed data, review callout, Reporting in the menu, Recommendations card) come from outside this diff. That includes "See all recommendations" running to the card edge on the phone, in markup this task did not touch. `reporting` and `reporting-phone` have no mockup; the panel follows design standard section 8 and the phone labels do not overlap.

**Not checked by eye:** the Reporting chart with several series, month or year bars, a long legend, dark mode, tablet width, and the table while focused. The screens render only a light month view with one series. These rest on the tests and on reading the code.

**Design and contract.** The code follows the plan and ADR-014, and the import contracts pass. No CI, dependency or migration file changed. In the earlier acceptance tests only skip decorators and one unused import were removed. `test_f06_dashboard_caption.py` was deleted as the task file requires (AT-173 supersedes AT-157). No test defines a stand-in of an internal interface. Merchant names stay out of addresses, and the chart JSON goes through `tojson`.

## Correctness Pass Findings

1. **A chart with no series ignores presses (`charts.js:62`) — confirmed; issue 1, non-blocking.** With `series == []` there are no datasets. The vendored Chart.js `index` mode finds the nearest element among visible datasets and returns an empty list when there is none, so `columnLink` returns null and `cursor-pointer` is never set. The bars still have links (`_bar_link` does not depend on spend). Confirmed by reading the code, including the vendored library; **not reproduced in a browser**, because this stage can run only the existing suite, and no test presses such a chart. It does fall short of criterion 10 and the task's "anywhere in its column" wording.
2. **Narrow-screen month labels drop the year (`report_buckets.py:173`) — the behaviour is real and intended; spec question, issue 3.** The plan records month initials for narrow screens. No change for this task; resolution added to the decision log.

## Issues

Blocking: none.

Non-blocking:

1. **Medium — Linked columns cannot be pressed when the chart has no series.** `src/spend_tracker/web/static/js/charts.js:62`. Scenario: `/reporting?year=2026&category=<a category with no spend that year>`, or a long custom range with no spending; press a month column and nothing happens. The same column works when any other bar has spend. Does not block: it needs a timeframe with nothing drawn, so there is no visible bar to press, the month it would open has no spend either, and the picker and arrows still reach it.
2. **Low — The Reporting screenshots barely exercise the chart.** `tests/screens/test_screens.py`. The seeded month has one grey bar, so stacking, colours and a multi-entry legend are never seen. Does not block: the data behind them is tested.
3. **Low (spec question) — Repeated month initials with no year on narrow screens.** `src/spend_tracker/domain/report_buckets.py:173`. All time or a custom range of 13 to 24 months shows initials that recur. Design standard section 8 asks for the year when bars span more than one; the T051 plan chose initials for the short labels ADR-014 asks for. Custom day bars that cross a month likewise show the day number alone. Does not block: a recorded decision; the tooltip title and the table carry the full label.

## Test Coverage Review

- Criteria 1 to 9 and 11 have tests that would fail without the change.
- Criterion 10 is tested in a browser for month and day columns. No test presses a year column or a chart with no series (issue 1).
- The Dashboard's three over-time unit tests were removed with the code. Top five and clamping are now in `test_reporting_service.py`, and bar counts in `test_report_buckets.py` and the acceptance tests.
- Criterion 12 rests on the screenshots.

## Follow-ups

One candidate task, which could join T052 or T053:

- Take the pressed column from the x scale instead of the dataset elements, with a browser test on a year with no spend in the chosen category.
- Seed the Reporting screens with several categories over several months.
- If wanted, mark the year on narrow month labels (for example at each January).
