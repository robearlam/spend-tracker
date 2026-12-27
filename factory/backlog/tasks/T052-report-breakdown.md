# T052 — Break the report down by category or merchant
Epic: E18
Milestone: M8
Depends on: T051
Size: M
Priority: 70
Acceptance tests: AT-174, AT-175, AT-176

## Summary

The Breakdown doughnut and table show where the money went: by category, or by merchant when a category is chosen (PRD 006 New Features 3 and 4; ADR-014).

## Scope

In scope: the breakdown's rows, share, change and doughnut; pressing a category to choose it; new queries in the hidden equivalence test.

Out of scope: top merchants, what changed, biggest purchases (T053).

Design: no mockup; follow design standard section 8 and the "Spend by category" card in factory/design/screens/dashboard.png.

## Acceptance Criteria

- Rows are largest first. With All categories, every category with rows in the timeframe; with one chosen, the top five merchants (same ranking and colours as the chart) and one `All other merchants` row.
- Share has one decimal, of the positive spends; change reads `up $X`, `down $X` or `no change`, and is omitted when there is no comparison.
- Page contract: `breakdown-row` holding `breakdown-name`, `breakdown-spend`, `breakdown-share`, `breakdown-change`. A category's name is a link, whose text is the name, to the same timeframe with `category=<id>`.
- AT-174 to AT-176 are enabled and pass.
- The screen follows design standard section 8 at desktop and phone width, in light and dark.
