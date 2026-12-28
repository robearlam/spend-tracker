# QA Review — T051: Move Spend over time to Reporting

Task: T051
Run: RUN-2026-12-28-T051-QA-2
Date: 2026-12-28
Reviewed: 3d3af7e..HEAD (37d839d)

## Verdict

Pass With Minor Issues

No blocking issue. This is a full re-review after the CI failure and its fix, commit 37d839d. `factory/validate all` was rerun for this review and passed 5/5 (test: 2986 passed, 25 skipped; screens: 21 passed), matching the build record.

**Not run: the Proxmox installer tests** (and the other Docker tests), which need Docker and the network. They are the tests that failed in CI, so only the next CI run can show that the fix works. No T051 acceptance criterion depends on them.

## Acceptance Criteria Review

Numbering follows the plan, which covers every criterion in the task file.

| # | Criterion | Result | Evidence |
|---|---|---|---|
| 1 | Bar unit per timeframe, limits of 31 days and 24 months | Met | `bar_unit`; `test_report_buckets.py`; AT-166, AT-167, AT-171 |
| 2 | Bars cut to the timeframe; outer yearly bars of a custom range dropped | Met | `buckets`; unit tests for cut ends and the yearly trim |
| 3 | Labels | Met | `bar_labels`; unit tests |
| 4 | Links on month and year bars that overlap the data, keeping the category | Met | `_bar_link`; service and route tests, AT-168, AT-171 |
| 5 | Top five by net spend, the rest as "All other", only when non-zero | Met | `rank_keys`, `_series_values`; service tests, AT-170 |
| 6 | Negatives count as 0 per key and bar; no repayments or hidden rows | Met | Clamped before the others are summed; the query filters on type and `VISIBLE`; hidden equivalence test |
| 7 | Colours | Met | Service tests for category colours, merchant rank and index 13 |
| 8 | Panel and table contract, no caption | Met | Template read; AT-173 and the route test of header order |
| 9 | Panel shown in a timeframe with no spending | Met | `test_an_empty_timeframe_still_has_the_chart_with_no_legend`, AT-171 |
| 10 | Pressing a linked column opens it, others do nothing; no outline; no console errors | Met when the chart has a series; not met when it has none (issue 1) | AT-169; browser tests for day and month columns |
| 11 | Dashboard panel gone, figures unchanged, link added | Met | AT-172; the read still covers `AVERAGE_MONTHS` before the month; route test of the link |
| 12 | Dashboard matches its mockups apart from the panel and link | Met | `dashboard` and `dashboard-phone` read beside the mockups |

**Screens.** Card order, grid, doughnut, category table and merchant list match the mockups, and the new link fits beside its heading at both widths. The other differences (seed data, review callout, Reporting in the menu, Recommendations card) come from markup this task did not change. `reporting` and `reporting-phone` have no mockup; the panel follows design standard section 8 and the phone labels do not overlap.

**Not checked by eye:** the Reporting chart with several series, month or year bars, a long legend, dark mode, tablet width, and the table while focused. The screens render only a light month view with one series.

**Contract.** No CI, dependency, migration or installer script file changed. In the earlier acceptance tests only skip decorators and one unused import were removed. `test_f06_dashboard_caption.py` was deleted as the task file requires. No acceptance test defines a stand-in of an internal interface.

**The CI fix (37d839d).**

- The cause fits the log for two failures: `curl` got a 503 fetching `install.func`. For the third (rollback), the log shows only that the shared functions were not loaded. A failed fetch on line 4 of `ct/spend-tracker.sh` explains that, but it is an inference, as the build record says.
- The change covers both fetches: `install.func` directly, and line 4 through the shim, whose `https://*` case matches that address.
- It does not weaken the tests. No assertion changed, the shipped scripts still run unmodified, and a 404 still fails at once. The local release server and health checks get no retries, so the download-fails case behaves as before.
- The five new tests check which requests get the options and that real `curl` recovers from one 503. They use a loopback server only.

## Correctness Pass Findings

1. **A chart with no series ignores presses (`charts.js:62`) — confirmed; issue 1, non-blocking.** The vendored Chart.js `index` mode returns an empty list when it finds no element in a visible dataset, so `columnLink` returns null: no pointer and no navigation, although `_bar_link` still gives the bars links. Confirmed by reading the code and the library; **not reproduced in a browser**, as this stage can run only the existing suite and no test presses such a chart. Rated important by the reviewer; the reason it does not block is under Issues.
2. **The pointer can stay on over the axis labels (`charts.js:99`) — confirmed; issue 2, non-blocking.** The vendored `_handleEvent` calls `onHover` only when the event is inside the chart area. `onClick` has the same condition, so a press on the labels does nothing while the pointer suggests it would. By code reading.
3. **A tap on a linked bar navigates at once (`charts.js:93`) — real, and as decided; spec question, issue 3.** ADR-014 and PRD 006 say pressing a month or year bar opens it. No change; resolution added to the decision log.
4. **A retry could duplicate piped content (`tests/support/installer.py:88`) — rejected for the shipped scripts.** One shipped line reads a download from a pipe: line 4 of `ct/spend-tracker.sh`, `source <(curl -fsSL ...)`. `install/spend-tracker-install.sh` has none, and the README command runs outside the shim. On line 4, `-f` stops an HTTP error from writing a body, and `test_retry_options_recover_from_a_503` shows clean output after a retry. From knowledge of `curl`, not a test: a dropped transfer is not retried without `--retry-all-errors`, and a timeout part way through needs a time limit, which line 4 does not set. The community functions fetched at run time were not checked. Any effect would be limited to the test container.

## Issues

Blocking: none.

Non-blocking:

1. **Medium — Linked columns cannot be pressed when the chart has no series.** `src/spend_tracker/web/static/js/charts.js:62`. Scenario: `/reporting?year=2026&category=<a category with no spend, or only refunds, that year>`; press a month column and nothing happens. Does not block: it needs a timeframe with nothing drawn, so there is no bar to press; PRD 006 speaks of pressing a month's bar; and the picker and the table's links still reach the month.
2. **Low — The pointer cursor can stay on over the axis labels.** `src/spend_tracker/web/static/js/charts.js:99`. Does not block: cosmetic.
3. **Low (spec question) — On touch, a tap opens the bar before its tooltip can be read.** `src/spend_tracker/web/static/js/charts.js:93`. Does not block: decided behaviour, and the page it opens shows that month or year.
4. **Low — The Reporting screenshots barely exercise the chart.** `tests/screens/test_screens.py`. The seeded month has one grey bar, so stacking, colours and a multi-entry legend are never seen. Does not block: the data behind them is tested.
5. **Low (spec question) — Repeated month initials with no year on narrow screens.** `src/spend_tracker/domain/report_buckets.py:105`. Does not block: a decision already recorded; the table carries the full label.
6. **Low — The installer script can report success having done nothing.** `ct/spend-tracker.sh:4`. If the first fetch fails, the script runs to its last `echo` and exits 0, on a real system too. The CI log shows that outcome. Does not block: it predates this task, and the line follows the community template (ADR-010).

## Test Coverage Review

- Criteria 1 to 9 and 11 have tests that would fail without the change.
- Criterion 10 is tested in a browser for month and day columns. No test presses a year column or a chart with no series (issue 1).
- Criterion 12 rests on the screenshots.
- The Dashboard's three over-time unit tests went with the code. Top five and clamping are now in `test_reporting_service.py`, and bar counts in `test_report_buckets.py` and the acceptance tests.
- The retry options and the shim's choice of requests are tested without a container. Their effect on the installer tests is not tested until CI runs. An outage longer than the retries cover (5 retries, 90 seconds) would still fail them.

## Follow-ups

One candidate task for the chart, which could join T052 or T053:

- Take the pressed column from the x scale instead of the dataset elements, with a browser test on a year with no spend in the chosen category. Clear the pointer outside the chart area in the same change.
- Seed the Reporting screens with several categories over several months.
- If wanted, mark the year on narrow month labels.

Separately, for the installer: make `ct/spend-tracker.sh` stop with an error when the shared functions cannot be loaded, if ADR-010 allows a departure from the template there.
