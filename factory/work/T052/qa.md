# QA Review — T052: Break the report down by category or merchant

Task: T052
Run: RUN-2026-12-28-T052-QA
Date: 2026-12-28
Base commit: c978d353646e141ddb5d7c689d2eecebb6c83f5c

## Verdict

Pass With Minor Issues

`factory/validate all` was run again in this review: lint, typecheck, build, test (3009 passed, 22
skipped) and screens (21 passed) all pass. The skipped tests include the pending T053 acceptance
tests; the Docker and installer tests were not run here. No criterion of this task depends on them.

Not checked: the look of the breakdown (spacing, colours, dark mode appearance). There is no mockup
and no Reporting screenshot until T053. Criterion 10 rests on the browser test and on reading the
template against the Dashboard's card.

## Acceptance Criteria Review

| # | Result | Evidence |
|---|---|---|
| 1 | Met | `reporting/index.html` includes the partial after "Spend over time", inside `report.count != 0`; `test_a_timeframe_without_spending_has_no_breakdown`. |
| 2 | Met | `_breakdown` takes every category id the query returns (purchases and refunds, visible only) and sorts stably by spend over the sort-ordered category list; `test_categories_are_listed_by_spend_with_share_and_change` covers a tie, net zero, negative and a repayment. |
| 3 | Met | One `top_series` ranking is passed to the chart and the breakdown; colours 1 to 5 and 13; the other row is appended last and only when an unnamed merchant is present. Unit tests for seven or more, twelve, five and refunds-only cases. See spec question 1. |
| 4 | Met | `percent_tenths` over the sum of positive rows, `—` otherwise; AT-174, AT-175, the refunded-category route test. |
| 5 | Met | `up` / `down` / `no change` in the partial; other row previous = previous total less the named five's previous spend (`test_the_top_five_merchants_are_named_and_the_rest_summed`). |
| 6 | Met | `test_without_a_comparison_the_breakdown_has_no_change` (all time and earliest month) checks both the cells and the header. |
| 7 | Met | Test ids present in the partial and read by the `Site` driver. |
| 8 | Met | `Links.choose`; name is the link text; merchant and other rows carry no `category_id`. AT-176, custom-range and no-link route tests. |
| 9 | Met | `breakdown_data` draws `slices`; centre shows `total_minor` and `positive_count` with singular forms; no doughnut with no positive row. Unit and route tests. The overlay can touch the ring for very large totals (issue 3). |
| 10 | Met, look not seen | Browser test passes at 390 px and 1440 px, light and dark: stacked or beside, two-line phone rows, no horizontal scroll, no console errors. The template uses token classes only, with no `style=` or inline script. |
| 11 | Met | The acceptance diff deletes only the three `skip` decorators; `acceptance.toml` enables AT-174 to AT-176; all pass. |

Design and standards: matches the plan's design and ADR-014 (grouped aggregate query, `VISIBLE`,
ranked once, no migration, route or JavaScript change). `rank_keys` has been removed. No new fakes or
stand-ins of internal interfaces. `.github/` is unchanged.

## Correctness Pass Findings

1. **Previous-only merchant with no other row** (`services/reporting.py:218`): behaviour confirmed by
   reading `_breakdown`; treated as a spec question, not a defect. It follows criterion 3 and the Plan
   decision ("the row appears only when another merchant has a purchase or refund"). The same
   decision's reason ("rows and changes then add up") does not hold in this case. Recorded as spec
   question 1. The same gap for a category with spend only in the previous period is specified by the
   plan (only categories in the timeframe are listed).
2. **Doughnut tooltip clipped for long names** (`web/charts.py:36`): confirmed by reading
   `charts.js`, not seen on screen. Chart.js draws the tooltip inside the canvas without wrapping.
   Issue 2.
3. **Large total overlaps the ring** (`reporting/_breakdown.html:14`): confirmed by estimate, not
   measured. The hole is about 114 px on desktop and 109 px on phones; `$1,234,567.00` at 18 px bold
   is about 125 px. Totals under a million fit. Issue 3.

## Issues

No blocking issues.

1. **Spec question (non-blocking): row changes can fall short of the total change.** With a category
   chosen, October GONE $40 and ALPHA $10, then November ALPHA $70: the total reads up $20.00 and the
   only row, ALPHA, reads up $60.00. Resolution: keep as planned (decision log). It does not block
   because no acceptance criterion requires the changes to add up.
2. **Low: long names can be cut off in the doughnut tooltip**, and the centre total and label are
   drawn over it. A 60-character merchant name, or "All other merchants" with its amount, is wider
   than the 160 to 168 px canvas. It does not block because the table beside it shows every name and
   amount in full, and the Dashboard's doughnut behaves the same way.
3. **Low: a seven-figure total can overlap the doughnut ring** by a few pixels on each side. It does
   not block because it needs at least 1,000,000 in one timeframe, and the Dashboard uses the same
   markup.

## Test Coverage Review

Each criterion has a test that would fail without the change. The hidden-row equivalence test reads
the new query through `spending_report` and now asserts the compared breakdowns are not empty. The
browser test's chart locator is scoped to "Spend over time", which the second chart required; its
assertions are not weakened. No test covers the case in issue 1, the tooltip, or the fit of the
centre total (the browser test uses a seven-figure amount but checks only page width).

## Follow-ups

Candidate follow-up task, "Doughnut fit on Dashboard and Reporting":

- Keep the tooltip readable for long names (wrap or truncate the label, or draw the tooltip outside
  the canvas).
- Shrink or compact the centre total when it is wider than the hole.
